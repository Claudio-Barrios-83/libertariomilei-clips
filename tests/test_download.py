"""Tests de generación de comandos yt-dlp (cookies + JS runtime)."""

from __future__ import annotations

from pathlib import Path

import pytest

from libertariomilei_clips.download import (
    build_ytdlp_command,
    detect_js_runtime,
    resolve_cookies_file,
)


def test_detect_js_runtime_prefers_deno():
    def which(name: str):
        return "/usr/bin/deno" if name == "deno" else None

    assert detect_js_runtime(which=which) == "deno"


def test_detect_js_runtime_falls_back_to_node():
    def which(name: str):
        return "/usr/bin/node" if name == "node" else None

    assert detect_js_runtime(which=which) == "node"


def test_detect_js_runtime_none():
    assert detect_js_runtime(which=lambda _n: None) is None


def test_build_ytdlp_without_cookies_or_js(tmp_path: Path):
    cmd = build_ytdlp_command(
        "https://www.youtube.com/watch?v=abc",
        12.0,
        42.0,
        tmp_path,
        basename="source",
        js_runtime=None,
        env={},
    )
    assert cmd[0] == "yt-dlp"
    assert "--cookies" not in cmd
    assert "--js-runtimes" not in cmd
    assert cmd[-1] == "https://www.youtube.com/watch?v=abc"
    assert "*12.0-42.0" in cmd


def test_build_ytdlp_with_explicit_cookies_file(tmp_path: Path):
    cookies = tmp_path / "yt-cookies.txt"
    cookies.write_text("# Netscape\n", encoding="utf-8")
    cmd = build_ytdlp_command(
        "https://youtu.be/x",
        0,
        10,
        tmp_path,
        cookies_file=cookies,
        js_runtime=None,
        env={},
    )
    assert "--cookies" in cmd
    assert str(cookies) in cmd


def test_build_ytdlp_uses_env_cookies_when_file_exists(tmp_path: Path):
    cookies = tmp_path / "from-env.cookies"
    cookies.write_text("# Netscape\n", encoding="utf-8")
    cmd = build_ytdlp_command(
        "https://youtu.be/x",
        0,
        10,
        tmp_path,
        cookies_file=None,
        js_runtime=None,
        env={"YT_COOKIES_FILE": str(cookies)},
    )
    assert "--cookies" in cmd
    assert str(cookies) in cmd


def test_env_cookies_ignored_if_missing(tmp_path: Path):
    missing = tmp_path / "nope.txt"
    cmd = build_ytdlp_command(
        "https://youtu.be/x",
        0,
        10,
        tmp_path,
        cookies_file=None,
        js_runtime=None,
        env={"YT_COOKIES_FILE": str(missing)},
    )
    assert "--cookies" not in cmd


def test_explicit_cookies_missing_raises(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="cookies_file"):
        resolve_cookies_file(tmp_path / "missing-cookies.txt")


def test_build_ytdlp_adds_js_runtimes(tmp_path: Path):
    cmd = build_ytdlp_command(
        "https://youtu.be/x",
        1,
        2,
        tmp_path,
        js_runtime="deno",
        env={},
    )
    assert "--js-runtimes" in cmd
    idx = cmd.index("--js-runtimes")
    assert cmd[idx + 1] == "deno"


def test_build_ytdlp_auto_detects_js_runtime(tmp_path: Path):
    cmd = build_ytdlp_command(
        "https://youtu.be/x",
        1,
        2,
        tmp_path,
        env={},
        which=lambda name: "/bin/node" if name == "node" else None,
    )
    assert "--js-runtimes" in cmd
    assert "node" in cmd
