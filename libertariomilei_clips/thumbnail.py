"""Generador de thumbnails estilo LibertarioMilei (amarillo / negro / blanco)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .brand import Brand, resolve_brand
from .cta import render_subscribe_badge
from .layouts import render_brand_badge, render_headline_card


def _font(size: int) -> ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ):
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def generate_thumbnail(
    headline: list[str],
    out_path: Path | str,
    brand: Brand | str = "LibertarioMilei",
    avatar_path: Path | str | None = None,
    frame_path: Path | str | None = None,
    subscribe_cta: str = "SUSCRIBITE",
    size: tuple[int, int] = (1280, 720),
) -> Path:
    """Thumbnail 1280x720 con titular impactante, avatar y CTA Suscribite."""
    if isinstance(brand, str):
        brand = resolve_brand(brand)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    w, h = size
    canvas = Image.new("RGBA", (w, h), brand.black)
    draw = ImageDraw.Draw(canvas)

    # Franja amarilla lateral
    draw.rectangle((0, 0, 28, h), fill=brand.yellow)
    draw.rectangle((w - 28, 0, w, h), fill=brand.yellow)

    badge = render_brand_badge(brand, width=380, height=52)
    canvas.alpha_composite(badge, (50, 36))

    headline_img = render_headline_card(headline, brand, width=820, height=280)
    canvas.alpha_composite(headline_img, (40, 120))

    if frame_path and Path(frame_path).exists():
        frame = Image.open(frame_path).convert("RGB")
        frame = frame.resize((520, 292), Image.Resampling.LANCZOS)
        fx, fy = 700, 180
        canvas.paste(frame, (fx, fy))
        draw.rectangle((fx - 4, fy - 4, fx + 520 + 4, fy + 292 + 4), outline=brand.yellow, width=4)

    if avatar_path and Path(avatar_path).exists():
        avatar = Image.open(avatar_path).convert("RGBA")
        target_h = 360
        ratio = target_h / avatar.height
        avatar = avatar.resize((int(avatar.width * ratio), target_h), Image.Resampling.LANCZOS)
        canvas.alpha_composite(avatar, (w - avatar.width - 40, h - avatar.height - 20))

    cta = render_subscribe_badge(subscribe_cta, brand, width=520, height=100)
    canvas.alpha_composite(cta, (50, h - 140))

    canvas.convert("RGB").save(out_path, "JPEG", quality=92)
    return out_path
