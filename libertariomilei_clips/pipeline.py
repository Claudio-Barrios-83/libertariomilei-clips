"""Orquestación end-to-end de un job de clipping."""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path

from .avatar import load_avatar_set
from .brand import resolve_brand
from .cta import outro_overlay_geometry, save_subscribe_badge
from .download import download_segment, probe_duration
from .ffmpeg_build import OverlayItem, RenderPlan, build_ffmpeg_command, enable_between
from .job_spec import JobSpec, load_job_spec
from .layouts import compose_static_plate, get_layout, render_speech_bubble, save_plate
from .lipsync import ensure_wav_from_audio, expression_sequence, wav_rms_timeline
from .subtitles import maybe_transcribe_with_whisper, parse_vtt, shift_cues, write_ass
from .thumbnail import generate_thumbnail
from .tts import ensure_subscribe_phrase, synthesize_speech

logger = logging.getLogger(__name__)


def run_job(
    spec: JobSpec,
    work_dir: Path | str = "tmp",
    output_dir: Path | str = "output",
    dry_run: bool = False,
) -> dict[str, Path]:
    """Ejecuta un job completo. Con dry_run=True solo prepara assets y comandos."""
    work_dir = Path(work_dir)
    output_dir = Path(output_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    brand = resolve_brand(spec.brand)
    basename = spec.output_basename or "clip"
    job_dir = work_dir / basename
    job_dir.mkdir(parents=True, exist_ok=True)

    avatar_paths = load_avatar_set(spec.avatar_dir)
    results: dict[str, Path] = {}

    # 1) Download
    if dry_run:
        video_path = job_dir / "source.mp4"
        if not video_path.exists():
            # Placeholder vacío no sirve para ffmpeg; en dry_run generamos un color source.
            _make_color_source(video_path, max(1.0, spec.duration))
        subtitles_path = None
        logger.info("dry_run: usando video placeholder %s", video_path)
    else:
        dl = download_segment(
            spec.youtube_url,
            spec.start_sec,
            spec.end_sec,
            job_dir,
            basename="source",
            cookies_file=spec.cookies_file,
        )
        video_path = dl.video_path
        subtitles_path = dl.subtitles_path

    # 2) TTS intro / outro (siempre con CTA Suscribite en outro)
    intro_text = spec.intro_text or ""
    outro_text = ensure_subscribe_phrase(
        spec.outro_text or "",
        brand=spec.brand,
        cta="Suscribite",
    )
    intro_audio = job_dir / "intro.mp3"
    outro_audio = job_dir / "outro.mp3"
    if dry_run:
        _make_silent_audio(intro_audio, 2.5)
        _make_silent_audio(outro_audio, 3.5)
    else:
        synthesize_speech(
            intro_text,
            intro_audio,
            voice=spec.voice,
            rate=spec.voice_rate,
            settings=spec.tts,
            work_dir=job_dir,
        )
        synthesize_speech(
            outro_text,
            outro_audio,
            voice=spec.voice,
            rate=spec.voice_rate,
            settings=spec.tts,
            work_dir=job_dir,
        )

    intro_wav = ensure_wav_from_audio(intro_audio, job_dir / "intro.wav")
    outro_wav = ensure_wav_from_audio(outro_audio, job_dir / "outro.wav")
    intro_dur = probe_duration(intro_audio)
    outro_dur = probe_duration(outro_audio)
    main_dur = probe_duration(video_path)

    # 3) Lip-sync timelines
    intro_lips = expression_sequence(wav_rms_timeline(intro_wav))
    outro_lips = expression_sequence(wav_rms_timeline(outro_wav))
    (job_dir / "intro_lipsync.json").write_text(
        json.dumps(intro_lips, indent=2), encoding="utf-8"
    )
    (job_dir / "outro_lipsync.json").write_text(
        json.dumps(outro_lips, indent=2), encoding="utf-8"
    )

    # 4) Subtítulos
    cues = []
    sub_cfg = spec.subtitles or {}
    source = str(sub_cfg.get("source", "auto"))
    if subtitles_path and source in {"auto", "youtube", "vtt"}:
        cues = parse_vtt(subtitles_path)
    elif source in {"whisper", "auto"} and not dry_run:
        vtt = maybe_transcribe_with_whisper(video_path, job_dir / "whisper.es.vtt")
        if vtt:
            cues = parse_vtt(vtt)
    # Desplazar cues al timeline completo (después del intro)
    cues = shift_cues(cues, intro_dur)

    # 5) Badge CTA Suscribite (asset reutilizable)
    cta_path = save_subscribe_badge(
        job_dir / "subscribe_cta.png",
        text=spec.subscribe_cta,
        brand=brand,
    )
    results["subscribe_cta"] = cta_path

    # 6) Render por formato
    for fmt in spec.formats():
        layout = get_layout(fmt)
        plate = compose_static_plate(layout, brand, spec.headline_lines, include_subscribe_cta=False)
        plate_path = save_plate(job_dir / f"plate_{fmt}.png", plate)

        # Overlays de avatar: intro (lip-sync), main (reactions), outro (lip-sync + CTA)
        overlays: list[OverlayItem] = []
        avatar_h = layout.avatar_h
        ax, ay = layout.avatar_x, layout.avatar_y

        # Durante intro: alternar idle/talk según RMS (aproximamos con 2 capas enable)
        # Para no generar cientos de overlays, usamos talk visible cuando RMS alto
        # vía un sprite sheet animado simple: talk enable en ventanas talking.
        talk_windows = _merge_windows([(t, e == "talk") for t, e in intro_lips], gap=0.12)
        for start, end in talk_windows:
            overlays.append(
                OverlayItem(
                    path=avatar_paths["talk"],
                    x=ax,
                    y=ay,
                    scale_h=avatar_h,
                    enable=enable_between(start, end),
                )
            )
        # Idle base durante intro (siempre debajo; talk se superpone)
        overlays.insert(
            0,
            OverlayItem(
                path=avatar_paths["idle"],
                x=ax,
                y=ay,
                scale_h=avatar_h,
                enable=enable_between(0, intro_dur),
            ),
        )

        # Main clip reactions
        for cue in spec.reactions:
            t0 = intro_dur + cue.at
            t1 = t0 + cue.duration
            expr = cue.expression if cue.expression in avatar_paths else "shock"
            overlays.append(
                OverlayItem(
                    path=avatar_paths[expr],
                    x=ax,
                    y=ay,
                    scale_h=avatar_h,
                    enable=enable_between(t0, t1),
                )
            )
            if cue.bubble:
                bubble = render_speech_bubble(cue.bubble, brand)
                bubble_path = job_dir / f"bubble_{fmt}_{cue.at:.2f}.png"
                bubble.save(bubble_path, "PNG")
                overlays.append(
                    OverlayItem(
                        path=bubble_path,
                        x=max(20, ax - bubble.width + 20),
                        y=max(20, ay - 40),
                        enable=enable_between(t0, t1),
                    )
                )

        # Outro lip-sync
        outro_start = intro_dur + main_dur
        total = outro_start + outro_dur
        overlays.append(
            OverlayItem(
                path=avatar_paths["idle"],
                x=ax,
                y=ay,
                scale_h=avatar_h,
                enable=enable_between(outro_start, total),
            )
        )
        outro_talk = _merge_windows(
            [(outro_start + t, e == "talk") for t, e in outro_lips],
            gap=0.12,
        )
        for start, end in outro_talk:
            overlays.append(
                OverlayItem(
                    path=avatar_paths["talk"],
                    x=ax,
                    y=ay,
                    scale_h=avatar_h,
                    enable=enable_between(start, min(end, total)),
                )
            )

        # CTA Suscribite prominente durante TODO el outro (vertical y horizontal)
        geo = outro_overlay_geometry(fmt)
        subscribe_overlay = OverlayItem(
            path=cta_path,
            x=geo["x"],
            y=geo["y"],
            enable=enable_between(outro_start, total),
        )

        ass_path = None
        if cues:
            ass_path = write_ass(
                cues,
                job_dir / f"subs_{fmt}.ass",
                width=layout.width,
                height=layout.height,
                font_size=56 if fmt == "vertical" else 48,
                margin_v=layout.subtitle_margin_v,
            )

        out_path = output_dir / f"{basename}_{fmt}.mp4"
        plan = RenderPlan(
            layout=layout,
            base_plate=plate_path,
            video_path=video_path,
            audio_inputs=[intro_audio, outro_audio],
            overlays=overlays,
            ass_path=ass_path,
            output_path=out_path,
            intro_duration=intro_dur,
            main_duration=main_dur,
            outro_duration=outro_dur,
            subscribe_overlay=subscribe_overlay,
        )
        cmd = build_ffmpeg_command(plan)
        cmd_path = job_dir / f"ffmpeg_{fmt}.sh"
        cmd_path.write_text(
            "#!/usr/bin/env bash\n" + " ".join(_shell_quote(c) for c in cmd) + "\n",
            encoding="utf-8",
        )
        results[f"ffmpeg_{fmt}"] = cmd_path

        if dry_run:
            logger.info("dry_run: comando ffmpeg guardado en %s", cmd_path)
            results[f"plan_{fmt}"] = out_path
        else:
            logger.info("Renderizando %s …", out_path)
            subprocess.run(cmd, check=True)
            results[fmt] = out_path

    if spec.generate_thumbnail:
        thumb = generate_thumbnail(
            headline=spec.headline_lines,
            out_path=output_dir / f"{basename}_thumb.jpg",
            brand=brand,
            avatar_path=avatar_paths.get("shock") or avatar_paths["idle"],
            subscribe_cta=spec.subscribe_cta,
        )
        results["thumbnail"] = thumb

    meta = {
        "brand": brand.label,
        "subscribe_cta": spec.subscribe_cta,
        "outro_text": outro_text,
        "formats": spec.formats(),
        "intro_duration": intro_dur,
        "main_duration": main_dur,
        "outro_duration": outro_dur,
    }
    meta_path = job_dir / "meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    results["meta"] = meta_path
    return results


def run_job_file(
    path: Path | str,
    work_dir: Path | str = "tmp",
    output_dir: Path | str = "output",
    dry_run: bool = False,
) -> dict[str, Path]:
    return run_job(load_job_spec(path), work_dir=work_dir, output_dir=output_dir, dry_run=dry_run)


def _merge_windows(samples: list[tuple[float, bool]], gap: float = 0.1) -> list[tuple[float, float]]:
    """Une intervalos True consecutivos (lip-sync talking)."""
    windows: list[tuple[float, float]] = []
    start: float | None = None
    last_t = 0.0
    for t, active in samples:
        last_t = t
        if active and start is None:
            start = t
        elif not active and start is not None:
            windows.append((start, t))
            start = None
    if start is not None:
        windows.append((start, last_t + gap))
    # merge cercanos
    if not windows:
        return []
    merged = [windows[0]]
    for a, b in windows[1:]:
        pa, pb = merged[-1]
        if a - pb <= gap:
            merged[-1] = (pa, b)
        else:
            merged.append((a, b))
    return merged


def _shell_quote(value: str) -> str:
    if not value or any(c in value for c in ' "\'\n$&;|<>'):
        return "'" + value.replace("'", "'\\''") + "'"
    return value


def _make_color_source(path: Path, duration: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=black:s=1280x720:d={duration:.3f}",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=440:duration={duration:.3f}",
        "-shortest",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        str(path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def _make_silent_audio(path: Path, duration: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"anullsrc=r=24000:cl=mono",
        "-t",
        f"{duration:.3f}",
        str(path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
