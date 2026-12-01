"""Configuration lue depuis l'environnement (aucun secret par défaut)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from .ocr import KNOWN_ENGINES

_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


@dataclass(frozen=True)
class Settings:
    # Jeton partagé avec l'API Java. S'il est absent, /v1/* est refermé (fail-closed).
    internal_token: str | None = None
    log_level: str = "INFO"
    # "none" (défaut : l'extraction répond 503) ou "doctr". Un nom inconnu fait échouer le démarrage.
    ocr_engine: str = "none"

    @classmethod
    def from_env(cls) -> Settings:
        token = os.environ.get("SENKYC_AI_INTERNAL_TOKEN", "").strip() or None
        level = os.environ.get("SENKYC_AI_LOG_LEVEL", "INFO").strip().upper()
        engine = os.environ.get("SENKYC_AI_OCR_ENGINE", "none").strip().lower() or "none"
        if engine not in KNOWN_ENGINES:
            raise ValueError(f"SENKYC_AI_OCR_ENGINE inconnu : {engine!r} (attendu : {', '.join(KNOWN_ENGINES)})")
        return cls(internal_token=token, log_level=level if level in _LOG_LEVELS else "INFO", ocr_engine=engine)

    def __repr__(self) -> str:  # ne jamais journaliser le jeton
        token = "<set>" if self.internal_token else "<unset>"
        return f"Settings(internal_token={token}, log_level={self.log_level!r}, ocr_engine={self.ocr_engine!r})"
