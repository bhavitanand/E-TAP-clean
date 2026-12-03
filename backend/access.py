"""Who may see or change a report.

A report is open to the signed-in account that owns it, or to a caller holding one of its
secret keys (sent in the X-ETAP-Report-Key header, several separated by commas). Only the
SHA-256 of a key is stored. Everyone else gets the same 404 as for a missing report.
"""
from __future__ import annotations

import hashlib
import secrets
from typing import Optional

from fastapi import HTTPException, Request

from db.connection import get_db
from db.repository import get_analysis, update_analysis_fields

HEADER = "x-etap-report-key"
MAX_KEYS = 200


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def issue_key(email_id: Optional[str]) -> Optional[str]:
    """A new key for this report. Earlier keys keep working."""
    db = get_db()
    doc = get_analysis(db, str(email_id)) if email_id else None
    if doc is None:
        return None
    key = secrets.token_urlsafe(32)
    update_analysis_fields(db, str(email_id), {"key_hashes": [*(doc.get("key_hashes") or []), _hash(key)][-20:]})
    return key


def checker(request: Request):
    """A function telling whether this caller may use a given stored report."""
    from login import current_user
    owner = current_user(request)
    keys = [k.strip() for k in request.headers.get(HEADER, "").split(",") if k.strip()]
    held = {_hash(k) for k in keys[:MAX_KEYS]}

    def allowed(doc: dict) -> bool:
        return bool((owner and doc.get("owner_email") == owner) or held.intersection(doc.get("key_hashes") or []))

    return allowed


def require(email_id: str, request: Request) -> dict:
    doc = get_analysis(get_db(), email_id)
    if doc is None or not checker(request)(doc):
        raise HTTPException(404, "Investigation not found")
    return doc
