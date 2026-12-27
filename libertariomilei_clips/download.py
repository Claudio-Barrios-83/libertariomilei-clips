"""Descarga de segmentos de YouTube con yt-dlp."""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

JS_RUNTIME_CANDIDATES = ("deno", "node")


@dataclass
class DownloadResult:
    video_path: Path
    info: dict[str, Any]
    subtitles_path: Path | None = None


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def detect_js_runtime(
    which: Any | None = None,
    candidates: tuple[str, ...] = JS_RUNTIME_CANDIDATES,
) -> str | None:
    """Devuelve el primer runtime JS disponible (`deno` o `node`) o None."""
    lookup = which or shutil.which
    for name in candidates:
        if lookup(name):
            return name
    return None


def resolve_cookies_file(
    cookies_file: str | Path | None = None,
    *,
    env: dict[str, str] | None = None,
) -> Path | None:
    """Resuelve cookies: argumento explícito, luego `YT_COOKIES_FILE` si existe.

    - Si `cookies_file` se pasa y no existe → FileNotFoundError.
    - Si solo hay env y el path no existe → None (sin error).
    """
    if cookies_file is not None:
        path = Path(cookies_file).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"cookies_file no encontrado: {path}")
        return path

    environ = env if env is not None else os.environ
    raw = environ.get("YT_COOKIES_FILE", "").strip()
    if not raw:
        return None
    path = Path(raw).expanduser()
    if path.is_file():
        return path
    logger.warning("YT_COOKIES_FILE apunta a un archivo inexistente: %s", path)
    return None


def build_ytdlp_command(
    url: str,
    start: float,
    end: float,
    out_dir: Path | str,
    basename: str = "source",
    *,
    cookies_file: str | Path | None = None,
    js_runtime: str | None | object = ...,
    env: dict[str, str] | None = None,
    which: Any | None = None,
) -> list[str]:
    """Construye el comando yt-dlp (sin ejecutarlo). Útil para tests."""
    out_dir = Path(out_dir)
    section = f"*{start}-{end}"
    cmd: list[str] = [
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
    ]

    cookies = resolve_cookies_file(cookies_file, env=env)
    if cookies is not None:
        cmd.extend(["--cookies", str(cookies)])

    if js_runtime is ...:
        runtime = detect_js_runtime(which=which)
    else:
        runtime = js_runtime  # type: ignore[assignment]
    if runtime:
        cmd.extend(["--js-runtimes", str(runtime)])

    cmd.append(url)
    return cmd


def download_segment(
    url: str,
    start: float,
    end: float,
    out_dir: Path | str,
    basename: str = "source",
    *,
    cookies_file: str | Path | None = None,
) -> DownloadResult:
    """Descarga un segmento [start, end] en MP4 + subtítulos si existen."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    video_path = out_dir / f"{basename}.mp4"
    info_path = out_dir / f"{basename}.info.json"

    cmd = build_ytdlp_command(
        url,
        start,
        end,
        out_dir,
        basename=basename,
        cookies_file=cookies_file,
    )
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


def build_cut_command(
    source: Path | str,
    segments: list[tuple[float, float]],
    out_path: Path | str,
    fps: int = 30,
) -> list[str]:
    """ffmpeg: recorta uno o varios tramos [inicio, fin] y los une (re-encode exacto)."""
    if not segments:
        raise ValueError("segments vacío")
    parts: list[str] = []
    for i, (start, end) in enumerate(segments):
        parts.append(
            f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS,fps={fps}[v{i}]"
        )
        parts.append(
            f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS,"
            f"aresample=48000[a{i}]"
        )
    joined = "".join(f"[v{i}][a{i}]" for i in range(len(segments)))
    parts.append(f"{joined}concat=n={len(segments)}:v=1:a=1[v][a]")
    return [
        "ffmpeg",
        "-y",
        "-i",
        str(source),
        "-filter_complex",
        ";".join(parts),
        "-map",
        "[v]",
        "-map",
        "[a]",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "16",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(out_path),
    ]


def cut_local_segments(
    source: Path | str,
    segments: list[tuple[float, float]],
    out_dir: Path | str,
    basename: str = "source",
) -> DownloadResult:
    """Equivalente local de download_segment para un video propio (sin YouTube)."""
    source = Path(source)
    if not source.is_file():
        raise FileNotFoundError(f"source_path no encontrado: {source}")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    video_path = out_dir / f"{basename}.mp4"
    _run(build_cut_command(source, segments, video_path))
    return DownloadResult(video_path=video_path, info={"source_path": str(source)})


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
