"""A report is open only to its owner or to someone holding one of its keys."""
import pytest
from fastapi.testclient import TestClient

from app import app, limiter
from db import connection
from db.fake_mongo import FakeDatabase


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("THREAT_INTEL_LIVE", "0")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("SANDBOX_BACKEND", raising=False)
    monkeypatch.setattr(limiter, "enabled", False)
    connection.set_db(FakeDatabase())
    yield TestClient(app)
    connection.reset_db()


def analyze(client, headers=None):
    raw = b"From: a@sender.example\nSubject: Secret plan\nMessage-ID: <m@x>\nContent-Type: text/plain\n\nHello"
    response = client.post("/analyze", files={"file": ("m.eml", raw)}, headers=headers or {})
    assert response.status_code == 200, response.text
    return response.json()


def key(report):
    return {"X-ETAP-Report-Key": report["access_key"]}


CALLS = [("get", "", None), ("get", "/share", None), ("get", "/workflow", None), ("get", "/related", None),
         ("patch", "/workflow", {"state": "unresolved", "expected_state": "analyzed"}),
         ("put", "/case", {"label": "a", "assignee": "b"}), ("put", "/feedback", {"value": "helpful"}),
         ("delete", "", None)]


@pytest.mark.parametrize("headers", [{}, {"X-ETAP-Report-Key": "wrong-key"}])
def test_a_stranger_can_do_nothing_with_a_report(client, headers):
    report = analyze(client)
    eid = report["email_id"]
    for method, suffix, body in CALLS:
        response = client.request(method.upper(), f"/investigations/{eid}{suffix}", json=body, headers=headers)
        assert response.status_code == 404, (method, suffix)
    assert client.get(f"/sandbox/{eid}", headers=headers).status_code == 404
    assert client.post("/chat", json={"question": "what?", "email_id": eid}, headers=headers).status_code == 404
    assert client.get("/investigations", headers=headers).json() == []
    assert client.get("/campaigns", headers=headers).json() == []
    assert client.get("/analytics", headers=headers).json()["investigations"] == 0
    assert client.post("/chat", json={"question": "secret plan"}, headers=headers).json()["sources"] == []
    assert client.get(f"/investigations/{eid}", headers=key(report)).status_code == 200


def test_the_key_holder_can_list_and_delete(client):
    report = analyze(client)
    assert [r["email_id"] for r in client.get("/investigations", headers=key(report)).json()] == [report["email_id"]]
    assert client.delete(f"/investigations/{report['email_id']}", headers=key(report)).status_code == 200


def test_uploading_the_same_email_does_not_hand_over_the_report(client):
    first = analyze(client)
    stranger = analyze(client)
    assert stranger["email_id"] != first["email_id"]
    again = analyze(client, headers=key(first))
    assert again["email_id"] == first["email_id"]
