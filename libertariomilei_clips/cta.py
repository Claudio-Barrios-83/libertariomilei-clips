"""Call-to-action visual de suscripción (outro) para plantillas 9:16 y 16:9."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from .brand import Brand
from .fonts import headline_font


def _load_font(size: int) -> ImageFont.ImageFont:
    return headline_font(size)


def render_subscribe_badge(
    text: str,
    brand: Brand,
    width: int = 720,
    height: int = 140,
) -> Image.Image:
    """Badge amarillo tipo pastilla con campanita + flecha: SUSCRIBITE."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Pastilla principal
    margin = 4
    draw.rounded_rectangle(
        (margin, margin, width - margin, height - margin),
        radius=height // 2,
        fill=brand.yellow,
        outline=brand.white,
        width=4,
    )

    font = _load_font(max(40, int(height * 0.58)))
    label = text.strip().upper() or "SUSCRIBITE"
    # Iconos simples dibujados (campana + flecha) para no depender de emoji fonts.
    bell_x = 48
    cy = height // 2
    # Campana
    draw.ellipse((bell_x - 18, cy - 14, bell_x + 18, cy + 10), fill=brand.black)
    draw.rectangle((bell_x - 20, cy + 6, bell_x + 20, cy + 14), fill=brand.black)
    draw.ellipse((bell_x - 5, cy + 12, bell_x + 5, cy + 22), fill=brand.black)
    # Flecha hacia la campana / CTA
    arrow_x = width - 70
    draw.polygon(
        [
            (arrow_x - 18, cy - 16),
            (arrow_x + 16, cy),
            (arrow_x - 18, cy + 16),
            (arrow_x - 8, cy),
        ],
        fill=brand.black,
    )

    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (width - tw) // 2 - bbox[0]
    ty = (height - th) // 2 - bbox[1]
    draw.text((tx, ty), label, font=font, fill=brand.black)
    return img


def save_subscribe_badge(
    path: Path | str,
    text: str,
    brand: Brand,
    width: int = 720,
    height: int = 140,
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    render_subscribe_badge(text, brand, width=width, height=height).save(path, "PNG")
    return path


def outro_overlay_geometry(fmt: str, layout: Any | None = None) -> dict[str, int]:
    """Posición del badge CTA según formato de salida."""
    if fmt == "vertical":
        if layout is not None:
            # Centrado sobre la franja de video (congelada durante el outro).
            w, h = 720, 140
            return {
                "x": (layout.width - w) // 2,
                "y": layout.video_y + (layout.video_h - h) // 2,
                "w": w,
                "h": h,
            }
        return {"x": 180, "y": 1580, "w": 720, "h": 140}
    # horizontal 16:9
    return {"x": 560, "y": 900, "w": 800, "h": 120}
