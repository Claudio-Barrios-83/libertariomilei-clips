"""CTA Suscribite presente en placas de outro vertical y horizontal."""

from __future__ import annotations

import numpy as np

from libertariomilei_clips.brand import resolve_brand
from libertariomilei_clips.layouts import compose_static_plate, get_layout


def test_outro_plate_contains_yellow_cta_pixels():
    brand = resolve_brand("LibertarioMilei")
    headline = ["DEL 211% AL 33%", "DE INFLACIÓN"]
    for fmt in ("vertical", "horizontal"):
        layout = get_layout(fmt)
        plate = compose_static_plate(
            layout,
            brand,
            headline,
            include_subscribe_cta=True,
            subscribe_text="SUSCRIBITE",
        )
        assert plate.size == (layout.width, layout.height)
        arr = np.asarray(plate).astype(int)
        # Píxeles amarillos de marca dentro de la zona del badge CTA (no bordes ni titular)
        r, g, b = (int(brand.yellow[i : i + 2], 16) for i in (1, 3, 5))
        if fmt == "vertical":
            y0 = layout.video_y + (layout.video_h - 140) // 2
            region = arr[y0 : y0 + 140, 180:900]
        else:
            region = arr[920:1040, 560:1360]
        yellow = (
            (abs(region[:, :, 0] - r) < 12)
            & (abs(region[:, :, 1] - g) < 12)
            & (abs(region[:, :, 2] - b) < 12)
            & (region[:, :, 3] > 200)
        )
        assert yellow.sum() > 1000, f"Falta CTA amarillo en {fmt}"
