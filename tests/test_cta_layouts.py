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
        arr = np.asarray(plate)
        # Debe haber píxeles amarillos del badge CTA (R≈255 G≈255 B≈0)
        yellow = (
            (arr[:, :, 0] > 240)
            & (arr[:, :, 1] > 240)
            & (arr[:, :, 2] < 40)
            & (arr[:, :, 3] > 200)
        )
        assert yellow.sum() > 1000, f"Falta CTA amarillo en {fmt}"
