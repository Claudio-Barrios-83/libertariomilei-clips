"""Construcción de filtros y comandos FFmpeg (sin ejecutar)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .layouts import LayoutSpec


@dataclass
class OverlayItem:
    path: Path
    x: int
    y: int
    enable: str | None = None  # expresión enable de ffmpeg, ej. between(t,1,3)
    scale_h: int | None = None


@dataclass
class RenderPlan:
    layout: LayoutSpec
    base_plate: Path
    video_path: Path
    audio_inputs: list[Path] = field(default_factory=list)
    overlays: list[OverlayItem] = field(default_factory=list)
    ass_path: Path | None = None
    output_path: Path = Path("output/clip.mp4")
    fps: int = 30
    intro_duration: float = 0.0
    main_duration: float = 0.0
    outro_duration: float = 0.0
    subscribe_overlay: OverlayItem | None = None
    # Centro vertical (0–1) del recorte de la franja en el formato "channel".
    video_focus_y: float = 0.5
    fonts_dir: Path | None = None
    # Fotogramas (PNG del mismo tamaño que el video) a congelar en intro/outro.
    # Si ambos son None se clonan el primer y el último fotograma.
    intro_still: Path | None = None
    outro_still: Path | None = None

    @property
    def total_duration(self) -> float:
        return self.intro_duration + self.main_duration + self.outro_duration


def escape_ffmpeg_path(path: Path | str) -> str:
    text = Path(path).as_posix()
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _all_overlays(plan: RenderPlan) -> list[tuple[str, OverlayItem]]:
    items = [(f"ov{i}", item) for i, item in enumerate(plan.overlays)]
    if plan.subscribe_overlay:
        items.append(("cta", plan.subscribe_overlay))
    return items


def _image_sources(plan: RenderPlan) -> list[tuple[Path, int | None]]:
    """Imágenes únicas (path, alto) → un solo input por combinación, luego split."""
    seen: list[tuple[Path, int | None]] = []
    for _, item in _all_overlays(plan):
        key = (Path(item.path), item.scale_h)
        if key not in seen:
            seen.append(key)
    return seen


def build_filter_complex(plan: RenderPlan) -> str:
    """Placa + video (franja o encajado) + overlays + ASS."""
    layout = plan.layout
    fps = plan.fps
    filters: list[str] = []

    src = _source_chain(plan, filters)

    vw, vh = layout.video_w, layout.video_h
    if layout.style == "channel":
        focus = min(max(plan.video_focus_y, 0.0), 1.0)
        filters.append(f"{src},split=2[srcbg][srcband]")
        filters.append(
            "[srcbg]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,"
            f"boxblur=10:2,scale={layout.width}:{layout.height},"
            "colorchannelmixer=rr=0.42:gg=0.42:bb=0.42,format=rgba[bg]"
        )
        filters.append(
            f"[srcband]scale={vw}:{vh}:force_original_aspect_ratio=increase,"
            f"crop={vw}:{vh}:(iw-ow)/2:'max(0,min(ih-oh,ih*{focus:.3f}-oh/2))',setsar=1[clip]"
        )
        filters.append(
            "[0:v]format=rgba[plate];"
            "[bg][plate]overlay=0:0:format=auto[under];"
            f"[under][clip]overlay={layout.video_x}:{layout.video_y}:format=auto[base]"
        )
    else:
        filters.append(
            f"{src},scale={vw}:{vh}:force_original_aspect_ratio=decrease,"
            f"pad={vw}:{vh}:(ow-iw)/2:(oh-ih)/2,setsar=1[clip]"
        )
        filters.append(
            "[0:v]format=rgba[plate];"
            f"[plate][clip]overlay={layout.video_x}:{layout.video_y}:format=auto[base]"
        )

    sources = _image_sources(plan)
    overlays = _all_overlays(plan)
    labels_by_source: dict[int, list[str]] = {}
    for label, item in overlays:
        idx = sources.index((Path(item.path), item.scale_h))
        labels_by_source.setdefault(idx, []).append(label)
    for idx, (_, scale_h) in enumerate(sources):
        chain = f"[{2 + idx}:v]"
        chain += f"scale=-1:{scale_h},format=rgba" if scale_h else "format=rgba"
        labels = labels_by_source[idx]
        if len(labels) == 1:
            filters.append(f"{chain}[{labels[0]}]")
        else:
            outs = "".join(f"[{lab}]" for lab in labels)
            filters.append(f"{chain},split={len(labels)}{outs}")

    current = "base"
    for label, item in overlays:
        out = f"with{label}"
        enable = f":enable='{item.enable}'" if item.enable else ""
        filters.append(f"[{current}][{label}]overlay={item.x}:{item.y}{enable}:format=auto[{out}]")
        current = out

    if plan.ass_path:
        ass = escape_ffmpeg_path(plan.ass_path)
        fonts = f":fontsdir='{escape_ffmpeg_path(plan.fonts_dir)}'" if plan.fonts_dir else ""
        filters.append(f"[{current}]ass='{ass}'{fonts},format=yuv420p[vout]")
    else:
        filters.append(f"[{current}]format=yuv420p[vout]")

    return ";\n".join(filters)


def _source_chain(plan: RenderPlan, filters: list[str]) -> str:
    """Video principal con intro/outro congelados; devuelve el prefijo de cadena a continuar."""
    fps = plan.fps
    intro, outro = plan.intro_duration, plan.outro_duration
    head = f"[1:v]fps={fps},setsar=1"
    stills = _still_inputs(plan)
    if not stills:
        if intro > 0 or outro > 0:
            head += (
                f",tpad=start_mode=clone:start_duration={intro:.3f}"
                f":stop_mode=clone:stop_duration={outro:.3f}"
            )
        return head

    first_still = 2 + len(_image_sources(plan)) + len(plan.audio_inputs)
    filters.append(f"{head},format=yuv420p[main]")
    seq = ""
    for k, (name, _, _) in enumerate(stills):
        filters.append(f"[{first_still + k}:v]fps={fps},setsar=1,format=yuv420p[{name}]")
    names = [name for name, _, _ in stills]
    if "fin" in names:
        seq += "[fin]"
    seq += "[main]"
    if "fout" in names:
        seq += "[fout]"
    filters.append(f"{seq}concat=n={len(stills) + 1}:v=1:a=0[srcfull]")
    return "[srcfull]null"


def _still_inputs(plan: RenderPlan) -> list[tuple[str, Path, float]]:
    if plan.intro_still is None and plan.outro_still is None:
        return []
    out: list[tuple[str, Path, float]] = []
    if plan.intro_duration > 0 and plan.intro_still is not None:
        out.append(("fin", Path(plan.intro_still), plan.intro_duration))
    if plan.outro_duration > 0 and plan.outro_still is not None:
        out.append(("fout", Path(plan.outro_still), plan.outro_duration))
    return out


def build_ffmpeg_command(plan: RenderPlan) -> list[str]:
    """Genera el comando ffmpeg completo para el plan de render."""
    total = plan.total_duration
    loop_args = ["-loop", "1", "-framerate", str(plan.fps)]
    if total > 0:
        loop_args += ["-t", f"{total:.3f}"]

    cmd: list[str] = ["ffmpeg", "-y", *loop_args, "-i", str(plan.base_plate), "-i", str(plan.video_path)]
    for path, _ in _image_sources(plan):
        cmd.extend([*loop_args, "-i", str(path)])
    for audio in plan.audio_inputs:
        cmd.extend(["-i", str(audio)])
    for _, still, dur in _still_inputs(plan):
        cmd.extend(["-loop", "1", "-framerate", str(plan.fps), "-t", f"{dur:.3f}", "-i", str(still)])

    filter_complex = build_filter_complex(plan)
    audio_filter = _audio_filter(plan)
    if audio_filter:
        filter_complex = filter_complex + ";\n" + audio_filter
        map_audio = "[aout]"
    else:
        map_audio = "1:a?"

    cmd.extend(
        [
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            map_audio,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(plan.fps),
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
        ]
    )
    if total > 0:
        cmd.extend(["-t", f"{total:.3f}"])
    cmd.extend(["-movflags", "+faststart", str(plan.output_path)])
    return cmd


def _audio_filter(plan: RenderPlan) -> str | None:
    """Concatena audios: intro TTS, audio del video principal, outro TTS."""
    n_audio = len(plan.audio_inputs)
    if n_audio == 0:
        return None
    first_audio = 2 + len(_image_sources(plan))
    fmt = "aresample=48000,aformat=sample_rates=48000:channel_layouts=stereo"
    if n_audio >= 2:
        intro_idx = first_audio
        outro_idx = first_audio + 1
        parts = [
            f"[{intro_idx}:a]{fmt}[introa]",
            f"[1:a]{fmt}[maina]",
            f"[{outro_idx}:a]{fmt}[outroa]",
            "[introa][maina][outroa]concat=n=3:v=0:a=1[aout]",
        ]
        return ";\n".join(parts)
    idx = first_audio
    return (
        f"[{idx}:a]{fmt}[xa];"
        f"[1:a]{fmt}[ya];"
        f"[xa][ya]concat=n=2:v=0:a=1[aout]"
    )


def enable_between(start: float, end: float) -> str:
    return f"between(t\\,{start:.3f}\\,{end:.3f})"
