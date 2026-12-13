"""Tests de construcción de filtros/comandos FFmpeg y CTA de outro."""

from __future__ import annotations

from pathlib import Path

from libertariomilei_clips.brand import resolve_brand
from libertariomilei_clips.cta import outro_overlay_geometry, render_subscribe_badge
from libertariomilei_clips.ffmpeg_build import (
    OverlayItem,
    RenderPlan,
    build_ffmpeg_command,
    build_filter_complex,
    enable_between,
)
from libertariomilei_clips.layouts import get_layout
from libertariomilei_clips.tts import ensure_subscribe_phrase


def test_enable_between_escaping():
    expr = enable_between(1.5, 3.25)
    assert "between(t\\,1.500\\,3.250)" == expr


def test_filter_complex_includes_cta_and_ass(tmp_path: Path):
    layout = get_layout("vertical")
    plate = tmp_path / "plate.png"
    video = tmp_path / "src.mp4"
    avatar = tmp_path / "idle.png"
    cta = tmp_path / "cta.png"
    ass = tmp_path / "subs.ass"
    for p in (plate, video, avatar, cta, ass):
        p.write_bytes(b"x")

    plan = RenderPlan(
        layout=layout,
        base_plate=plate,
        video_path=video,
        overlays=[
            OverlayItem(path=avatar, x=700, y=1480, scale_h=380, enable=enable_between(0, 2))
        ],
        ass_path=ass,
        output_path=tmp_path / "out.mp4",
        subscribe_overlay=OverlayItem(
            path=cta,
            x=180,
            y=1580,
            enable=enable_between(10, 13),
        ),
        audio_inputs=[tmp_path / "intro.mp3", tmp_path / "outro.mp3"],
    )
    # Crear audios dummy paths
    for a in plan.audio_inputs:
        a.write_bytes(b"x")

    fc = build_filter_complex(plan)
    assert "overlay=40:520" in fc or f"overlay={layout.video_x}:{layout.video_y}" in fc
    assert "[cta]" in fc
    assert "ass=" in fc

    cmd = build_ffmpeg_command(plan)
    assert cmd[0] == "ffmpeg"
    assert "-filter_complex" in cmd
    assert str(plan.output_path) == cmd[-1]
    # CTA path aparece como input
    assert str(cta) in cmd


def test_outro_cta_geometry_both_formats():
    v = outro_overlay_geometry("vertical")
    h = outro_overlay_geometry("horizontal")
    assert v["w"] >= 600 and v["y"] > 1000
    assert h["w"] >= 600 and h["y"] > 700


def test_subscribe_badge_renders():
    brand = resolve_brand("LibertarioMilei")
    img = render_subscribe_badge("SUSCRIBITE", brand, width=720, height=140)
    assert img.size == (720, 140)
    assert img.mode == "RGBA"


def test_ensure_subscribe_phrase():
    assert "suscrib" in ensure_subscribe_phrase("Gracias.", "LibertarioMilei").lower()
    original = "Suscribite ya a LibertarioMilei"
    assert ensure_subscribe_phrase(original, "LibertarioMilei") == original
