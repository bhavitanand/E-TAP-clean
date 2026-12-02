"""Logging setup and request IDs.

Every request gets a short id. It is added to each log line written while the request is
handled and returned in the X-Request-ID response header, so a user's "it failed" can be
matched to the server log. A caller may send its own X-Request-ID; it is only accepted when
it is short and plain, so it cannot inject anything into the log.

LOG_LEVEL (default INFO). DEBUG also logs attachment file names; do not leave it on.
"""
import contextvars
import logging
import os
import re
import uuid

_request_id: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
_ACCEPTED = re.compile(r"[A-Za-z0-9._-]{8,64}")
_NOISY = ("pymongo", "httpx", "httpcore", "urllib3", "google_genai", "PIL", "asyncio")
_MARK = "_etap_handler"


def new_request_id(incoming: str | None = None) -> str:
    """The caller's id if it is short and plain, otherwise a fresh one."""
    if incoming and _ACCEPTED.fullmatch(incoming):
        return incoming
    return uuid.uuid4().hex[:16]


def set_request_id(value: str) -> contextvars.Token:
    return _request_id.set(value)


def reset_request_id(token: contextvars.Token) -> None:
    _request_id.reset(token)


def current_request_id() -> str:
    return _request_id.get()


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id.get()
        return True


def configure_logging() -> None:
    """Send application logs to stderr with a timestamp, level, logger name and request id."""
    level = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        level = "INFO"
    root = logging.getLogger()
    root.setLevel(level)
    if not any(getattr(h, _MARK, False) for h in root.handlers):   # once, however often this is called
        handler = logging.StreamHandler()
        handler.addFilter(_RequestIdFilter())
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s"))
        setattr(handler, _MARK, True)
        root.addHandler(handler)
    for name in _NOISY:
        logging.getLogger(name).setLevel(logging.WARNING)
