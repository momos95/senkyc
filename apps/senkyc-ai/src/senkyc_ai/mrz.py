"""Analyse de la zone lisible par machine (MRZ) selon l'ICAO 9303 : formats TD1 (3 x 30) et TD3 (2 x 44).

Principes :
- chaque champ protégé est contrôlé par sa clé de contrôle (poids 7-3-1) ; un contrôle qui échoue n'est
  JAMAIS masqué : il est rapporté dans ``checks`` et rend le résultat invalide ;
- les confusions courantes de l'OCR (O/0, I/1, B/8, S/5, Z/2) ne sont corrigées que dans les positions
  numériques, et la correction est signalée dans ``corrected_fields`` ;
- aucune donnée n'est inventée : un champ illisible reste vide ou ``None``.

Limites connues : les numéros de document de plus de 9 caractères (débordement dans les données optionnelles)
ne sont pas reconstitués ; TD2 (cartes 2 x 36) n'est pas géré.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

_WEIGHTS = (7, 3, 1)
_MRZ_CHARS = re.compile(r"^[A-Z0-9<]+$")
_TO_DIGIT = str.maketrans({"O": "0", "Q": "0", "D": "0", "I": "1", "Z": "2", "S": "5", "B": "8"})
_TO_LETTER = str.maketrans({"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B"})
_TD1_LINE, _TD3_LINE = 30, 44


class MrzError(ValueError):
    """Les lignes ne forment pas une MRZ TD1 ou TD3 exploitable."""


def _char_value(char: str) -> int:
    if char == "<":
        return 0
    if char.isdigit():
        return int(char)
    if "A" <= char <= "Z":
        return ord(char) - 55
    raise MrzError("Caractère hors du jeu MRZ")


def check_digit(data: str) -> int:
    """Clé de contrôle ICAO 9303 : somme pondérée (7, 3, 1) modulo 10."""
    return sum(_char_value(c) * _WEIGHTS[i % 3] for i, c in enumerate(data)) % 10


@dataclass(frozen=True)
class MrzData:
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


@dataclass(frozen=True)
class MrzResult:
    data: MrzData
    # Nom du champ contrôlé -> la clé de contrôle correspond-elle ?
    checks: dict[str, bool]
    corrected_fields: tuple[str, ...]

    @property
    def valid(self) -> bool:
        """Toutes les clés de contrôle sont bonnes ET les dates existent au calendrier."""
        return (
            all(self.checks.values())
            and self.data.birth_date is not None
            and self.data.expiry_date is not None
        )


def _name_parts(field: str) -> tuple[str, str]:
    surname, _, given = field.partition("<<")
    return surname.replace("<", " ").strip(), given.replace("<", " ").strip()


def _parse_date(yymmdd: str, *, is_birth: bool, today: date) -> date | None:
    if len(yymmdd) != 6 or not yymmdd.isdigit():
        return None
    yy, month, day = int(yymmdd[:2]), int(yymmdd[2:4]), int(yymmdd[4:])
    # Naissance : le siècle est choisi pour que la date ne soit pas dans le futur. Expiration : 20yy.
    year = (1900 + yy if 2000 + yy > today.year else 2000 + yy) if is_birth else 2000 + yy
    try:
        return date(year, month, day)
    except ValueError:
        return None


class _Reader:
    """Applique les corrections OCR par type de champ et garde la trace des champs corrigés."""

    def __init__(self) -> None:
        self.corrected: list[str] = []

    def digits(self, name: str, raw: str) -> str:
        fixed = raw.translate(_TO_DIGIT)
        if fixed != raw:
            self.corrected.append(name)
        return fixed

    def letters(self, name: str, raw: str) -> str:
        fixed = raw.translate(_TO_LETTER)
        if fixed != raw:
            self.corrected.append(name)
        return fixed


def _validate_shape(lines: Sequence[str], count: int, width: int) -> list[str]:
    if len(lines) != count:
        raise MrzError("Nombre de lignes inattendu")
    cleaned = [line.strip().upper().replace(" ", "") for line in lines]
    for line in cleaned:
        if len(line) != width or not _MRZ_CHARS.match(line):
            raise MrzError("Longueur ou caractères invalides")
    return cleaned


def _check(value: str, digit_char: str) -> bool:
    return digit_char.isdigit() and check_digit(value) == int(digit_char)


def _check_optional(value: str, digit_char: str) -> bool:
    """Champ facultatif : vide, sa clé peut être « < » ou « 0 » ; sinon la clé doit correspondre."""
    if not value.strip("<"):
        return digit_char in ("<", "0")
    return _check(value, digit_char)


def _fix_line(reader: _Reader, line: str, numeric: dict[str, tuple[int, int]]) -> str:
    """Corrige, dans une ligne, les plages numériques (nom -> [début, fin[) ; le reste est inchangé."""
    chars = list(line)
    for name, (start, end) in numeric.items():
        fixed = reader.digits(name, "".join(chars[start:end]))
        chars[start:end] = list(fixed)
    return "".join(chars)


def parse_td3(lines: Sequence[str], today: date | None = None) -> MrzResult:
    """Passeport (2 lignes de 44 caractères)."""
    today = today or date.today()
    l1, l2 = _validate_shape(lines, 2, _TD3_LINE)
    reader = _Reader()
    # Plages numériques de la ligne 2 : clé du numéro, naissance + clé, expiration + clé, clé composite.
    l2 = _fix_line(
        reader,
        l2,
        {
            "document_number_check": (9, 10),
            "birth_date": (13, 20),
            "expiry_date": (21, 28),
            "composite_check": (43, 44),
        },
    )
    if l2[42] != "<":
        l2 = _fix_line(reader, l2, {"optional_data_check": (42, 43)})

    checks = {
        "document_number": _check(l2[0:9], l2[9]),
        "birth_date": _check(l2[13:19], l2[19]),
        "expiry_date": _check(l2[21:27], l2[27]),
        "optional_data": _check_optional(l2[28:42], l2[42]),
        # ICAO 9303 : numéro + clé, naissance + clé, expiration + clé, données facultatives + clé.
        "composite": _check(l2[0:10] + l2[13:20] + l2[21:43], l2[43]),
    }
    surname, given = _name_parts(l1[5:44])
    data = MrzData(
        format="TD3",
        document_code=l1[0:2].replace("<", ""),
        issuing_country=reader.letters("issuing_country", l1[2:5]),
        document_number=l2[0:9].replace("<", ""),
        surname=surname,
        given_names=given,
        nationality=reader.letters("nationality", l2[10:13]),
        birth_date=_parse_date(l2[13:19], is_birth=True, today=today),
        sex=l2[20] if l2[20] in ("M", "F") else "X",
        expiry_date=_parse_date(l2[21:27], is_birth=False, today=today),
        optional_data=l2[28:42].replace("<", " ").strip(),
    )
    return MrzResult(data, checks, tuple(reader.corrected))


def parse_td1(lines: Sequence[str], today: date | None = None) -> MrzResult:
    """Carte d'identité (3 lignes de 30 caractères)."""
    today = today or date.today()
    l1, l2, l3 = _validate_shape(lines, 3, _TD1_LINE)
    reader = _Reader()
    l1 = _fix_line(reader, l1, {"document_number_check": (14, 15)})
    l2 = _fix_line(
        reader,
        l2,
        {"birth_date": (0, 7), "expiry_date": (8, 15), "composite_check": (29, 30)},
    )

    checks = {
        "document_number": _check(l1[5:14], l1[14]),
        "birth_date": _check(l2[0:6], l2[6]),
        "expiry_date": _check(l2[8:14], l2[14]),
        # ICAO 9303 : ligne 1 [5:30] + ligne 2 [0:7] + [8:15] + [18:29] (le sexe, position 7, est exclu).
        "composite": _check(l1[5:30] + l2[0:7] + l2[8:15] + l2[18:29], l2[29]),
    }
    surname, given = _name_parts(l3)
    data = MrzData(
        format="TD1",
        document_code=l1[0:2].replace("<", ""),
        issuing_country=reader.letters("issuing_country", l1[2:5]),
        document_number=l1[5:14].replace("<", ""),
        surname=surname,
        given_names=given,
        nationality=reader.letters("nationality", l2[15:18]),
        birth_date=_parse_date(l2[0:6], is_birth=True, today=today),
        sex=l2[7] if l2[7] in ("M", "F") else "X",
        expiry_date=_parse_date(l2[8:14], is_birth=False, today=today),
        optional_data=(l1[15:30] + l2[18:29]).replace("<", " ").strip(),
    )
    return MrzResult(data, checks, tuple(reader.corrected))


def parse_mrz(lines: Sequence[str], today: date | None = None) -> MrzResult:
    """Choisit TD1 ou TD3 d'après le nombre de lignes."""
    if len(lines) == 2:
        return parse_td3(lines, today)
    if len(lines) == 3:
        return parse_td1(lines, today)
    raise MrzError("Une MRZ compte 2 (passeport) ou 3 (carte) lignes")


def find_mrz_lines(texts: Sequence[str]) -> list[str] | None:
    """Repère dans le texte reconnu par l'OCR une suite de lignes qui a la forme d'une MRZ.

    Les lignes sont normalisées (majuscules, sans espaces, « « » lu pour « < »). Une MRZ est une suite
    consécutive de 2 lignes de 44 ou de 3 lignes de 30 caractères du jeu MRZ ; sinon on renvoie ``None``
    (aucune MRZ n'est reconstituée au hasard).
    """
    normalized = [t.strip().upper().replace(" ", "").replace("«", "<") for t in texts]

    def is_line(text: str, width: int) -> bool:
        return len(text) == width and _MRZ_CHARS.match(text) is not None

    for i in range(len(normalized)):
        if i + 1 < len(normalized) and all(is_line(normalized[j], _TD3_LINE) for j in (i, i + 1)):
            return normalized[i : i + 2]
        if i + 2 < len(normalized) and all(is_line(normalized[j], _TD1_LINE) for j in (i, i + 1, i + 2)):
            return normalized[i : i + 3]
    return None
