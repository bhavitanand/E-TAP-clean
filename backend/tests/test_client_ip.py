"""The visitor's address behind proxies: never taken from the part of X-Forwarded-For a caller controls."""
import pytest
from starlette.requests import Request

from client_ip import client_ip, client_ip_key


def make_request(peer="10.0.0.5", forwarded=None):
    headers = [(b"x-forwarded-for", forwarded.encode())] if forwarded is not None else []
    return Request({"type": "http", "client": (peer, 40000) if peer else None, "headers": headers})


@pytest.fixture(autouse=True)
def no_hops(monkeypatch):
    monkeypatch.delenv("TRUSTED_PROXY_HOPS", raising=False)


def test_default_ignores_the_header_entirely():
    assert client_ip(make_request(forwarded="203.0.113.9")) == "10.0.0.5"


def test_one_proxy_of_ours_uses_the_last_entry(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    assert client_ip(make_request(forwarded="203.0.113.9")) == "203.0.113.9"


def test_two_proxies_use_the_second_from_the_right(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "2")  # visitor -> Cloudflare -> Render -> app
    assert client_ip(make_request(forwarded="203.0.113.9, 172.70.1.1")) == "203.0.113.9"


@pytest.mark.parametrize("hops,forwarded,expected", [
    ("1", "1.2.3.4, 203.0.113.9", "203.0.113.9"),                 # a made-up entry on the left is ignored
    ("2", "1.2.3.4, 5.6.7.8, 203.0.113.9, 172.70.1.1", "203.0.113.9"),
])
def test_entries_a_caller_adds_do_not_change_the_answer(monkeypatch, hops, forwarded, expected):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", hops)
    assert client_ip(make_request(forwarded=forwarded)) == expected


def test_a_chain_shorter_than_our_proxies_falls_back_to_the_connection(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "2")
    assert client_ip(make_request(forwarded="203.0.113.9")) == "10.0.0.5"
    assert client_ip(make_request()) == "10.0.0.5"


@pytest.mark.parametrize("junk", ["not-an-ip", "'; DROP TABLE x;--", "999.1.1.1", ""])
def test_a_value_that_is_not_an_address_is_not_used(monkeypatch, junk):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    assert client_ip(make_request(forwarded=junk)) == "10.0.0.5"


def test_ipv6_and_a_bad_setting(monkeypatch):
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
    assert client_ip(make_request(forwarded="2001:db8::1")) == "2001:db8::1"
    monkeypatch.setenv("TRUSTED_PROXY_HOPS", "many")
    assert client_ip(make_request(forwarded="203.0.113.9")) == "10.0.0.5"


def test_no_connection_at_all():
    assert client_ip(make_request(peer=None)) == "unknown"
    assert client_ip_key(make_request(peer=None)) == "unknown"


def test_debug_route_is_off_by_default():
    from fastapi.testclient import TestClient
    from app import app
    with TestClient(app) as c:
        assert c.get("/debug/client-ip").status_code == 404
