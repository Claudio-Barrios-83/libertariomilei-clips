"""Identidad visual de los canales LibertarioMilei / Soy Liberal."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Brand:
    label: str
    badge_text: str
    yellow: str = "#FFC800"
    white: str = "#FFFFFF"
    black: str = "#0A0A0A"
    video_border: str = "#FFC800"
    credit_text: str = "#C8C8C8"
    subtitle_fill: str = "#FFFFFF"
    subtitle_stroke: str = "#000000"
    bubble_fill: str = "#FFFFFF"
    bubble_text: str = "#000000"


BRANDS: dict[str, Brand] = {
    "LibertarioMilei": Brand(
        label="LibertarioMilei",
        badge_text="LIBERTARIOMILEI",
    ),
    "Soy Liberal": Brand(
        label="Soy Liberal",
        badge_text="SOY LIBERAL",
    ),
}


def resolve_brand(name: str | None) -> Brand:
    key = (name or "LibertarioMilei").strip()
    if key in BRANDS:
        return BRANDS[key]
    # Aceptar variantes sin espacios / mayúsculas distintas.
    normalized = key.replace(" ", "").lower()
    for brand_name, brand in BRANDS.items():
        if brand_name.replace(" ", "").lower() == normalized:
            return brand
    return Brand(label=key, badge_text=key.upper())
