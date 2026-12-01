"""Spécimens publics ICAO 9303 (personne fictive « ANNA MARIA ERIKSSON », pays fictif UTO)."""

from datetime import date

import pytest

from senkyc_ai.mrz import MrzError, check_digit, find_mrz_lines, parse_mrz

TODAY = date(2026, 12, 2)
TD3 = [
    "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<",
    "L898902C36UTO7408122F1204159ZE184226B<<<<<10",
]
TD1 = [
    "I<UTOD231458907<<<<<<<<<<<<<<<",
    "7408122F1204159UTO<<<<<<<<<<<6",
    "ERIKSSON<<ANNA<MARIA<<<<<<<<<<",
]


def test_check_digit_specimen() -> None:
    assert check_digit("L898902C3") == 6
    assert check_digit("740812") == 2
    assert check_digit("120415") == 9


def test_td3_specimen_is_valid() -> None:
    result = parse_mrz(TD3, today=TODAY)

    assert result.valid
    assert result.data.format == "TD3"
    assert result.data.document_number == "L898902C3"
    assert result.data.surname == "ERIKSSON"
    assert result.data.given_names == "ANNA MARIA"
    assert result.data.birth_date == date(1974, 8, 12)
    assert result.data.expiry_date == date(2012, 4, 15)
    assert result.data.sex == "F"


def test_td1_specimen_is_valid() -> None:
    result = parse_mrz(TD1, today=TODAY)

    assert result.valid
    assert result.data.format == "TD1"
    assert result.data.document_number == "D23145890"
    assert result.data.birth_date == date(1974, 8, 12)


def test_tampered_birth_date_fails_checks() -> None:
    lines = [TD3[0], TD3[1].replace("7408122", "7408132")]

    result = parse_mrz(lines, today=TODAY)

    assert not result.valid
    assert result.checks["birth_date"] is False
    assert result.checks["composite"] is False


def test_ocr_letter_in_numeric_field_is_corrected_and_reported() -> None:
    lines = [TD3[0], TD3[1].replace("7408122", "74O8122")]

    result = parse_mrz(lines, today=TODAY)

    assert result.valid
    assert "birth_date" in result.corrected_fields


def test_wrong_shape_is_rejected() -> None:
    with pytest.raises(MrzError):
        parse_mrz(["ABC", "DEF"], today=TODAY)
    with pytest.raises(MrzError):
        parse_mrz([TD3[0]], today=TODAY)


def test_find_mrz_lines_among_noise() -> None:
    texts = ["REPUBLIQUE", "Nom : ERIKSSON", TD3[0].lower().replace("<", " < "), TD3[1], "fin"]

    assert find_mrz_lines(texts) == TD3


def test_find_mrz_lines_none_when_absent() -> None:
    assert find_mrz_lines(["bonjour", "le monde"]) is None
