"""Deleting reports once their retention period has passed.

A report's retention is chosen when it is analysed (30 days unless the signed-in owner chose
otherwise). Reads already hide an expired report (db.repository.live). This sweeper removes
it for good, with everything stored for it (images, campaign links, search vectors), within
RETENTION_SWEEP_MINUTES (default 60; 0 turns the sweeper off) of its expiry, instead of only
when some later analysis happens to finish.
"""
import logging
import os
import threading

logger = logging.getLogger("E-TAP.retention")
BATCH = 200          # reports removed per pass, so one sweep never holds the database for long
_thread: threading.Thread | None = None
_stop = threading.Event()


def sweep_once(db=None) -> int:
    """Delete the reports that have expired, up to BATCH of them. Returns how many were removed."""
    from db.connection import get_db
    from workflow_c import delete_record, now
    db = db if db is not None else get_db()
    expired = list(db["analyzed_emails"].find({"expires_at": {"$lte": now()}}).limit(BATCH))
    removed = 0
    for doc in expired:
        try:
            delete_record(db, doc)
            removed += 1
        except Exception as exc:                       # one bad record must not stop the sweep
            logger.warning("Could not delete an expired report (%s)", type(exc).__name__)
    if removed:
        logger.info("Retention sweep removed %d expired report(s)", removed)
    return removed


def _interval_seconds() -> float:
    try:
        return max(0.0, float(os.getenv("RETENTION_SWEEP_MINUTES", "60"))) * 60
    except ValueError:
        return 3600.0


def start_sweeper(interval_seconds: float | None = None) -> bool:
    """Start the background sweeper once. Returns False if it is off or already running."""
    global _thread
    interval = _interval_seconds() if interval_seconds is None else interval_seconds
    if interval <= 0 or (_thread is not None and _thread.is_alive()):
        return False
    _stop.clear()

    def loop():
        while not _stop.is_set():
            try:
                while sweep_once() >= BATCH and not _stop.is_set():   # a backlog is cleared in consecutive batches
                    pass
            except Exception as exc:
                logger.warning("Retention sweep failed (%s)", type(exc).__name__)
            _stop.wait(interval)

    _thread = threading.Thread(target=loop, name="retention-sweeper", daemon=True)
    _thread.start()
    return True


def stop_sweeper() -> None:
    _stop.set()
    if _thread is not None:
        _thread.join(timeout=5)
