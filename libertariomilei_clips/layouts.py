"""Plantillas visuales vertical (9:16) y horizontal (16:9) LibertarioMilei."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .brand import Brand
from .cta import render_subscribe_badge


@dataclass(frozen=True)
class LayoutSpec:
    name: str
    width: int
    height: int
    video_x: int
    video_y: int
    video_w: int
    video_h: int
    avatar_x: int
    avatar_y: int
    avatar_h: int
    subtitle_margin_v: int
    badge_y: int
    headline_y: int


VERTICAL = LayoutSpec(
    name="vertical",
    width=1080,
    height=1920,
    video_x=40,
    video_y=520,
    video_w=1000,
    video_h=562,
    avatar_x=700,
    avatar_y=1480,
    avatar_h=380,
    subtitle_margin_v=420,
    badge_y=70,
    headline_y=150,
)

HORIZONTAL = LayoutSpec(
    name="horizontal",
    width=1920,
    height=1080,
    video_x=160,
    video_y=140,
    video_w=1280,
    video_h=720,
    avatar_x=1500,
    avatar_y=620,
    avatar_h=400,
    subtitle_margin_v=80,
    badge_y=40,
    headline_y=40,
)


def get_layout(fmt: str) -> LayoutSpec:
    if fmt == "vertical":
        return VERTICAL
    if fmt == "horizontal":
        return HORIZONTAL
    raise ValueError(f"Formato desconocido: {fmt}")


def _font(size: int) -> ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def render_brand_badge(brand: Brand, width: int = 420, height: int = 56) -> Image.Image:
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=height // 2, fill=brand.yellow)
    font = _font(28)
    text = brand.badge_text
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((width - tw) // 2, (height - th) // 2 - 2), text, fill=brand.black, font=font)
    return img


def render_headline_card(
    lines: list[str],
    brand: Brand,
    width: int = 1000,
    height: int = 280,
) -> Image.Image:
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = _font(92 if len(lines) <= 2 else 72)
    y = 10
    for idx, line in enumerate(lines[:3]):
        color = brand.white if idx == 0 else brand.yellow
        text = line.upper()
        # Sombra/borde simple
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3), (-3, -3), (3, 3)):
            draw.text((24 + dx, y + dy), text, font=font, fill=brand.black)
        draw.text((24, y), text, font=font, fill=color)
        bbox = draw.textbbox((0, 0), text, font=font)
        y += (bbox[3] - bbox[1]) + 8
    return img


def render_speech_bubble(text: str, brand: Brand, max_width: int = 360) -> Image.Image:
    font = _font(34)
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = probe.textbbox((0, 0), text.upper(), font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 28, 18
    width = min(max_width, tw + pad_x * 2)
    height = th + pad_y * 2 + 18
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, width - 1, height - 20), radius=24, fill=brand.bubble_fill)
    # Cola
    draw.polygon(
        [(width - 70, height - 22), (width - 30, height - 22), (width - 20, height - 2)],
        fill=brand.bubble_fill,
    )
    draw.text((pad_x, pad_y - 4), text.upper(), font=font, fill=brand.bubble_text)
    return img


def render_base_canvas(layout: LayoutSpec, brand: Brand, headline: list[str]) -> Image.Image:
    """Fondo negro + badge + titular (sin video ni avatar)."""
    canvas = Image.new("RGBA", (layout.width, layout.height), brand.black)
    badge = render_brand_badge(brand)
    if layout.name == "vertical":
        bx = (layout.width - badge.width) // 2
        canvas.alpha_composite(badge, (bx, layout.badge_y))
        headline_img = render_headline_card(headline, brand, width=layout.width - 80, height=320)
        canvas.alpha_composite(headline_img, (40, layout.headline_y))
    else:
        canvas.alpha_composite(badge, (40, layout.badge_y))
        headline_img = render_headline_card(headline, brand, width=900, height=200)
        # Headline a la derecha del badge en horizontal
        canvas.alpha_composite(headline_img, (480, 20))
    return canvas


def render_video_frame_overlay(layout: LayoutSpec, brand: Brand, border: int = 6) -> Image.Image:
    """Marco amarillo alrededor del área de video."""
    img = Image.new("RGBA", (layout.width, layout.height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    x, y, w, h = layout.video_x, layout.video_y, layout.video_w, layout.video_h
    draw.rectangle(
        (x - border, y - border, x + w + border, y + h + border),
        outline=brand.video_border,
        width=border,
    )
    return img


def compose_static_plate(
    layout: LayoutSpec,
    brand: Brand,
    headline: list[str],
    include_subscribe_cta: bool = False,
    subscribe_text: str = "SUSCRIBITE",
) -> Image.Image:
    """Placa estática de branding; opcionalmente con badge SUSCRIBITE (outro)."""
    plate = render_base_canvas(layout, brand, headline)
    plate = Image.alpha_composite(plate, render_video_frame_overlay(layout, brand))
    if include_subscribe_cta:
        if layout.name == "vertical":
            badge = render_subscribe_badge(subscribe_text, brand, width=720, height=140)
            plate.alpha_composite(badge, ((layout.width - badge.width) // 2, 1580))
        else:
            badge = render_subscribe_badge(subscribe_text, brand, width=800, height=120)
            plate.alpha_composite(badge, ((layout.width - badge.width) // 2, 920))
    return plate


def save_plate(path: Path | str, image: Image.Image) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Guardar como PNG RGBA
    image.save(path, "PNG")
    return path
