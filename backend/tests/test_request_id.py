"""Every request gets an id that appears in the response and in the log lines written while it is handled."""
import io
import logging
import re

import pytest
from fastapi.testclient import TestClient

from app import app, logger
from request_context import (_MARK, _RequestIdFilter, configure_logging, new_request_id, reset_request_id,
                             set_request_id)


@pytest.fixture(scope="module")
def client():
    async def boom():
        logger.info("about to fail")
        raise RuntimeError("secret detail that must not reach the caller")

    async def quiet():
        logger.info("a normal request")
        return {"ok": True}

    app.add_api_route("/__test/boom", boom, include_in_schema=False)
    app.add_api_route("/__test/quiet", quiet, include_in_schema=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def log_output():
    """Our log handler's output, captured in memory for the duration of a test."""
    handler = next(h for h in logging.getLogger().handlers if getattr(h, _MARK, False))
    stream = io.StringIO()
    previous = handler.setStream(stream)
    yield stream
    handler.setStream(previous)


def test_every_response_carries_an_id(client):
    first = client.get("/health").headers["x-request-id"]
    second = client.get("/health").headers["x-request-id"]
    assert re.fullmatch(r"[0-9a-f]{16}", first) and first != second


def test_a_plain_id_from_the_caller_is_kept(client):
    assert client.get("/health", headers={"X-Request-ID": "trace-abc_123.xyz"}).headers["x-request-id"] == "trace-abc_123.xyz"


@pytest.mark.parametrize("hostile", ["short", "x" * 65, "has spaces in it", "<script>alert(1)</script>", "a;b=c,d/e", "line\tbreak-1"])
def test_an_odd_id_from_the_caller_is_replaced(client, hostile):
    got = client.get("/health", headers={"X-Request-ID": hostile}).headers["x-request-id"]
    assert got != hostile and re.fullmatch(r"[0-9a-f]{16}", got)


def test_the_id_is_exposed_to_browsers(client):
    reply = client.options("/health", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert "http://localhost:5173" == reply.headers.get("access-control-allow-origin")
    plain = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert "X-Request-ID" in plain.headers.get("access-control-expose-headers", "")


def test_log_lines_written_during_a_request_carry_its_id(client, log_output):
    sent = client.get("/__test/quiet", headers={"X-Request-ID": "trace-for-the-log"})
    assert sent.json() == {"ok": True}
    line = next(l for l in log_output.getvalue().splitlines() if "a normal request" in l)
    assert "[trace-for-the-log]" in line and "INFO" in line and "E-TAP.api" in line


def test_an_unexpected_error_returns_a_clean_500_with_the_same_id(client, log_output):
    reply = client.get("/__test/boom", headers={"X-Request-ID": "trace-for-the-error"})
    assert reply.status_code == 500
    assert reply.headers["x-request-id"] == "trace-for-the-error"
    assert reply.json() == {"detail": "Internal server error", "request_id": "trace-for-the-error"}
    assert "secret detail" not in reply.text                       # the cause stays in the log
    logged = log_output.getvalue()
    assert "Unhandled error on GET /__test/boom" in logged and "RuntimeError" in logged and "[trace-for-the-error]" in logged


def test_the_id_does_not_leak_into_the_next_request(client, log_output):
    client.get("/__test/quiet", headers={"X-Request-ID": "first-request-id"})
    logging.getLogger("E-TAP.api").info("written outside any request")
    assert "[-]" in next(l for l in log_output.getvalue().splitlines() if "outside any request" in l)


def test_the_filter_stamps_records():
    token = set_request_id("abcdefgh1234")
    try:
        record = logging.LogRecord("t", logging.INFO, "f", 1, "m", None, None)
        assert _RequestIdFilter().filter(record) and record.request_id == "abcdefgh1234"
    finally:
        reset_request_id(token)


def test_configuring_twice_adds_one_handler_and_respects_the_level(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "debug")
    configure_logging(); configure_logging()
    root = logging.getLogger()
    assert sum(1 for h in root.handlers if getattr(h, _MARK, False)) == 1 and root.level == logging.DEBUG
    monkeypatch.setenv("LOG_LEVEL", "loud")
    configure_logging()
    assert root.level == logging.INFO
    assert new_request_id(None) != new_request_id(None)
