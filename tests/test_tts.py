"""Tests de selección de proveedor TTS, conversión ogg→wav y fallback."""

from __future__ import annotations

from pathlib import Path

import pytest

from libertariomilei_clips.job_spec import job_spec_from_dict, load_job_spec
from libertariomilei_clips.tts import (
    TTSSettings,
    build_ogg_to_wav_command,
    select_tts_provider,
    synthesize_speech,
)


ROOT = Path(__file__).resolve().parents[1]


def test_tts_settings_rejects_unknown_provider():
    with pytest.raises(ValueError, match="provider"):
        TTSSettings(provider="elevenlabs")


def test_select_provider_edge():
    assert select_tts_provider(TTSSettings(provider="edge_tts")) == "edge_tts"


def test_select_provider_xtts_when_available():
    cfg = TTSSettings(provider="xtts", fallback_to_edge=True)
    assert select_tts_provider(cfg, xtts_available=True) == "xtts"


def test_select_provider_xtts_falls_back_when_unavailable():
    cfg = TTSSettings(provider="xtts", fallback_to_edge=True)
    assert select_tts_provider(cfg, xtts_available=False) == "edge_tts"


def test_select_provider_xtts_raises_without_fallback():
    cfg = TTSSettings(provider="xtts", fallback_to_edge=False)
    with pytest.raises(RuntimeError, match="Coqui"):
        select_tts_provider(cfg, xtts_available=False)


def test_build_ogg_to_wav_command():
    cmd = build_ogg_to_wav_command("voices/mi_voz.ogg", "tmp/mi_voz_xtts_ref.wav")
    assert cmd[0] == "ffmpeg"
    assert "-i" in cmd
    assert "voices/mi_voz.ogg" in cmd
    assert "-ac" in cmd and "1" in cmd
    assert "-ar" in cmd and "22050" in cmd
    assert cmd[-1] == "tmp/mi_voz_xtts_ref.wav"


def test_synthesize_falls_back_to_edge_when_xtts_unavailable(tmp_path: Path, monkeypatch):
    calls: list[tuple] = []

    def fake_edge(text, out_path, voice="es-AR-TomasNeural", rate="+8%"):
        path = Path(out_path)
        path.write_bytes(b"fake-audio")
        calls.append((text, path, voice, rate))
        return path

    monkeypatch.setattr("libertariomilei_clips.tts.synthesize_edge_tts", fake_edge)

    out = tmp_path / "intro.mp3"
    result = synthesize_speech(
        "Hola Claudio",
        out,
        settings=TTSSettings(
            provider="xtts",
            voice_sample_path=str(tmp_path / "voz.ogg"),
            fallback_to_edge=True,
        ),
        xtts_available=False,
    )
    assert result == out
    assert out.exists()
    assert len(calls) == 1
    assert calls[0][0] == "Hola Claudio"


def test_synthesize_xtts_requires_sample_without_fallback(tmp_path: Path):
    with pytest.raises(ValueError, match="voice_sample_path"):
        synthesize_speech(
            "texto",
            tmp_path / "out.mp3",
            settings=TTSSettings(provider="xtts", fallback_to_edge=False),
            xtts_available=True,
        )


def test_job_spec_loads_tts_block():
    spec = job_spec_from_dict(
        {
            "youtube_url": "https://youtu.be/x",
            "start": 0,
            "end": 5,
            "headline": ["Hola"],
            "tts": {
                "provider": "xtts",
                "voice_sample_path": "voices/mi_voz.ogg",
                "language": "es",
                "fallback_to_edge": False,
            },
        }
    )
    assert spec.tts.provider == "xtts"
    assert spec.tts.voice_sample_path == "voices/mi_voz.ogg"
    assert spec.tts.fallback_to_edge is False


def test_xtts_example_job_loads():
    path = ROOT / "examples" / "spicy4tuna_xtts.json"
    spec = load_job_spec(path)
    assert spec.tts.provider == "xtts"
    assert spec.tts.language == "es"
    assert "mi_voz" in (spec.tts.voice_sample_path or "")
