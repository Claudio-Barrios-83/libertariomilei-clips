"""Síntesis de voz pluggable: Coqui XTTS-v2 (open-source) + edge-tts (fallback)."""

from __future__ import annotations

import asyncio
import logging
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

logger = logging.getLogger(__name__)

VALID_TTS_PROVIDERS = frozenset({"xtts", "edge_tts"})
DEFAULT_EDGE_VOICE = "es-AR-TomasNeural"
DEFAULT_EDGE_RATE = "+8%"
DEFAULT_TTS_LANGUAGE = "es"
XTTS_SAMPLE_RATE = 22050


@dataclass
class TTSSettings:
    """Configuración de proveedor TTS (también embebida en JobSpec.tts)."""

    provider: str = "edge_tts"
    voice_sample_path: str | None = None
    language: str = DEFAULT_TTS_LANGUAGE
    fallback_to_edge: bool = True

    def __post_init__(self) -> None:
        provider = (self.provider or "edge_tts").strip().lower()
        if provider not in VALID_TTS_PROVIDERS:
            raise ValueError(
                f"tts.provider debe ser uno de {sorted(VALID_TTS_PROVIDERS)}, got {self.provider!r}"
            )
        self.provider = provider
        self.language = (self.language or DEFAULT_TTS_LANGUAGE).strip() or DEFAULT_TTS_LANGUAGE


class TTSProvider(Protocol):
    name: str

    def synthesize(self, text: str, out_path: Path) -> Path: ...


def is_xtts_available() -> bool:
    """True si Coqui TTS / torch están importables (weights se descargan al primer uso)."""
    try:
        import TTS  # noqa: F401
        import torch  # noqa: F401
    except ImportError:
        return False
    return True


def build_ogg_to_wav_command(
    src: Path | str,
    dst: Path | str,
    *,
    sample_rate: int = XTTS_SAMPLE_RATE,
) -> list[str]:
    """Comando ffmpeg: .ogg (u otro) → WAV mono 22.05 kHz para XTTS."""
    return [
        "ffmpeg",
        "-y",
        "-i",
        str(src),
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        str(dst),
    ]


def ensure_xtts_reference_wav(
    voice_sample_path: Path | str,
    work_dir: Path | str | None = None,
) -> Path:
    """Asegura un WAV mono 22.05 kHz; convierte .ogg (u otros) vía ffmpeg si hace falta."""
    src = Path(voice_sample_path)
    if not src.is_file():
        raise FileNotFoundError(f"voice_sample_path no encontrado: {src}")

    if src.suffix.lower() == ".wav":
        return src

    out_dir = Path(work_dir) if work_dir else src.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / f"{src.stem}_xtts_ref.wav"
    if dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
        return dst

    cmd = build_ogg_to_wav_command(src, dst)
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    return dst


def select_tts_provider(
    settings: TTSSettings,
    *,
    xtts_available: bool | None = None,
) -> str:
    """Elige proveedor efectivo (`xtts` o `edge_tts`) con fallback opcional."""
    want = settings.provider
    if want == "edge_tts":
        return "edge_tts"

    available = is_xtts_available() if xtts_available is None else xtts_available
    if available:
        return "xtts"
    if settings.fallback_to_edge:
        logger.warning(
            "XTTS no disponible (falta coqui-tts/torch); usando edge_tts como fallback"
        )
        return "edge_tts"
    raise RuntimeError(
        "Proveedor xtts solicitado pero Coqui TTS / torch no están instalados. "
        "Instalá con: pip install -r requirements-voice-clone.txt "
        "o activá fallback_to_edge / usá provider edge_tts."
    )


async def _synthesize_edge_async(
    text: str,
    out_path: Path,
    voice: str = DEFAULT_EDGE_VOICE,
    rate: str = DEFAULT_EDGE_RATE,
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


def synthesize_edge_tts(
    text: str,
    out_path: Path | str,
    voice: str = DEFAULT_EDGE_VOICE,
    rate: str = DEFAULT_EDGE_RATE,
) -> Path:
    out_path = Path(out_path)
    return asyncio.run(_synthesize_edge_async(text, out_path, voice=voice, rate=rate))


def synthesize_xtts(
    text: str,
    out_path: Path | str,
    voice_sample_path: Path | str,
    *,
    language: str = DEFAULT_TTS_LANGUAGE,
    work_dir: Path | str | None = None,
) -> Path:
    """Clona voz con Coqui XTTS-v2 (100% open-source)."""
    try:
        from TTS.api import TTS
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "Falta Coqui TTS. Instalá con: pip install -r requirements-voice-clone.txt"
        ) from exc

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ref_wav = ensure_xtts_reference_wav(voice_sample_path, work_dir=work_dir or out_path.parent)

    tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    # XTTS escribe WAV; si el destino es .mp3 convertimos después.
    if out_path.suffix.lower() == ".wav":
        tts.tts_to_file(
            text=text,
            file_path=str(out_path),
            speaker_wav=str(ref_wav),
            language=language,
        )
        return out_path

    tmp_wav = out_path.with_suffix(".xtts.wav")
    tts.tts_to_file(
        text=text,
        file_path=str(tmp_wav),
        speaker_wav=str(ref_wav),
        language=language,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(tmp_wav),
            "-codec:a",
            "libmp3lame",
            "-qscale:a",
            "2",
            str(out_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    tmp_wav.unlink(missing_ok=True)
    return out_path


def synthesize_speech(
    text: str,
    out_path: Path | str,
    voice: str = DEFAULT_EDGE_VOICE,
    rate: str = DEFAULT_EDGE_RATE,
    *,
    settings: TTSSettings | None = None,
    work_dir: Path | str | None = None,
    xtts_available: bool | None = None,
) -> Path:
    """Genera audio TTS según el proveedor configurado (con fallback a edge_tts)."""
    cfg = settings or TTSSettings()
    provider = select_tts_provider(cfg, xtts_available=xtts_available)
    out_path = Path(out_path)

    if provider == "xtts":
        if not cfg.voice_sample_path:
            if cfg.fallback_to_edge:
                logger.warning(
                    "xtts requiere tts.voice_sample_path; usando edge_tts como fallback"
                )
                return synthesize_edge_tts(text, out_path, voice=voice, rate=rate)
            raise ValueError(
                "tts.provider=xtts requiere tts.voice_sample_path "
                "(clip de referencia .ogg/.wav de 30–60s)"
            )
        try:
            return synthesize_xtts(
                text,
                out_path,
                cfg.voice_sample_path,
                language=cfg.language,
                work_dir=work_dir,
            )
        except Exception as exc:
            if not cfg.fallback_to_edge:
                raise
            logger.warning("XTTS falló (%s); usando edge_tts como fallback", exc)
            return synthesize_edge_tts(text, out_path, voice=voice, rate=rate)

    return synthesize_edge_tts(text, out_path, voice=voice, rate=rate)


def ensure_subscribe_phrase(text: str, brand: str, cta: str = "Suscribite") -> str:
    """Asegura que el guion del outro invite a suscribirse."""
    lowered = text.lower()
    if "suscrib" in lowered or cta.lower() in lowered:
        return text
    return f"{text.rstrip()} {cta} a {brand} y activá la campanita."
