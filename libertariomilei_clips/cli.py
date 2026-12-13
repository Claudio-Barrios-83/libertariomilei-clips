"""CLI principal: libertariomilei-clips / python -m libertariomilei_clips."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from . import __version__
from .avatar import slice_chroma_sheet
from .job_spec import load_job_spec
from .pipeline import run_job
from .thumbnail import generate_thumbnail
from .tts import TTSSettings, VALID_TTS_PROVIDERS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="libertariomilei-clips",
        description=(
            "Pipeline de clips automatizados para LibertarioMilei / Soy Liberal "
            "(TikTok, YouTube Shorts/Long, Facebook Reels)."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="Logs detallados")

    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Ejecutar un job JSON")
    run_p.add_argument("job", type=Path, help="Ruta al job JSON")
    run_p.add_argument("--work-dir", type=Path, default=Path("tmp"))
    run_p.add_argument("--output-dir", type=Path, default=Path("output"))
    run_p.add_argument(
        "--dry-run",
        action="store_true",
        help="Prepara assets/comandos sin descargar YouTube ni llamar TTS",
    )
    run_p.add_argument(
        "--cookies-file",
        type=Path,
        default=None,
        help="Cookies Netscape para yt-dlp (también: job.cookies_file o YT_COOKIES_FILE)",
    )
    run_p.add_argument(
        "--tts-provider",
        choices=sorted(VALID_TTS_PROVIDERS),
        default=None,
        help='Proveedor TTS: "xtts" (Coqui, open-source) o "edge_tts" (default ligero)',
    )
    run_p.add_argument(
        "--voice-sample",
        type=Path,
        default=None,
        help="Clip de referencia (.ogg/.wav, 30–60s) para clonación XTTS",
    )
    run_p.add_argument(
        "--tts-language",
        default=None,
        help='Idioma XTTS (default "es")',
    )
    run_p.add_argument(
        "--no-tts-fallback",
        action="store_true",
        help="No caer a edge_tts si XTTS no está disponible",
    )

    val_p = sub.add_parser("validate", help="Validar un job JSON")
    val_p.add_argument("job", type=Path)

    slice_p = sub.add_parser("slice-avatar", help="Extraer sprites desde hoja chroma-key 2x2")
    slice_p.add_argument("sheet", type=Path)
    slice_p.add_argument("-o", "--output-dir", type=Path, default=Path("assets/kuka"))
    slice_p.add_argument("--key", default="#00FF00")

    thumb_p = sub.add_parser("thumbnail", help="Generar thumbnail de un job o titular")
    thumb_p.add_argument("--job", type=Path, help="Job JSON (opcional)")
    thumb_p.add_argument("--headline", nargs="+", help="Líneas del titular")
    thumb_p.add_argument("--brand", default="LibertarioMilei")
    thumb_p.add_argument("--cta", default="SUSCRIBITE")
    thumb_p.add_argument("-o", "--output", type=Path, default=Path("output/thumb.jpg"))
    thumb_p.add_argument("--avatar", type=Path, default=Path("assets/kuka/shock.png"))

    return parser


def _apply_run_overrides(spec, args) -> None:
    """Aplica flags CLI encima del JobSpec cargado."""
    if args.cookies_file is not None:
        spec.cookies_file = str(args.cookies_file)

    tts = spec.tts if isinstance(spec.tts, TTSSettings) else TTSSettings()
    changed = False
    if args.tts_provider is not None:
        tts.provider = args.tts_provider
        changed = True
    if args.voice_sample is not None:
        tts.voice_sample_path = str(args.voice_sample)
        changed = True
    if args.tts_language is not None:
        tts.language = args.tts_language
        changed = True
    if args.no_tts_fallback:
        tts.fallback_to_edge = False
        changed = True
    if changed:
        # Re-validar provider / language
        tts.__post_init__()
        spec.tts = tts


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )

    if args.command == "validate":
        spec = load_job_spec(args.job)
        print(f"OK: {args.job}")
        print(f"  brand={spec.brand} format={spec.format}")
        print(f"  subscribe_cta={spec.subscribe_cta}")
        print(f"  tts.provider={spec.tts.provider}")
        print(f"  cookies_file={spec.cookies_file}")
        print(f"  outro_text={spec.outro_text}")
        return 0

    if args.command == "slice-avatar":
        paths = slice_chroma_sheet(args.sheet, args.output_dir, key_hex=args.key)
        for p in paths:
            print(p)
        return 0

    if args.command == "thumbnail":
        if args.job:
            spec = load_job_spec(args.job)
            headline = spec.headline_lines
            brand = spec.brand
            cta = spec.subscribe_cta
        else:
            if not args.headline:
                parser.error("Indicá --job o --headline")
            headline = args.headline
            brand = args.brand
            cta = args.cta
        path = generate_thumbnail(
            headline=headline,
            out_path=args.output,
            brand=brand,
            avatar_path=args.avatar if args.avatar.exists() else None,
            subscribe_cta=cta,
        )
        print(path)
        return 0

    if args.command == "run":
        spec = load_job_spec(args.job)
        _apply_run_overrides(spec, args)
        results = run_job(
            spec,
            work_dir=args.work_dir,
            output_dir=args.output_dir,
            dry_run=args.dry_run,
        )
        for key, path in results.items():
            print(f"{key}: {path}")
        return 0

    parser.error(f"Comando desconocido: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
