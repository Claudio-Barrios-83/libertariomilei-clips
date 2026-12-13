"""Síntesis de voz argentina con edge-tts."""

from __future__ import annotations

import asyncio
from pathlib import Path


async def _synthesize_async(
    text: str,
    out_path: Path,
    voice: str = "es-AR-TomasNeural",
    rate: str = "+8%",
) -> Path:
    try:
        import edge_tts
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "Falta edge-tts. Instalá dependencias con: pip install -r requirements.txt"
        ) from exc

    out_path.parent.mkdir(parents=True, exist_ok=True)
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(out_path))
    return out_path


def synthesize_speech(
    text: str,
    out_path: Path | str,
    voice: str = "es-AR-TomasNeural",
    rate: str = "+8%",
) -> Path:
    """Genera un MP3/audio TTS de forma síncrona."""
    out_path = Path(out_path)
    return asyncio.run(_synthesize_async(text, out_path, voice=voice, rate=rate))


def ensure_subscribe_phrase(text: str, brand: str, cta: str = "Suscribite") -> str:
    """Asegura que el guion del outro invite a suscribirse."""
    lowered = text.lower()
    if "suscrib" in lowered or cta.lower() in lowered:
        return text
    return f"{text.rstrip()} {cta} a {brand} y activá la campanita."
