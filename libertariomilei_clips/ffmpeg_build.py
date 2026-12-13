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


def escape_ffmpeg_path(path: Path | str) -> str:
    text = Path(path).as_posix()
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def build_filter_complex(plan: RenderPlan) -> str:
    """Arma un filter_complex legible para placa + video escalado + overlays + ASS."""
    layout = plan.layout
    filters: list[str] = []

    # [0] plate, [1] source video
    filters.append(
        f"[1:v]scale={layout.video_w}:{layout.video_h}:force_original_aspect_ratio=decrease,"
        f"pad={layout.video_w}:{layout.video_h}:(ow-iw)/2:(oh-ih)/2,"
        f"setsar=1,fps={plan.fps}[clip]"
    )
    filters.append(
        f"[0:v]format=rgba[plate];"
        f"[plate][clip]overlay={layout.video_x}:{layout.video_y}:format=auto[base]"
    )

    current = "base"
    # overlays empiezan en input index 2 (+ audios no cuentan como video aquí:
    # el plan asume: 0=plate, 1=video, luego overlays de imagen, luego audios aparte).
    # Para simplicidad, los overlays de imagen se indexan secuencialmente desde 2.
    overlay_input_index = 2
    for i, item in enumerate(plan.overlays):
        label_in = f"{overlay_input_index}:v"
        scaled = f"ov{i}"
        if item.scale_h:
            filters.append(f"[{label_in}]scale=-1:{item.scale_h},format=rgba[{scaled}]")
        else:
            filters.append(f"[{label_in}]format=rgba[{scaled}]")
        out = f"v{i}"
        enable = f":enable='{item.enable}'" if item.enable else ""
        filters.append(f"[{current}][{scaled}]overlay={item.x}:{item.y}{enable}:format=auto[{out}]")
        current = out
        overlay_input_index += 1

    if plan.subscribe_overlay:
        item = plan.subscribe_overlay
        label_in = f"{overlay_input_index}:v"
        filters.append(f"[{label_in}]format=rgba[cta]")
        enable = f":enable='{item.enable}'" if item.enable else ""
        filters.append(
            f"[{current}][cta]overlay={item.x}:{item.y}{enable}:format=auto[withcta]"
        )
        current = "withcta"
        overlay_input_index += 1

    if plan.ass_path:
        ass = escape_ffmpeg_path(plan.ass_path)
        filters.append(f"[{current}]ass='{ass}'[vout]")
    else:
        filters.append(f"[{current}]format=yuv420p[vout]")

    return ";\n".join(filters)


def build_ffmpeg_command(plan: RenderPlan) -> list[str]:
    """Genera el comando ffmpeg completo para el plan de render."""
    cmd: list[str] = ["ffmpeg", "-y", "-i", str(plan.base_plate), "-i", str(plan.video_path)]
    for item in plan.overlays:
        cmd.extend(["-loop", "1", "-i", str(item.path)])
    if plan.subscribe_overlay:
        cmd.extend(["-loop", "1", "-i", str(plan.subscribe_overlay.path)])

    for audio in plan.audio_inputs:
        cmd.extend(["-i", str(audio)])

    filter_complex = build_filter_complex(plan)
    # Audio: concatenar intro + main + outro si hay 3 audios; si no, usar el del video.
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
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(plan.output_path),
        ]
    )
    return cmd


def _audio_filter(plan: RenderPlan) -> str | None:
    """Mezcla/concatena audios: intro TTS, audio del video principal, outro TTS."""
    n_audio = len(plan.audio_inputs)
    if n_audio == 0:
        return None
    # Índices de audio: después de plate(0), video(1), overlays, optional CTA.
    n_image_overlays = len(plan.overlays) + (1 if plan.subscribe_overlay else 0)
    first_audio = 2 + n_image_overlays
    # Esperamos [intro, outro] en audio_inputs y el audio del video en input 1.
    if n_audio >= 2:
        intro_idx = first_audio
        outro_idx = first_audio + 1
        parts = [
            f"[{intro_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=1.0[introa]",
            f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=1.0[maina]",
            f"[{outro_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=1.0[outroa]",
            "[introa][maina][outroa]concat=n=3:v=0:a=1[aout]",
        ]
        return ";\n".join(parts)
    # Solo un TTS (p.ej. dry-run) + main
    idx = first_audio
    return (
        f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo[xa];"
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo[ya];"
        f"[xa][ya]concat=n=2:v=0:a=1[aout]"
    )


def enable_between(start: float, end: float) -> str:
    return f"between(t\\,{start:.3f}\\,{end:.3f})"
