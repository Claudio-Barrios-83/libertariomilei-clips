"""Descarga de segmentos de YouTube con yt-dlp."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class DownloadResult:
    video_path: Path
    info: dict[str, Any]
    subtitles_path: Path | None = None


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def download_segment(
    url: str,
    start: float,
    end: float,
    out_dir: Path | str,
    basename: str = "source",
) -> DownloadResult:
    """Descarga un segmento [start, end] en MP4 + subtítulos si existen."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    video_path = out_dir / f"{basename}.mp4"
    info_path = out_dir / f"{basename}.info.json"

    section = f"*{start}-{end}"
    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--force-overwrites",
        "--download-sections",
        section,
        "--force-keyframes-at-cuts",
        "-f",
        "bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/best",
        "--merge-output-format",
        "mp4",
        "--write-info-json",
        "--write-auto-subs",
        "--write-subs",
        "--sub-langs",
        "es.*,es,en.*,en",
        "--convert-subs",
        "vtt",
        "-o",
        str(out_dir / f"{basename}.%(ext)s"),
        url,
    ]
    _run(cmd)

    if not video_path.exists():
        # yt-dlp a veces usa otro nombre si el merge cambia extensión.
        candidates = sorted(out_dir.glob(f"{basename}.*"))
        media = [p for p in candidates if p.suffix.lower() in {".mp4", ".mkv", ".webm"}]
        if not media:
            raise FileNotFoundError(f"No se descargó el video en {out_dir}")
        video_path = media[0]

    info: dict[str, Any] = {}
    if info_path.exists():
        info = json.loads(info_path.read_text(encoding="utf-8"))

    subs = _find_subtitles(out_dir, basename)
    return DownloadResult(video_path=video_path, info=info, subtitles_path=subs)


def _find_subtitles(out_dir: Path, basename: str) -> Path | None:
    patterns = [
        f"{basename}*.es*.vtt",
        f"{basename}*.es.vtt",
        f"{basename}*.vtt",
    ]
    for pattern in patterns:
        matches = sorted(out_dir.glob(pattern))
        if matches:
            return matches[0]
    return None


def probe_duration(path: Path | str) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    result = _run(cmd)
    return float(result.stdout.strip())
