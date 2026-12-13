#!/usr/bin/env python3
"""Extrae sprites transparentes de una hoja 2x2 con chroma-key verde (#00FF00).

Uso:
  python scripts/slice_avatar.py assets/kuka/kuka_sheet.jpg -o assets/kuka/
  python scripts/slice_avatar.py hoja.png --names idle talk shock angry
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Permitir importar el paquete desde la raíz del repo.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from libertariomilei_clips.avatar import (  # noqa: E402
    DEFAULT_NAMES,
    slice_chroma_sheet,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Recorta sprites PNG transparentes desde una hoja chroma-key 2x2."
    )
    parser.add_argument("sheet", type=Path, help="Ruta a la hoja 2x2 (JPG/PNG)")
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        default=Path("assets/kuka"),
        help="Directorio de salida (default: assets/kuka)",
    )
    parser.add_argument(
        "--names",
        nargs=4,
        default=list(DEFAULT_NAMES),
        metavar=("TL", "TR", "BL", "BR"),
        help="Nombres de archivo sin extensión (orden: TL TR BL BR)",
    )
    parser.add_argument(
        "--key",
        default="#00FF00",
        help="Color chroma-key (default: #00FF00)",
    )
    parser.add_argument(
        "--tolerance",
        type=float,
        default=55.0,
        help="Tolerancia de distancia al verde (default: 55)",
    )
    parser.add_argument(
        "--softness",
        type=float,
        default=28.0,
        help="Suavizado del borde alpha (default: 28)",
    )
    parser.add_argument(
        "--crop",
        action="store_true",
        default=True,
        help="Recortar a bounding box no transparente (default: activo)",
    )
    parser.add_argument(
        "--no-crop",
        action="store_false",
        dest="crop",
        help="Conservar el tamaño completo del cuadrante",
    )
    args = parser.parse_args(argv)

    paths = slice_chroma_sheet(
        sheet_path=args.sheet,
        output_dir=args.output_dir,
        names=tuple(args.names),
        key_hex=args.key,
        tolerance=args.tolerance,
        softness=args.softness,
        crop=args.crop,
    )
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
