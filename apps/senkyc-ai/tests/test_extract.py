import pytest
from fastapi.testclient import TestClient

from senkyc_ai.config import Settings
from senkyc_ai.main import create_app
from senkyc_ai.ocr import OcrEngineUnavailable, OcrLine

TOKEN = "test-token-0123456789"
AUTH = {"Authorization": f"Bearer {TOKEN}"}
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
TD3 = [
    "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<",
    "L898902C36UTO7408122F1204159ZE184226B<<<<<10",
]


class FakeEngine:
    name = "fake"

    def __init__(self, texts: list[str] | Exception) -> None:
        self.texts = texts

    def recognize(self, image: bytes) -> list[OcrLine]:
        if isinstance(self.texts, Exception):
            raise self.texts
        return [OcrLine(t, 0.99) for t in self.texts]


def client_with(engine: FakeEngine | None) -> TestClient:
    return TestClient(create_app(Settings(internal_token=TOKEN), ocr_engine=engine))


def post(client: TestClient, body: bytes = PNG, headers: dict | None = None):
    return client.post("/v1/documents/extract", content=body, headers=headers or AUTH)


def test_requires_a_token() -> None:
    assert post(client_with(FakeEngine(TD3)), headers={}).status_code == 401


def test_no_engine_configured_is_503() -> None:
    response = post(client_with(None))

    assert response.status_code == 503
    assert response.json()["detail"] == "ocr_engine_unavailable"


def test_engine_failure_is_503_not_a_result() -> None:
    response = post(client_with(FakeEngine(OcrEngineUnavailable("x"))))

    assert response.status_code == 503


def test_valid_mrz() -> None:
    response = post(client_with(FakeEngine(["noise", *TD3])))

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "MRZ_VALID"
    assert body["mrz"]["document_number"] == "L898902C3"
    assert "raw" not in body and "text" not in body


def test_check_failure_is_reported_not_approved() -> None:
    bad = [TD3[0], TD3[1].replace("7408122", "7408132")]

    body = post(client_with(FakeEngine(bad))).json()

    assert body["status"] == "MRZ_CHECK_FAILED"
    assert body["checks"]["birth_date"] is False


def test_mrz_not_found() -> None:
    body = post(client_with(FakeEngine(["rien"]))).json()

    assert body["status"] == "MRZ_NOT_FOUND"
    assert body["mrz"] is None


@pytest.mark.parametrize(
    ("body", "code"),
    [(b"", 422), (b"GIF89a....", 415), (PNG + b"\x00" * (8 * 1024 * 1024), 413)],
)
def test_bad_input(body: bytes, code: int) -> None:
    assert post(client_with(FakeEngine(TD3)), body).status_code == code
