"""Extraction d'informations d'un document à partir de sa zone lisible par machine (MRZ).

Minimisation : le texte brut reconnu n'est jamais renvoyé ni journalisé, seulement les champs de la MRZ
analysée et le résultat de ses contrôles. Le corps de la requête est l'image elle-même (JPEG ou PNG).
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from ..mrz import MrzError, MrzResult, find_mrz_lines, parse_mrz
from ..ocr import OcrEngineUnavailable

logger = logging.getLogger(__name__)
router = APIRouter()

MAX_IMAGE_BYTES = 8 * 1024 * 1024
_JPEG = b"\xff\xd8\xff"
_PNG = b"\x89PNG\r\n\x1a\n"


class MrzFields(BaseModel):
    format: str
    document_code: str
    issuing_country: str
    document_number: str
    surname: str
    given_names: str
    nationality: str
    birth_date: date | None
    sex: str
    expiry_date: date | None
    optional_data: str


class ExtractResponse(BaseModel):
    # MRZ_VALID : toutes les clés de contrôle sont bonnes. MRZ_CHECK_FAILED : au moins une est fausse (les
    # champs sont fournis à titre indicatif, à ne PAS considérer comme fiables). MRZ_NOT_FOUND : aucune MRZ.
    status: Literal["MRZ_VALID", "MRZ_CHECK_FAILED", "MRZ_NOT_FOUND"]
    engine: str
    lines_detected: int
    mrz: MrzFields | None = None
    checks: dict[str, bool] = {}
    corrected_fields: list[str] = []


def _fields(result: MrzResult) -> MrzFields:
    d = result.data
    return MrzFields(
        format=d.format,
        document_code=d.document_code,
        issuing_country=d.issuing_country,
        document_number=d.document_number,
        surname=d.surname,
        given_names=d.given_names,
        nationality=d.nationality,
        birth_date=d.birth_date,
        sex=d.sex,
        expiry_date=d.expiry_date,
        optional_data=d.optional_data,
    )


def _check_image(body: bytes) -> None:
    if not body:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Empty body")
    if len(body) > MAX_IMAGE_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Image too large")
    if not (body.startswith(_JPEG) or body.startswith(_PNG)):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only JPEG and PNG are accepted")


@router.post("/documents/extract", response_model=ExtractResponse)
async def extract(request: Request) -> ExtractResponse:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_IMAGE_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Image too large")
    body = await request.body()
    _check_image(body)

    engine = request.app.state.ocr_engine
    if engine is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "ocr_engine_unavailable")
    try:
        lines = await run_in_threadpool(engine.recognize, body)
    except OcrEngineUnavailable as exc:
        logger.error("OCR engine unavailable: %s", exc)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "ocr_engine_unavailable") from exc

    mrz_lines = find_mrz_lines([line.text for line in lines])
    if mrz_lines is None:
        return ExtractResponse(status="MRZ_NOT_FOUND", engine=engine.name, lines_detected=len(lines))
    try:
        result = parse_mrz(mrz_lines)
    except MrzError:
        return ExtractResponse(status="MRZ_NOT_FOUND", engine=engine.name, lines_detected=len(lines))
    return ExtractResponse(
        status="MRZ_VALID" if result.valid else "MRZ_CHECK_FAILED",
        engine=engine.name,
        lines_detected=len(lines),
        mrz=_fields(result),
        checks=result.checks,
        corrected_fields=list(result.corrected_fields),
    )
