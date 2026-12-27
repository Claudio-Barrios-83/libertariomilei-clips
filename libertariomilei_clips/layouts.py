"""Plantillas visuales vertical (9:16) y horizontal (16:9) LibertarioMilei.

La vertical replica el formato actual de los Shorts del canal: bordes amarillos
arriba/abajo, pastilla de marca, titular blanco + amarillo, franja de video a lo
ancho entre dos líneas amarillas, y debajo el mismo video desenfocado y oscuro
con subtítulos grandes y la fuente abajo a la izquierda.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .brand import Brand
from .cta import render_subscribe_badge
from .fonts import headline_font, ui_font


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
    # "channel": franja a lo ancho (crop-fill) + fondo desenfocado; "framed": video encajado.
    style: str = "framed"
    subtitle_center_y: int | None = None
    subtitle_font_size: int = 48
    headline_font_size: int = 0
    headline_pitch: int = 0


# Geometría del formato vertical del canal (medida sobre Shorts publicados, 1080×1920).
CHANNEL_W, CHANNEL_H = 1080, 1920
EDGE_BAR = 10
PILL_Y, PILL_H, PILL_MIN_W = 44, 80, 408
HEADLINE_TOP = 180
HEADLINE_MAX_W = 1000
HEADLINE_MAX_CAP = 110
HEADLINE_MIN_CAP = 56
HEADLINE_PITCH_RATIO = 1.36
HEADLINE_TO_BAND_GAP = 42
BAND_LINE_TOP = 8
BAND_LINE_BOTTOM = 6
DEFAULT_BAND_H = 668
AVATAR_H = 250
AVATAR_MARGIN_R = 40
CREDIT_Y = 1856
LOWER_AREA_DIM = 60  # alpha extra sobre el fondo desenfocado


def _cap_height(font: ImageFont.ImageFont) -> int:
    box = font.getbbox("H")
    return box[3] - box[1]


def headline_metrics(lines: list[str], max_width: int = HEADLINE_MAX_W) -> tuple[int, int, int]:
    """(font_size, cap_height, pitch) para que la línea más ancha entre en max_width."""
    texts = [t.upper() for t in lines[:3]] or ["X"]
    size = 160
    while size > 20:
        font = headline_font(size)
        cap = _cap_height(font)
        widest = max(font.getlength(t) for t in texts) + 4
        if cap <= HEADLINE_MAX_CAP and widest <= max_width:
            break
        size -= 2
    font = headline_font(size)
    cap = max(_cap_height(font), 1)
    return size, cap, int(round(max(cap, HEADLINE_MIN_CAP) * HEADLINE_PITCH_RATIO))


def build_channel_vertical(headline: list[str], band_h: int | None = None) -> LayoutSpec:
    band_h = int(band_h or DEFAULT_BAND_H)
    size, cap, pitch = headline_metrics(headline)
    n = max(1, min(3, len(headline)))
    last_bottom = HEADLINE_TOP + (n - 1) * pitch + cap
    video_y = last_bottom + HEADLINE_TO_BAND_GAP + BAND_LINE_TOP
    band_bottom = video_y + band_h
    avatar_w = int(AVATAR_H * 0.96)
    lower_top = band_bottom + BAND_LINE_BOTTOM
    return LayoutSpec(
        name="vertical",
        width=CHANNEL_W,
        height=CHANNEL_H,
        video_x=0,
        video_y=video_y,
        video_w=CHANNEL_W,
        video_h=band_h,
        avatar_x=CHANNEL_W - AVATAR_MARGIN_R - avatar_w,
        avatar_y=band_bottom + BAND_LINE_BOTTOM - AVATAR_H,
        avatar_h=AVATAR_H,
        subtitle_margin_v=CHANNEL_H - lower_top,
        badge_y=PILL_Y,
        headline_y=HEADLINE_TOP,
        style="channel",
        subtitle_center_y=(lower_top + CHANNEL_H - EDGE_BAR) // 2 - 30,
        subtitle_font_size=96,
        headline_font_size=size,
        headline_pitch=pitch,
    )


VERTICAL = build_channel_vertical(["DEL 211% AL 33%", "DE INFLACIÓN"])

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


def get_layout(
    fmt: str,
    headline: list[str] | None = None,
    band_h: int | None = None,
) -> LayoutSpec:
    if fmt == "vertical":
        if headline or band_h:
            return build_channel_vertical(headline or ["X", "X"], band_h)
        return VERTICAL
    if fmt == "horizontal":
        return HORIZONTAL
    raise ValueError(f"Formato desconocido: {fmt}")


def _font(size: int) -> ImageFont.ImageFont:
    return ui_font(size)


def render_brand_badge(brand: Brand, width: int = PILL_MIN_W, height: int = PILL_H) -> Image.Image:
    font = _font(int(height * 0.56))
    text = brand.badge_text
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbox = probe.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    width = max(width, tw + height + 20)
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=height // 2, fill=brand.yellow)
    draw.text(
        ((width - tw) // 2 - bbox[0], (height - th) // 2 - bbox[1]),
        text,
        fill=brand.black,
        font=font,
    )
    return img


def render_headline_card(
    lines: list[str],
    brand: Brand,
    width: int = 1000,
    height: int = 280,
) -> Image.Image:
    """Titular alineado a la izquierda (thumbnail / horizontal)."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = headline_font(104 if len(lines) <= 2 else 84)
    y = 10
    for idx, line in enumerate(lines[:3]):
        color = brand.white if idx == 0 else brand.yellow
        text = line.upper()
        draw.text((24, y), text, font=font, fill=color, stroke_width=4, stroke_fill=brand.black)
        bbox = draw.textbbox((0, 0), text, font=font)
        y += (bbox[3] - bbox[1]) + 14
    return img


def draw_channel_headline(
    canvas: Image.Image,
    layout: LayoutSpec,
    lines: list[str],
    brand: Brand,
) -> None:
    """Titular centrado: primera línea blanca, el resto amarillo."""
    size = layout.headline_font_size or headline_metrics(lines)[0]
    font = headline_font(size)
    pitch = layout.headline_pitch or headline_metrics(lines)[2]
    draw = ImageDraw.Draw(canvas)
    cap_top_offset = font.getbbox("H")[1]
    for idx, line in enumerate(lines[:3]):
        text = line.upper()
        color = brand.white if idx == 0 else brand.yellow
        w = font.getlength(text)
        y = layout.headline_y + idx * pitch - cap_top_offset
        draw.text(
            ((layout.width - w) / 2, y),
            text,
            font=font,
            fill=color,
            stroke_width=2,
            stroke_fill=color,
        )


def render_kuka_label(text: str, brand: Brand, height: int = 74, max_width: int = 900) -> Image.Image:
    """Etiqueta amarilla sobre Kuka (p. ej. «EL KUKA DEFIENDE AL CHORRO»)."""
    label = text.strip().upper()
    size = int(height * 0.62)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    while True:
        font = _font(size)
        bbox = probe.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if tw + 48 <= max_width or size <= 20:
            break
        size -= 2
    width = tw + 48
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (1, 1, width - 2, height - 2),
        radius=16,
        fill=brand.yellow,
        outline=brand.black,
        width=3,
    )
    draw.text(
        ((width - tw) // 2 - bbox[0], (height - th) // 2 - bbox[1]),
        label,
        font=font,
        fill=brand.black,
    )
    return img


def render_speech_bubble(text: str, brand: Brand, max_width: int = 360) -> Image.Image:
    font = _font(38)
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = probe.textbbox((0, 0), text.upper(), font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 28, 18
    width = min(max_width, tw + pad_x * 2)
    height = th + pad_y * 2 + 18
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((0, 0, width - 1, height - 20), radius=24, fill=brand.bubble_fill)
    draw.polygon(
        [(width - 70, height - 22), (width - 30, height - 22), (width - 20, height - 2)],
        fill=brand.bubble_fill,
    )
    draw.text((pad_x, pad_y - 4 - bbox[1]), text.upper(), font=font, fill=brand.bubble_text)
    return img


def render_base_canvas(
    layout: LayoutSpec,
    brand: Brand,
    headline: list[str],
    source_credit: str | None = None,
) -> Image.Image:
    """Placa de branding (sin video ni avatar)."""
    if layout.style == "channel":
        return _render_channel_canvas(layout, brand, headline, source_credit)
    canvas = Image.new("RGBA", (layout.width, layout.height), brand.black)
    badge = render_brand_badge(brand, width=420, height=56)
    canvas.alpha_composite(badge, (40, layout.badge_y))
    headline_img = render_headline_card(headline, brand, width=900, height=200)
    canvas.alpha_composite(headline_img, (480, 20))
    return canvas


def _render_channel_canvas(
    layout: LayoutSpec,
    brand: Brand,
    headline: list[str],
    source_credit: str | None,
) -> Image.Image:
    w, h = layout.width, layout.height
    band_top, band_bottom = layout.video_y, layout.video_y + layout.video_h
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    # Cabecera opaca; la zona inferior deja ver el fondo desenfocado.
    draw.rectangle((0, 0, w, band_top), fill=brand.black)
    draw.rectangle((0, band_bottom, w, h), fill=(0, 0, 0, LOWER_AREA_DIM))
    draw.rectangle((0, 0, w, EDGE_BAR - 1), fill=brand.yellow)
    draw.rectangle((0, h - EDGE_BAR, w, h), fill=brand.yellow)
    draw.rectangle((0, band_top - BAND_LINE_TOP, w, band_top - 1), fill=brand.yellow)
    draw.rectangle((0, band_bottom, w, band_bottom + BAND_LINE_BOTTOM - 1), fill=brand.yellow)

    badge = render_brand_badge(brand)
    canvas.alpha_composite(badge, ((w - badge.width) // 2, layout.badge_y))
    draw_channel_headline(canvas, layout, headline, brand)

    if source_credit:
        text = source_credit.strip()
        if not text.lower().startswith("fuente"):
            text = f"Fuente: {text}"
        draw.text((40, CREDIT_Y), text, font=_font(30), fill=brand.credit_text)
    return canvas


def render_video_frame_overlay(layout: LayoutSpec, brand: Brand, border: int = 6) -> Image.Image:
    """Marco amarillo alrededor del área de video (formato encajado)."""
    img = Image.new("RGBA", (layout.width, layout.height), (0, 0, 0, 0))
    if layout.style == "channel":
        return img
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
    source_credit: str | None = None,
) -> Image.Image:
    """Placa estática de branding; opcionalmente con badge SUSCRIBITE (outro)."""
    plate = render_base_canvas(layout, brand, headline, source_credit=source_credit)
    plate = Image.alpha_composite(plate, render_video_frame_overlay(layout, brand))
    if include_subscribe_cta:
        if layout.name == "vertical":
            badge = render_subscribe_badge(subscribe_text, brand, width=720, height=140)
            y = layout.video_y + (layout.video_h - badge.height) // 2
            plate.alpha_composite(badge, ((layout.width - badge.width) // 2, y))
        else:
            badge = render_subscribe_badge(subscribe_text, brand, width=800, height=120)
            plate.alpha_composite(badge, ((layout.width - badge.width) // 2, 920))
    return plate


def save_plate(path: Path | str, image: Image.Image) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, "PNG")
    return path
