"""Tests de chroma-key, transparencia y recorte de avatares."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from libertariomilei_clips.avatar import (
    chroma_key_rgba,
    crop_to_alpha,
    load_avatar_set,
    slice_chroma_sheet,
    slice_sheet,
)


ROOT = Path(__file__).resolve().parents[1]
SHEET = ROOT / "assets" / "kuka" / "kuka_sheet.jpg"
KUKA_DIR = ROOT / "assets" / "kuka"


@pytest.fixture(scope="module")
def sliced(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("kuka")
    slice_chroma_sheet(SHEET, out)
    return out


def test_sheet_exists():
    assert SHEET.exists()
    im = Image.open(SHEET)
    assert im.size == (1024, 1024)


def test_slice_sheet_quadrants():
    sheet = Image.open(SHEET)
    quads = slice_sheet(sheet)
    assert set(quads) == {"idle", "talk", "shock", "angry"}
    for img in quads.values():
        assert img.size == (512, 512)


def test_chroma_removes_green_background():
    sheet = Image.open(SHEET)
    quad = slice_sheet(sheet)["idle"]
    rgba = chroma_key_rgba(quad)
    arr = np.asarray(rgba)
    # Esquinas deberían ser transparentes (fondo verde).
    corners = [arr[2, 2, 3], arr[2, -3, 3], arr[-3, 2, 3], arr[-3, -3, 3]]
    assert all(a < 20 for a in corners)
    # Centro del personaje debería tener alpha alto.
    cy, cx = arr.shape[0] // 2, arr.shape[1] // 2
    assert arr[cy, cx, 3] > 200


def test_sliced_pngs_have_transparency(sliced: Path):
    for name in ("idle", "talk", "shock", "angry"):
        path = sliced / f"{name}.png"
        assert path.exists()
        im = Image.open(path)
        assert im.mode == "RGBA"
        alpha = np.asarray(im.getchannel("A"))
        assert alpha.min() == 0
        assert alpha.max() == 255


def test_crop_to_alpha_shrinks():
    img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    for x in range(40, 60):
        for y in range(40, 60):
            img.putpixel((x, y), (255, 0, 0, 255))
    cropped = crop_to_alpha(img, padding=2)
    assert cropped.width < 100
    assert cropped.height < 100


def test_committed_assets_loadable():
    # Tras el setup del repo, assets/kuka/*.png deben existir.
    if not (KUKA_DIR / "idle.png").exists():
        pytest.skip("sprites aún no generados en assets/kuka")
    paths = load_avatar_set(KUKA_DIR)
    assert set(paths) == {"idle", "talk", "shock", "angry"}
