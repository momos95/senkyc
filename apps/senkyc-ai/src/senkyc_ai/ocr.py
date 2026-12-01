"""Moteurs de reconnaissance de texte (OCR) derrière une interface unique.

Un moteur absent ou impossible à charger lève ``OcrEngineUnavailable`` : le service répond alors 503 et ne
fabrique JAMAIS de résultat (fail-closed). Aucun moteur n'est actif par défaut.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Protocol

logger = logging.getLogger(__name__)


class OcrEngineUnavailable(RuntimeError):
    """Le moteur n'est pas installé, ou ses modèles n'ont pas pu être chargés."""


@dataclass(frozen=True)
class OcrLine:
    text: str
    confidence: float


class OcrEngine(Protocol):
    name: str

    def recognize(self, image: bytes) -> list[OcrLine]:
        """Texte reconnu, ligne par ligne, dans l'ordre de lecture."""
        ...


class DoctrEngine:
    """docTR (https://github.com/mindee/doctr), chargé à la première utilisation.

    Dépendance facultative : ``pip install '.[ocr]'``. Les modèles pré-entraînés sont téléchargés au premier
    chargement (accès réseau) ou lus dans le cache docTR : en environnement fermé, fournir ce cache.
    L'API de docTR a été utilisée d'après sa documentation et N'A PAS été exécutée lors de l'écriture.
    """

    name = "doctr"

    def __init__(self) -> None:
        self._predictor = None
        self._lock = threading.Lock()

    def _load(self):  # noqa: ANN202 - type du prédicteur propre à docTR
        if self._predictor is not None:
            return self._predictor
        with self._lock:
            if self._predictor is None:
                try:
                    from doctr.models import ocr_predictor
                except ImportError as exc:
                    raise OcrEngineUnavailable("docTR n'est pas installé (pip install '.[ocr]')") from exc
                try:
                    self._predictor = ocr_predictor(pretrained=True)
                except Exception as exc:  # téléchargement des modèles, mémoire, format de cache...
                    logger.error("docTR models could not be loaded: %s", type(exc).__name__)
                    raise OcrEngineUnavailable("Les modèles docTR n'ont pas pu être chargés") from exc
        return self._predictor

    def recognize(self, image: bytes) -> list[OcrLine]:
        predictor = self._load()
        from doctr.io import DocumentFile

        result = predictor(DocumentFile.from_images([image]))
        lines: list[OcrLine] = []
        for page in result.pages:
            for block in page.blocks:
                for line in block.lines:
                    words = [w for w in line.words if w.value]
                    if not words:
                        continue
                    text = " ".join(w.value for w in words)
                    confidence = sum(float(w.confidence) for w in words) / len(words)
                    lines.append(OcrLine(text=text, confidence=confidence))
        return lines


KNOWN_ENGINES = ("none", "doctr")


def build_engine(name: str) -> OcrEngine | None:
    """``None`` pour « aucun moteur » ; un nom inconnu fait échouer le démarrage."""
    if name == "none":
        return None
    if name == "doctr":
        return DoctrEngine()
    raise ValueError(f"Moteur OCR inconnu : {name!r} (attendu : {', '.join(KNOWN_ENGINES)})")
