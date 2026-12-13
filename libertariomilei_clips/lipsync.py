"""Timeline de lip-sync por RMS de amplitud de audio."""

from __future__ import annotations

import struct
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class LipFrame:
    t: float
    talking: bool
    rms: float


def wav_rms_timeline(
    wav_path: Path | str,
    frame_ms: int = 80,
    threshold: float = 0.028,
) -> list[LipFrame]:
    """Genera frames idle/talk a partir del RMS de un WAV mono/stereo."""
    wav_path = Path(wav_path)
    with wave.open(str(wav_path), "rb") as wf:
        channels = wf.getnchannels()
        sample_width = wf.getsampwidth()
        rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    if sample_width == 1:
        fmt = f"{len(raw)}B"
        samples = struct.unpack(fmt, raw)
        centered = [(s - 128) / 128.0 for s in samples]
    elif sample_width == 2:
        count = len(raw) // 2
        fmt = f"<{count}h"
        samples = struct.unpack(fmt, raw)
        centered = [s / 32768.0 for s in samples]
    else:
        raise ValueError(f"sample_width no soportado: {sample_width}")

    if channels > 1:
        mono = [
            sum(centered[i : i + channels]) / channels
            for i in range(0, len(centered), channels)
        ]
    else:
        mono = centered

    window = max(1, int(rate * (frame_ms / 1000.0)))
    frames: list[LipFrame] = []
    for start in range(0, len(mono), window):
        chunk = mono[start : start + window]
        if not chunk:
            continue
        rms = (sum(x * x for x in chunk) / len(chunk)) ** 0.5
        t = start / float(rate)
        frames.append(LipFrame(t=t, talking=rms >= threshold, rms=rms))
    return frames


def expression_sequence(
    frames: list[LipFrame],
    idle: str = "idle",
    talk: str = "talk",
) -> list[tuple[float, str]]:
    """Convierte frames RMS en pares (tiempo, expresión)."""
    return [(f.t, talk if f.talking else idle) for f in frames]


def ensure_wav_from_audio(audio_path: Path | str, wav_path: Path | str) -> Path:
    """Convierte cualquier audio a WAV PCM 16-bit con ffmpeg."""
    audio_path = Path(audio_path)
    wav_path = Path(wav_path)
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(audio_path),
        "-ac",
        "1",
        "-ar",
        "24000",
        "-sample_fmt",
        "s16",
        str(wav_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return wav_path
