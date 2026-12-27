"""Fuente local, segmentos, subtítulos estilo canal y fotogramas congelados."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from libertariomilei_clips.brand import resolve_brand
from libertariomilei_clips.download import build_cut_command
from libertariomilei_clips.ffmpeg_build import (
    OverlayItem,
    RenderPlan,
    build_ffmpeg_command,
    build_filter_complex,
)
from libertariomilei_clips.job_spec import job_spec_from_dict, load_job_spec, resolve_job_path
from libertariomilei_clips.layouts import compose_static_plate, get_layout, render_kuka_label
from libertariomilei_clips.subtitles import (
    Cue,
    cues_to_channel_ass,
    map_source_cues,
    strip_markup,
    text_to_cues,
)

ROOT = Path(__file__).resolve().parents[1]
JOBS = ROOT / "jobs" / "2026-12-27-autos-chile"


def _base(**extra):
    data = {"headline": ["TEST"], "source_path": "input/x.mp4", "start": 0, "end": 10}
    data.update(extra)
    return data


def test_source_path_or_youtube_exclusive():
    spec = job_spec_from_dict(_base())
    assert spec.source_path == "input/x.mp4"
    with pytest.raises(ValueError, match="youtube_url o source_path"):
        job_spec_from_dict(_base(youtube_url="https://youtu.be/x"))
    with pytest.raises(ValueError, match="youtube_url o source_path"):
        job_spec_from_dict({"headline": ["X"], "start": 0, "end": 5})


def test_segments_replace_start_end_and_sum_duration():
    spec = job_spec_from_dict(
        {"headline": ["X"], "source_path": "a.mp4", "segments": [["0:02", "0:10"], [20, "0:25.5"]]}
    )
    assert spec.segment_list == [(2.0, 10.0), (20.0, 25.5)]
    assert spec.start_sec == 2.0 and spec.end_sec == 25.5
    assert spec.duration == pytest.approx(13.5)


@pytest.mark.parametrize(
    "segments",
    [[[5, 3]], [[0, 10], [8, 12]], []],
)
def test_invalid_segments_rejected(segments):
    with pytest.raises(ValueError):
        job_spec_from_dict({"headline": ["X"], "source_path": "a.mp4", "segments": segments})


def test_freeze_frames_must_be_inside_clip():
    spec = job_spec_from_dict(_base(intro_freeze_at="0:03", outro_freeze_at=9))
    assert spec.intro_freeze_at == 3.0
    with pytest.raises(ValueError, match="outro_freeze_at"):
        job_spec_from_dict(_base(outro_freeze_at=11))


def test_job_relative_paths(tmp_path: Path):
    (tmp_path / "subs.vtt").write_text("WEBVTT\n", encoding="utf-8")
    job = tmp_path / "job.json"
    job.write_text(json.dumps(_base()), encoding="utf-8")
    spec = load_job_spec(job)
    assert resolve_job_path(spec, "subs.vtt") == tmp_path / "subs.vtt"


def test_committed_autos_chile_jobs_validate():
    jobs = sorted(JOBS.glob("*.json"))
    assert len(jobs) == 3
    for job in jobs:
        spec = load_job_spec(job)
        assert spec.source_path and spec.format == "vertical"
        assert resolve_job_path(spec, spec.subtitles["path"]).is_file()
        assert "suscrib" in spec.outro_text.lower()


def test_build_cut_command_concats_segments(tmp_path: Path):
    cmd = build_cut_command(tmp_path / "in.mp4", [(1.0, 2.5), (4.0, 6.0)], tmp_path / "out.mp4")
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "trim=start=1.000:end=2.500" in fc
    assert "atrim=start=4.000:end=6.000" in fc
    assert "concat=n=2:v=1:a=1" in fc
    assert cmd[-1] == str(tmp_path / "out.mp4")


def test_map_source_cues_follows_jump_cuts():
    cues = [Cue(3.0, 4.0, "a"), Cue(9.0, 11.0, "b"), Cue(12.0, 13.0, "fuera")]
    mapped = map_source_cues(cues, [(2.0, 5.0), (10.0, 11.5)])
    assert [(round(c.start, 2), round(c.end, 2), c.text) for c in mapped] == [
        (1.0, 2.0, "a"),
        (3.0, 4.0, "b"),
    ]


def test_text_to_cues_spans_duration_and_strips_markup():
    cues = text_to_cues("Mirá esto. Un *argentino en Chile* no lo puede creer.", 0.0, 4.0)
    assert cues[0].start == 0.0
    assert cues[-1].end == pytest.approx(4.0)
    assert all(c.text.count("*") % 2 == 0 for c in cues)
    assert strip_markup("hola *mundo*") == "hola mundo"


def test_channel_ass_highlights_in_brand_yellow():
    ass = cues_to_channel_ass([Cue(0, 1, "son *dólares*")], 1080, 1920, center_y=1500)
    assert "{\\c&H0000C8FF&}dólares{\\c&H00FFFFFF&}" in ass
    assert "\\pos(540,1500)" in ass
    assert "DÓLARES" not in ass


def test_channel_layout_band_follows_headline():
    short = get_layout("vertical", ["UNA LÍNEA"])
    tall = get_layout("vertical", ["UNO", "DOS", "TRES"], band_h=820)
    assert short.style == tall.style == "channel"
    assert tall.video_y > short.video_y
    assert tall.video_h == 820 and tall.video_w == 1080
    assert tall.avatar_y + tall.avatar_h <= tall.video_y + tall.video_h + 10


def test_channel_plate_has_brand_bars_and_transparent_band():
    brand = resolve_brand("LibertarioMilei")
    layout = get_layout("vertical", ["«ESTO ES UNA LOCURA»", "ARGENTINO EN CHILE"])
    plate = compose_static_plate(layout, brand, ["«ESTO ES UNA LOCURA»"], source_credit="X")
    mid_band = plate.getpixel((540, layout.video_y + layout.video_h // 2))
    assert mid_band[3] == 0
    assert plate.getpixel((540, 3))[:3] == (0xFF, 0xC8, 0x00)
    assert render_kuka_label("EL KUKA NO LO PUEDE CREER", brand).height == 74


def test_freeze_stills_are_concatenated_around_main(tmp_path: Path):
    layout = get_layout("vertical", ["A", "B"])
    plan = RenderPlan(
        layout=layout,
        base_plate=tmp_path / "plate.png",
        video_path=tmp_path / "src.mp4",
        audio_inputs=[tmp_path / "intro.mp3", tmp_path / "outro.mp3"],
        overlays=[
            OverlayItem(path=tmp_path / "idle.png", x=1, y=2, scale_h=250),
            OverlayItem(path=tmp_path / "idle.png", x=1, y=2, scale_h=250),
        ],
        intro_duration=3.0,
        main_duration=10.0,
        outro_duration=4.0,
        intro_still=tmp_path / "in.png",
        outro_still=tmp_path / "out.png",
    )
    fc = build_filter_complex(plan)
    # idle.png se carga una vez y se divide
    assert "split=2[ov0][ov1]" in fc
    # 0 placa, 1 video, 2 idle, 3-4 audios, 5-6 fotogramas congelados
    assert "[5:v]fps=30" in fc and "[6:v]fps=30" in fc
    assert "[fin][main][fout]concat=n=3:v=1:a=0" in fc
    cmd = build_ffmpeg_command(plan)
    assert cmd[cmd.index("-t") + 1] == "17.000"
    assert str(tmp_path / "out.png") in cmd
