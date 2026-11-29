"""Trusted domains and retention belong to a signed-in account. Nobody else can change what they do."""
import pytest

from db.connection import get_db
from workflow_c import finish_analysis
from test_login import client, sign_in, bearer  # noqa: F401  (the sign-in fixtures)

DOMAIN = "vendor.example"


def report_for(email_id, domains=(DOMAIN,)):
    get_db()["analyzed_emails"].insert_one({"_id": email_id})
    return {"email_id": email_id, "headers": {}, "iocs": {"domains": list(domains)}}


def test_anonymous_visitors_cannot_change_trusted_domains_or_retention(client):
    assert client.put("/baselines", json={"domains": [DOMAIN]}).status_code == 401
    assert client.put("/preferences", json={"retention_days": 1}).status_code == 401
    assert get_db()["preferences"].count_documents({}) == 0


def test_anonymous_visitors_see_the_defaults(client):
    body = client.get("/baselines").json()
    assert body["domains"] == [] and body["signed_in"] is False
    assert client.get("/preferences").json() == {"retention_days": 30}


def test_a_signed_in_user_keeps_their_own_settings(client):
    alice = bearer(sign_in(client, "alice@example.test")["token"])
    bob = bearer(sign_in(client, "bob@example.test")["token"])
    assert client.put("/baselines", json={"domains": [DOMAIN]}, headers=alice).json()["domains"] == [DOMAIN]
    assert client.put("/preferences", json={"retention_days": 7}, headers=alice).status_code == 200
    assert client.get("/baselines", headers=alice).json()["domains"] == [DOMAIN]
    assert client.get("/preferences", headers=alice).json()["retention_days"] == 7
    for other in (bob, {}):                                   # another user, and nobody
        assert client.get("/baselines", headers=other).json()["domains"] == []
        assert client.get("/preferences", headers=other).json()["retention_days"] == 30


def test_one_user_cannot_overwrite_another_users_list(client):
    alice = bearer(sign_in(client, "alice@example.test")["token"])
    mallory = bearer(sign_in(client, "mallory@example.test")["token"])
    client.put("/baselines", json={"domains": [DOMAIN]}, headers=alice)
    client.put("/baselines", json={"domains": ["evil.example"]}, headers=mallory)
    assert client.get("/baselines", headers=alice).json()["domains"] == [DOMAIN]


def test_the_list_only_affects_analyses_by_its_owner(client):
    alice = bearer(sign_in(client, "alice@example.test")["token"])
    client.put("/baselines", json={"domains": [DOMAIN]}, headers=alice)
    mine = finish_analysis(report_for("a1"), "alice@example.test")
    theirs = finish_analysis(report_for("a2"), "bob@example.test")
    anonymous = finish_analysis(report_for("a3"), None)
    assert mine["baseline_context"]["matched_domains"] == [DOMAIN]
    assert theirs["baseline_context"]["matched_domains"] == []
    assert anonymous["baseline_context"]["matched_domains"] == []


def test_retention_follows_the_owner(client):
    alice = bearer(sign_in(client, "alice@example.test")["token"])
    client.put("/preferences", json={"retention_days": 7}, headers=alice)
    assert finish_analysis(report_for("r1"), "alice@example.test")["retention"]["days"] == 7
    assert finish_analysis(report_for("r2"), "bob@example.test")["retention"]["days"] == 30
    assert finish_analysis(report_for("r3"), None)["retention"]["days"] == 30


def test_a_list_saved_before_this_change_is_not_applied_to_anyone(client):
    """The old shared list was writable by anyone, so it is not trusted."""
    get_db()["preferences"].insert_one({"kind": "baselines", "domains": ["attacker.example"]})
    get_db()["preferences"].insert_one({"kind": "settings", "retention_days": 1})
    assert client.get("/baselines").json()["domains"] == []
    assert finish_analysis(report_for("old1", ("attacker.example",)), None)["baseline_context"]["matched_domains"] == []
    assert finish_analysis(report_for("old2"), None)["retention"]["days"] == 30


def test_input_checks_still_apply(client):
    alice = bearer(sign_in(client, "alice@example.test")["token"])
    assert client.put("/baselines", json={"domains": ["not a domain"]}, headers=alice).status_code == 400
    assert client.put("/preferences", json={"retention_days": 0}, headers=alice).status_code == 422
