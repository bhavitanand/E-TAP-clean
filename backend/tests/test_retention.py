"""Reports past their retention are hidden at once and deleted by the sweeper, not left until the next analysis."""
import time
from datetime import datetime, timedelta, timezone

import pytest

import retention
from db import repository
from db.connection import get_db, set_db
from db.fake_mongo import FakeDatabase
from test_login import client  # noqa: F401  (fixture)

NOW = datetime.now(timezone.utc)


def add(email_id, expires=None, ips=("203.0.113.7",), minutes_ago=5):
    doc = {"_id": email_id, "subject": f"report {email_id}", "analyzed_at": NOW - timedelta(minutes=minutes_ago),
           "ioc_analysis": {"ips": list(ips), "domains": [], "urls": [], "hashes": []}}
    if expires is not None:
        doc["expires_at"] = expires
    get_db()["analyzed_emails"].insert_one(doc)
    return email_id


def ids():
    return {d["_id"] for d in get_db()["analyzed_emails"].find({})}


PAST, FUTURE = NOW - timedelta(hours=1), NOW + timedelta(days=5)


@pytest.fixture(autouse=True)
def clean_slate():
    """An empty database and no sweeper thread left over from a test that started the app."""
    retention.stop_sweeper()
    set_db(FakeDatabase())
    yield
    retention.stop_sweeper()


def test_is_expired_handles_missing_naive_and_aware_dates():
    assert not repository.is_expired({}) and not repository.is_expired({"expires_at": None}) and not repository.is_expired(None)
    assert repository.is_expired({"expires_at": PAST}) and not repository.is_expired({"expires_at": FUTURE})
    assert repository.is_expired({"expires_at": PAST.replace(tzinfo=None)})            # MongoDB returns naive UTC
    assert not repository.is_expired({"expires_at": FUTURE.replace(tzinfo=None)})


def test_an_expired_report_cannot_be_fetched_but_a_live_one_can(client):
    add("old", PAST); add("new", FUTURE); add("never")
    db = get_db()
    assert repository.get_analysis(db, "old") is None
    assert repository.get_analysis(db, "old", include_expired=True)["subject"] == "report old"
    assert repository.get_analysis(db, "new") and repository.get_analysis(db, "never")
    assert client.get("/investigations/old").status_code == 404
    assert client.get("/investigations/new").status_code == 200


def test_expired_reports_are_missing_from_lists_and_related_lookups(client):
    add("old", PAST, minutes_ago=1); add("new", FUTURE, minutes_ago=2)
    db = get_db()
    assert [d["_id"] for d in repository.list_recent(db)] == ["new"]
    assert [d["_id"] for d in repository.list_since(db, NOW - timedelta(days=1))] == ["new"]
    assert [d["_id"] for d in repository.find_by_ioc_exact(db, "ips", ["203.0.113.7"])] == ["new"]
    listed = client.get("/investigations").json()
    shown = {str(r.get("_id") or r.get("email_id") or r.get("id")) for r in (listed["items"] if isinstance(listed, dict) else listed)}
    assert shown == {"new"}


def test_the_sweeper_deletes_only_what_has_expired():
    add("old1", PAST); add("old2", PAST); add("new", FUTURE); add("never")
    assert retention.sweep_once() == 2
    assert ids() == {"new", "never"}
    assert retention.sweep_once() == 0


def test_a_sweep_removes_at_most_one_batch(monkeypatch):
    monkeypatch.setattr(retention, "BATCH", 2)
    for n in range(5):
        add(f"old{n}", PAST)
    assert retention.sweep_once() == 2 and len(ids()) == 3


def test_one_failing_delete_does_not_stop_the_sweep(monkeypatch):
    import workflow_c
    real = workflow_c.delete_record
    def flaky(db, doc):
        if doc["_id"] == "bad":
            raise RuntimeError("storage hiccup")
        return real(db, doc)
    monkeypatch.setattr(workflow_c, "delete_record", flaky)
    add("bad", PAST); add("good", PAST)
    assert retention.sweep_once() == 1 and ids() == {"bad"}


def test_the_background_sweeper_deletes_expired_reports_on_its_own():
    add("old", PAST); add("new", FUTURE)
    assert retention.start_sweeper(interval_seconds=0.05) is True
    try:
        assert retention.start_sweeper(interval_seconds=0.05) is False        # already running
        for _ in range(60):
            if ids() == {"new"}:
                break
            time.sleep(0.05)
        assert ids() == {"new"}
    finally:
        retention.stop_sweeper()


def test_the_sweeper_can_be_switched_off(monkeypatch):
    monkeypatch.setenv("RETENTION_SWEEP_MINUTES", "0")
    assert retention.start_sweeper() is False
    monkeypatch.setenv("RETENTION_SWEEP_MINUTES", "nonsense")
    assert retention._interval_seconds() == 3600.0
