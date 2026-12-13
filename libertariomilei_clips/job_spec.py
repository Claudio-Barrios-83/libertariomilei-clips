"""Validación y carga de especificaciones JSON de trabajo."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

from .tts import TTSSettings, VALID_TTS_PROVIDERS


VALID_FORMATS = {"vertical", "horizontal", "both"}
VALID_REACTIONS = {"idle", "talk", "shock", "angry"}
DEFAULT_SUBSCRIBE_CTA = "SUSCRIBITE"
DEFAULT_OUTRO_TEMPLATE = (
    "Si te gustó este clip, suscribite al canal {brand} y activá la campanita. "
    "¡Nos vemos en el próximo video!"
)


@dataclass
class ReactionCue:
    at: float
    expression: str = "shock"
    bubble: str | None = None
    duration: float = 2.0

    def __post_init__(self) -> None:
        if self.expression not in VALID_REACTIONS:
            raise ValueError(f"Expresión inválida: {self.expression}")
        if self.at < 0:
            raise ValueError("ReactionCue.at no puede ser negativo")
        if self.duration <= 0:
            raise ValueError("ReactionCue.duration debe ser > 0")


@dataclass
class JobSpec:
    youtube_url: str
    start: float | str
    end: float | str
    headline: list[str] | str
    brand: str = "LibertarioMilei"
    format: str = "vertical"
    intro_text: str | None = None
    outro_text: str | None = None
    voice: str = "es-AR-TomasNeural"
    voice_rate: str = "+8%"
    reactions: list[ReactionCue] = field(default_factory=list)
    subtitles: dict[str, Any] = field(default_factory=lambda: {"source": "auto"})
    generate_thumbnail: bool = True
    subscribe_cta: str = DEFAULT_SUBSCRIBE_CTA
    output_basename: str | None = None
    avatar_dir: str = "assets/kuka"
    cookies_file: str | None = None
    tts: TTSSettings = field(default_factory=TTSSettings)

    def __post_init__(self) -> None:
        if not self.youtube_url:
            raise ValueError("youtube_url es obligatorio")
        if self.format not in VALID_FORMATS:
            raise ValueError(f"format debe ser uno de {sorted(VALID_FORMATS)}")
        self.start_sec = parse_timestamp(self.start)
        self.end_sec = parse_timestamp(self.end)
        if self.end_sec <= self.start_sec:
            raise ValueError("end debe ser mayor que start")
        if isinstance(self.headline, str):
            self.headline_lines = [line.strip() for line in self.headline.split("\n") if line.strip()]
        else:
            self.headline_lines = [str(x).strip() for x in self.headline if str(x).strip()]
        if not self.headline_lines:
            raise ValueError("headline no puede estar vacío")
        if not self.subscribe_cta.strip():
            raise ValueError("subscribe_cta no puede estar vacío")
        if self.outro_text is None:
            self.outro_text = DEFAULT_OUTRO_TEMPLATE.format(brand=self.brand)
        elif "suscrib" not in self.outro_text.lower():
            # Garantizar CTA de suscripción en el guion/TTS del outro.
            self.outro_text = (
                f"{self.outro_text.rstrip()} "
                f"Suscribite a {self.brand} y activá la campanita."
            )
        if self.intro_text is None:
            self.intro_text = f"Mirá esto. En {self.brand} te lo contamos sin filtro."
        if isinstance(self.tts, dict):
            self.tts = _coerce_tts(self.tts)
        elif not isinstance(self.tts, TTSSettings):
            raise ValueError("tts debe ser un objeto")

    @property
    def duration(self) -> float:
        return self.end_sec - self.start_sec

    def formats(self) -> list[str]:
        if self.format == "both":
            return ["vertical", "horizontal"]
        return [self.format]


def parse_timestamp(value: float | int | str) -> float:
    """Acepta segundos o timestamps HH:MM:SS / MM:SS."""
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        raise ValueError("timestamp vacío")
    if ":" not in text:
        return float(text)
    parts = [float(p) for p in text.split(":")]
    if len(parts) == 2:
        minutes, seconds = parts
        return minutes * 60 + seconds
    if len(parts) == 3:
        hours, minutes, seconds = parts
        return hours * 3600 + minutes * 60 + seconds
    raise ValueError(f"timestamp inválido: {value}")


def _coerce_reactions(raw: Any) -> list[ReactionCue]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ValueError("reactions debe ser una lista")
    cues: list[ReactionCue] = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("cada reaction debe ser un objeto")
        cues.append(
            ReactionCue(
                at=parse_timestamp(item.get("at", 0)),
                expression=str(item.get("expression", "shock")),
                bubble=item.get("bubble"),
                duration=float(item.get("duration", 2.0)),
            )
        )
    return cues


def _coerce_tts(raw: Any) -> TTSSettings:
    if raw is None:
        return TTSSettings()
    if isinstance(raw, TTSSettings):
        return raw
    if not isinstance(raw, dict):
        raise ValueError("tts debe ser un objeto")
    known = {f.name for f in fields(TTSSettings)}
    unknown = set(raw) - known
    if unknown:
        raise ValueError(f"Campos desconocidos en tts: {sorted(unknown)}")
    payload = dict(raw)
    if "fallback_to_edge" in payload:
        payload["fallback_to_edge"] = bool(payload["fallback_to_edge"])
    return TTSSettings(**payload)


def job_spec_from_dict(data: dict[str, Any]) -> JobSpec:
    known = {f.name for f in fields(JobSpec)}
    unknown = set(data) - known
    if unknown:
        raise ValueError(f"Campos desconocidos en el job: {sorted(unknown)}")
    payload = dict(data)
    payload["reactions"] = _coerce_reactions(payload.get("reactions"))
    payload["tts"] = _coerce_tts(payload.get("tts"))
    return JobSpec(**payload)


def load_job_spec(path: Path | str) -> JobSpec:
    path = Path(path)
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("El job JSON debe ser un objeto")
    return job_spec_from_dict(data)


def validate_job_file(path: Path | str) -> JobSpec:
    """Carga y valida; útil para tests y dry-run del CLI."""
    return load_job_spec(path)


# Re-export for callers that inspect providers via job_spec
__all__ = [
    "DEFAULT_OUTRO_TEMPLATE",
    "DEFAULT_SUBSCRIBE_CTA",
    "JobSpec",
    "ReactionCue",
    "TTSSettings",
    "VALID_FORMATS",
    "VALID_REACTIONS",
    "VALID_TTS_PROVIDERS",
    "job_spec_from_dict",
    "load_job_spec",
    "parse_timestamp",
    "validate_job_file",
]
