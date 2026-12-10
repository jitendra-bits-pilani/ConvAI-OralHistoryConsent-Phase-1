"""API level tests with FastAPI's TestClient (Jitendra Rajput)."""
import pytest
from fastapi.testclient import TestClient

from oralbot.main import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=str(tmp_path / "api_test.db"))
    return TestClient(app)


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_chat_creates_session_and_keeps_context(client):
    r1 = client.post("/chat", json={"message": "show consent for OH-2019-003"}).json()
    sid = r1["session_id"]
    assert "Current consent" in r1["reply"]
    r2 = client.post("/chat", json={"message": "can I quote 30 words from it for a lecture?",
                                    "session_id": sid}).json()
    assert "APPROVED" in r2["reply"]
    hist = client.get(f"/sessions/{sid}").json()
    assert len(hist["turns"]) == 4


def test_bad_role_rejected(client):
    r = client.post("/chat", json={"message": "hi", "role": "superuser"})
    assert r.status_code == 422


def test_missing_message_field_is_422(client):
    assert client.post("/chat", json={}).status_code == 422


def test_lookup_endpoints(client):
    assert len(client.get("/interviews").json()) == 7
    c = client.get("/interviews/OH-2018-002/consent").json()
    assert c["current"]["status"] == "withdrawn"
    assert client.get("/interviews/OH-0000-000/consent").status_code == 404
    assert any(r["request_id"] == "REQ-0001" for r in client.get("/requests").json())
    assert client.get("/audit").status_code == 200
