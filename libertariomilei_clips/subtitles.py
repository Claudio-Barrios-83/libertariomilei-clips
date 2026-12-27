"""Parseo de VTT y generación de filtros ASS/drawtext para subtítulos dinámicos."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


TIMESTAMP_RE = re.compile(
    r"(?P<h>\d{2}):(?P<m>\d{2}):(?P<s>\d{2})[\.,](?P<ms>\d{1,3})"
)


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


def _ts_to_seconds(match: re.Match[str]) -> float:
    ms = match.group("ms").ljust(3, "0")
    return (
        int(match.group("h")) * 3600
        + int(match.group("m")) * 60
        + int(match.group("s"))
        + int(ms) / 1000.0
    )


def parse_vtt(path: Path | str) -> list[Cue]:
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    cues: list[Cue] = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if "-->" in line:
            left, right = [p.strip() for p in line.split("-->")]
            m1, m2 = TIMESTAMP_RE.search(left), TIMESTAMP_RE.search(right.split()[0])
            if not m1 or not m2:
                i += 1
                continue
            start, end = _ts_to_seconds(m1), _ts_to_seconds(m2)
            i += 1
            payload: list[str] = []
            while i < len(lines) and lines[i].strip():
                payload.append(re.sub(r"<[^>]+>", "", lines[i]).strip())
                i += 1
            body = " ".join(p for p in payload if p)
            body = re.sub(r"\s+", " ", body).strip()
            if body:
                cues.append(Cue(start=start, end=end, text=body))
        else:
            i += 1
    return cues


def map_source_cues(cues: list[Cue], segments: list[tuple[float, float]]) -> list[Cue]:
    """Pasa cues con tiempos del video original al timeline del clip ya cortado."""
    mapped: list[Cue] = []
    offset = 0.0
    for seg_start, seg_end in segments:
        for cue in cues:
            start, end = max(cue.start, seg_start), min(cue.end, seg_end)
            if end - start > 0.05:
                mapped.append(
                    Cue(start=offset + start - seg_start, end=offset + end - seg_start, text=cue.text)
                )
        offset += seg_end - seg_start
    return mapped


def shift_cues(cues: list[Cue], offset: float) -> list[Cue]:
    return [
        Cue(start=c.start + offset, end=c.end + offset, text=c.text)
        for c in cues
        if c.end + offset > 0
    ]


HIGHLIGHT_RE = re.compile(r"\*([^*]+)\*")


def strip_markup(text: str) -> str:
    """Quita el marcado *resaltado* (para TTS o texto plano)."""
    return HIGHLIGHT_RE.sub(r"\1", text)


def hex_to_ass_color(hex_color: str) -> str:
    value = hex_color.lstrip("#")
    r, g, b = value[0:2], value[2:4], value[4:6]
    return f"&H00{b}{g}{r}&".upper()


def text_to_cues(text: str, start: float, end: float, max_words: int = 6) -> list[Cue]:
    """Parte un guion (p. ej. TTS) en cues repartidas según la cantidad de caracteres."""
    chunks: list[str] = []
    for sentence in re.split(r"(?<=[.!?¿¡,;:])\s+", text.strip()):
        words = sentence.split()
        while words:
            chunks.append(" ".join(words[:max_words]))
            words = words[max_words:]
    chunks = [c for c in chunks if c]
    if not chunks or end <= start:
        return []
    total = sum(len(strip_markup(c)) for c in chunks)
    cues: list[Cue] = []
    t = start
    for chunk in chunks:
        dur = (end - start) * len(strip_markup(chunk)) / total
        cues.append(Cue(start=t, end=t + dur, text=_balance_markup(chunk)))
        t += dur
    return cues


def _balance_markup(chunk: str) -> str:
    return chunk if chunk.count("*") % 2 == 0 else chunk.replace("*", "")


def cues_to_channel_ass(
    cues: list[Cue],
    play_res_x: int,
    play_res_y: int,
    center_y: int,
    font_size: int = 64,
    font_name: str = "Arial",
    highlight_color: str = "#FFC800",
    margin_x: int = 90,
) -> str:
    """Subtítulos del canal: blancos, mayúsculas/minúsculas normales, *clave* en amarillo."""
    hl = hex_to_ass_color(highlight_color)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,2,3,5,{margin_x},{margin_x},0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    x = play_res_x // 2
    for cue in cues:
        body = cue.text.replace("\n", " ").strip()
        body = HIGHLIGHT_RE.sub(lambda m: "{\\c" + hl + "}" + m.group(1) + "{\\c&H00FFFFFF&}", body)
        prefix = (
            f"{{\\an5\\pos({x},{center_y})\\fscx94\\fscy94\\t(0,90,\\fscx100\\fscy100)}}"
        )
        events.append(
            f"Dialogue: 0,{_ass_time(cue.start)},{_ass_time(cue.end)},Default,,0,0,0,,{prefix}{body}"
        )
    return header + "\n".join(events) + "\n"


def cues_to_ass(
    cues: list[Cue],
    play_res_x: int,
    play_res_y: int,
    font_size: int = 64,
    margin_v: int = 280,
) -> str:
    """Genera un ASS simple con tipografía impactante (blanco + borde negro)."""
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial Black,{font_size},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,2,2,40,40,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    for cue in cues:
        start = _ass_time(cue.start)
        end = _ass_time(cue.end)
        text = strip_markup(cue.text).replace("\n", r"\N").upper()
        events.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}")
    return header + "\n".join(events) + "\n"


def _ass_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs == 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def write_ass(cues: list[Cue], path: Path | str, width: int, height: int, **kwargs: object) -> Path:
    path = Path(path)
    path.write_text(
        cues_to_ass(cues, width, height, **kwargs),  # type: ignore[arg-type]
        encoding="utf-8",
    )
    return path


def write_channel_ass(
    cues: list[Cue], path: Path | str, width: int, height: int, **kwargs: object
) -> Path:
    path = Path(path)
    path.write_text(
        cues_to_channel_ass(cues, width, height, **kwargs),  # type: ignore[arg-type]
        encoding="utf-8",
    )
    return path


def maybe_transcribe_with_whisper(audio_or_video: Path | str, out_vtt: Path | str) -> Path | None:
    """Intenta Whisper/faster-whisper si está instalado; si no, retorna None."""
    out_vtt = Path(out_vtt)
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError:
        try:
            import whisper  # type: ignore
        except ImportError:
            return None
        model = whisper.load_model("base")
        result = model.transcribe(str(audio_or_video), language="es")
        cues = [
            Cue(start=float(seg["start"]), end=float(seg["end"]), text=str(seg["text"]).strip())
            for seg in result.get("segments", [])
            if str(seg.get("text", "")).strip()
        ]
        _write_vtt(cues, out_vtt)
        return out_vtt

    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(_decode_audio_16k(audio_or_video), language="es")
    cues = [
        Cue(start=float(seg.start), end=float(seg.end), text=seg.text.strip())
        for seg in segments
        if seg.text.strip()
    ]
    _write_vtt(cues, out_vtt)
    return out_vtt


def _decode_audio_16k(path: Path | str):
    """Audio mono 16 kHz float32 vía ffmpeg (evita depender de la versión de PyAV)."""
    import subprocess

    import numpy as np

    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
        check=True,
        capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def _write_vtt(cues: list[Cue], path: Path) -> None:
    lines = ["WEBVTT", ""]
    for i, cue in enumerate(cues, start=1):
        lines.append(str(i))
        lines.append(f"{_vtt_time(cue.start)} --> {_vtt_time(cue.end)}")
        lines.append(cue.text)
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def _vtt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"
