"""Tests de validación del job JSON y CTA Suscribite."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from libertariomilei_clips.job_spec import (
    DEFAULT_SUBSCRIBE_CTA,
    job_spec_from_dict,
    load_job_spec,
    parse_timestamp,
)


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "examples" / "spicy4tuna_demo.json"


def test_parse_timestamp_variants():
    assert parse_timestamp(12) == 12.0
    assert parse_timestamp("12.5") == 12.5
    assert parse_timestamp("1:02") == 62.0
    assert parse_timestamp("1:02:03") == 3723.0


def test_demo_job_loads_and_has_subscribe_cta():
    spec = load_job_spec(DEMO)
    assert spec.brand == "LibertarioMilei"
    assert spec.format == "both"
    assert spec.formats() == ["vertical", "horizontal"]
    assert "SUSCRIB" in spec.subscribe_cta.upper()
    assert "suscrib" in (spec.outro_text or "").lower()
    assert len(spec.reactions) == 2
    assert spec.reactions[0].bubble == "¡NO PUEDE SER!"


def test_outro_auto_appends_subscribe_if_missing():
    spec = job_spec_from_dict(
        {
            "youtube_url": "https://www.youtube.com/watch?v=abc",
            "start": 0,
            "end": 10,
            "headline": ["TEST"],
            "outro_text": "Gracias por mirar.",
        }
    )
    assert "suscrib" in spec.outro_text.lower()
    assert spec.subscribe_cta == DEFAULT_SUBSCRIBE_CTA


def test_invalid_format_rejected():
    with pytest.raises(ValueError, match="format"):
        job_spec_from_dict(
            {
                "youtube_url": "https://youtu.be/x",
                "start": 0,
                "end": 5,
                "headline": ["Hola"],
                "format": "square",
            }
        )


def test_end_must_be_after_start():
    with pytest.raises(ValueError, match="end"):
        job_spec_from_dict(
            {
                "youtube_url": "https://youtu.be/x",
                "start": 10,
                "end": 5,
                "headline": ["Hola"],
            }
        )


def test_unknown_field_rejected(tmp_path: Path):
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {
                "youtube_url": "https://youtu.be/x",
                "start": 0,
                "end": 5,
                "headline": ["Hola"],
                "nope": True,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="desconocidos"):
        load_job_spec(path)


def test_empty_subscribe_cta_rejected():
    with pytest.raises(ValueError, match="subscribe_cta"):
        job_spec_from_dict(
            {
                "youtube_url": "https://youtu.be/x",
                "start": 0,
                "end": 5,
                "headline": ["Hola"],
                "subscribe_cta": "   ",
            }
        )


def test_cookies_file_and_default_tts():
    spec = job_spec_from_dict(
        {
            "youtube_url": "https://youtu.be/x",
            "start": 0,
            "end": 5,
            "headline": ["Hola"],
            "cookies_file": "/tmp/yt-cookies.txt",
        }
    )
    assert spec.cookies_file == "/tmp/yt-cookies.txt"
    assert spec.tts.provider == "edge_tts"
    assert spec.tts.fallback_to_edge is True
    assert spec.tts.language == "es"


def test_unknown_tts_field_rejected():
    with pytest.raises(ValueError, match="Campos desconocidos en tts"):
        job_spec_from_dict(
            {
                "youtube_url": "https://youtu.be/x",
                "start": 0,
                "end": 5,
                "headline": ["Hola"],
                "tts": {"provider": "edge_tts", "api_key": "nope"},
            }
        )
