"""Call-to-action visual de suscripción (outro) para plantillas 9:16 y 16:9."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .brand import Brand


def _load_font(size: int, bold: bool = True) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ]
    if not bold:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ] + candidates
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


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

    font = _load_font(max(36, height // 2 - 10))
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
    tx = (width - tw) // 2
    ty = (height - th) // 2 - 4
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


def outro_overlay_geometry(fmt: str) -> dict[str, int]:
    """Posición del badge CTA según formato de salida."""
    if fmt == "vertical":
        # Centrado bajo el marco de video / zona de subtítulos, bien visible.
        return {"x": 180, "y": 1580, "w": 720, "h": 140}
    # horizontal 16:9
    return {"x": 560, "y": 900, "w": 800, "h": 120}
