"""A Message-ID is chosen by the email's sender, so it must not let one email replace another's report."""
import pytest

from db.connection import get_db, set_db
from db.fake_mongo import FakeDatabase
from pipeline import analyze_email_upload


def eml(subject, body, message_id="<shared-id@attacker.example>"):
    return (f"From: sender@example.test\r\nTo: victim@example.test\r\nSubject: {subject}\r\n"
            f"Message-ID: {message_id}\r\nContent-Type: text/plain\r\n\r\n{body}").encode()


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("THREAT_INTEL_LIVE", "0")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("USE_FAKE_DB", "1")
    set_db(FakeDatabase())


def run(raw):
    return analyze_email_upload("mail.eml", raw, None, None, {"requested": False, "token": None})


def test_the_same_email_analysed_again_updates_its_own_report():
    first = run(eml("Invoice", "Please pay today."))
    second = run(eml("Invoice", "Please pay today."))
    assert first["email_id"] == second["email_id"]
    assert get_db()["analyzed_emails"].count_documents({}) == 1


def test_a_different_email_with_the_same_message_id_does_not_replace_it():
    victim = run(eml("Urgent: verify your account", "Click the link to keep your account."))
    attacker = run(eml("Lunch on Friday?", "Are you free at noon?"))
    assert attacker["email_id"] != victim["email_id"]
    stored = get_db()["analyzed_emails"]
    assert stored.count_documents({}) == 2
    assert stored.find_one({"_id": _id(victim["email_id"])})["subject"] == "Urgent: verify your account"


def test_a_different_body_with_the_same_subject_and_message_id_is_also_kept_apart():
    first = run(eml("Notice", "Body one"))
    second = run(eml("Notice", "Body two"))
    assert first["email_id"] != second["email_id"]


def test_emails_without_a_message_id_are_unaffected():
    raw = b"From: a@example.test\r\nSubject: No id\r\nContent-Type: text/plain\r\n\r\nHello"
    first, second = run(raw), run(raw)          # nothing to match on: separate records, as before
    assert first["email_id"] != second["email_id"]
    assert get_db()["analyzed_emails"].count_documents({}) == 2


def _id(email_id):
    from db.repository import get_analysis
    return get_analysis(get_db(), email_id)["_id"]
