"""Tests de timeline RMS / lip-sync."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

from libertariomilei_clips.lipsync import expression_sequence, wav_rms_timeline


def _write_tone_wav(path: Path, duration: float = 1.0, freq: float = 440.0, amp: float = 0.4) -> None:
    rate = 24000
    n = int(rate * duration)
    frames = bytearray()
    for i in range(n):
        # Silencio en la primera mitad, tono en la segunda.
        if i < n // 2:
            sample = 0
        else:
            sample = int(amp * 32767 * math.sin(2 * math.pi * freq * (i / rate)))
        frames.extend(struct.pack("<h", sample))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(frames)


def test_rms_detects_talking_windows(tmp_path: Path):
    wav = tmp_path / "tone.wav"
    _write_tone_wav(wav, duration=1.0)
    frames = wav_rms_timeline(wav, frame_ms=50, threshold=0.02)
    assert frames
    assert frames[0].t == 0.0
    # Primera mitad idle, segunda talking
    first_half = [f for f in frames if f.t < 0.45]
    second_half = [f for f in frames if f.t >= 0.55]
    assert first_half and all(not f.talking for f in first_half)
    assert second_half and any(f.talking for f in second_half)


def test_expression_sequence_maps_idle_talk(tmp_path: Path):
    wav = tmp_path / "tone.wav"
    _write_tone_wav(wav)
    seq = expression_sequence(wav_rms_timeline(wav, frame_ms=50, threshold=0.02))
    assert all(e in {"idle", "talk"} for _, e in seq)
    assert "talk" in {e for _, e in seq}
    assert "idle" in {e for _, e in seq}
