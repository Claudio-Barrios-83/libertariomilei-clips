"""Chroma-key, despill y recorte de sprites PNGTuber (Kuka Wojak)."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

import numpy as np
from PIL import Image

DEFAULT_NAMES: tuple[str, str, str, str] = ("idle", "talk", "shock", "angry")
DEFAULT_KEY = (0, 255, 0)


def _parse_hex(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    if len(value) != 6:
        raise ValueError(f"Color hex inválido: {color}")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def chroma_key_rgba(
    image: Image.Image,
    key_rgb: Sequence[int] = DEFAULT_KEY,
    tolerance: float = 55.0,
    softness: float = 28.0,
    despill: bool = True,
) -> Image.Image:
    """Quita el fondo chroma-key y reduce spill verde en bordes."""
    rgba = image.convert("RGBA")
    arr = np.asarray(rgba).astype(np.float32)
    rgb = arr[:, :, :3]
    key = np.asarray(key_rgb, dtype=np.float32)

    # Distancia euclídea al verde puro + sesgo por canal G dominante.
    dist = np.linalg.norm(rgb - key, axis=2)
    g_dom = rgb[:, :, 1] - np.maximum(rgb[:, :, 0], rgb[:, :, 2])
    greenish = (g_dom > 18) & (rgb[:, :, 1] > 90)

    soft = max(softness, 1.0)
    # Alpha: 0 = transparente (verde), 255 = opaco.
    alpha = np.clip((dist - tolerance) / soft, 0.0, 1.0)
    alpha = np.where(greenish & (dist < tolerance + soft * 1.5), alpha * 0.35, alpha)
    # Forzar transparencia en verde puro.
    pure_green = (dist < tolerance * 0.55) | ((g_dom > 60) & (rgb[:, :, 1] > 180))
    alpha = np.where(pure_green, 0.0, alpha)

    out = arr.copy()
    if despill:
        # Reducir componente verde residual (vectorizado).
        spill_mask = (alpha > 0.05) & (g_dom > 8)
        max_rb = np.maximum(out[:, :, 0], out[:, :, 2])
        out[:, :, 1] = np.where(
            spill_mask,
            np.minimum(out[:, :, 1], max_rb * 0.92 + 12),
            out[:, :, 1],
        )
        # Empujar ligeramente R/B hacia arriba en spill fuerte para matar tinte verde.
        strong = spill_mask & (g_dom > 25)
        out[:, :, 0] = np.where(strong, np.minimum(255, out[:, :, 0] + 6), out[:, :, 0])
        out[:, :, 2] = np.where(strong, np.minimum(255, out[:, :, 2] + 6), out[:, :, 2])

    out[:, :, 3] = alpha * 255.0
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def crop_to_alpha(image: Image.Image, padding: int = 4) -> Image.Image:
    """Recorta al bounding box de píxeles no transparentes."""
    alpha = image.getchannel("A")
    bbox = alpha.getbbox()
    if not bbox:
        return image
    left, top, right, bottom = bbox
    left = max(0, left - padding)
    top = max(0, top - padding)
    right = min(image.width, right + padding)
    bottom = min(image.height, bottom + padding)
    return image.crop((left, top, right, bottom))


def slice_sheet(
    sheet: Image.Image,
    names: Sequence[str] = DEFAULT_NAMES,
) -> dict[str, Image.Image]:
    """Divide una hoja 2x2 en cuatro cuadrantes nombrados."""
    if len(names) != 4:
        raise ValueError("Se requieren exactamente 4 nombres (TL TR BL BR)")
    w, h = sheet.size
    cw, ch = w // 2, h // 2
    boxes = [
        (0, 0, cw, ch),
        (cw, 0, w, ch),
        (0, ch, cw, h),
        (cw, ch, w, h),
    ]
    return {name: sheet.crop(box) for name, box in zip(names, boxes)}


def slice_chroma_sheet(
    sheet_path: Path | str,
    output_dir: Path | str,
    names: Sequence[str] = DEFAULT_NAMES,
    key_hex: str = "#00FF00",
    tolerance: float = 55.0,
    softness: float = 28.0,
    crop: bool = True,
) -> list[Path]:
    """Extrae, limpia y guarda sprites PNG transparentes."""
    sheet_path = Path(sheet_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    sheet = Image.open(sheet_path)
    key_rgb = _parse_hex(key_hex)
    quadrants = slice_sheet(sheet, names)
    written: list[Path] = []
    for name, quad in quadrants.items():
        rgba = chroma_key_rgba(quad, key_rgb=key_rgb, tolerance=tolerance, softness=softness)
        if crop:
            rgba = crop_to_alpha(rgba)
        out = output_dir / f"{name}.png"
        rgba.save(out, "PNG")
        written.append(out)
    return written


def load_avatar_set(avatar_dir: Path | str, names: Iterable[str] = DEFAULT_NAMES) -> dict[str, Path]:
    """Resuelve rutas a sprites existentes."""
    avatar_dir = Path(avatar_dir)
    paths: dict[str, Path] = {}
    for name in names:
        path = avatar_dir / f"{name}.png"
        if not path.exists():
            raise FileNotFoundError(f"Falta sprite de avatar: {path}")
        paths[name] = path
    return paths
