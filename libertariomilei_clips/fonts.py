"""Tipografías del canal (Barlow, OFL) con fallback a fuentes del sistema."""

from __future__ import annotations

from pathlib import Path

from PIL import ImageFont

FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"

HEADLINE_FONT = FONTS_DIR / "BarlowCondensed-Black.ttf"
UI_FONT = FONTS_DIR / "BarlowSemiCondensed-ExtraBold.ttf"
# Nombre de familia que libass resuelve al cargar FONTS_DIR (ass=...:fontsdir=...).
SUBTITLE_FONT_NAME = "Barlow Semi Condensed ExtraBold"

_FALLBACKS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
)


def load_font(path: Path, size: int) -> ImageFont.ImageFont:
    for candidate in (path, *_FALLBACKS):
        if Path(candidate).exists():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def headline_font(size: int) -> ImageFont.ImageFont:
    return load_font(HEADLINE_FONT, size)


def ui_font(size: int) -> ImageFont.ImageFont:
    return load_font(UI_FONT, size)
