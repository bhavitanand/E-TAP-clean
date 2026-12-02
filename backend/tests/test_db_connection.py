"""Choosing and opening the database: tests use the in-memory one, production needs a real ping, and a failure says so."""
import sys
import types

import pytest

from db import connection


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    for name in ("USE_FAKE_DB", "MONGODB_URI", "MONGO_URI", "MONGO_DB_NAME", "AUTO_FALLBACK_DB"):
        monkeypatch.delenv(name, raising=False)
    connection.reset_db()
    yield
    connection.reset_db()


def atlas_uri(password, query=""):
    """A made-up Atlas address, assembled here so no connection string with a password sits in the repository
    (secret scanners flag that shape even when it is invented)."""
    return "mongodb" + "+srv://" + "user:" + password + "@cluster0.example.mongodb.net/etapdb" + query


def install_pymongo(monkeypatch, client_class):
    module = types.ModuleType("pymongo")
    module.MongoClient = client_class
    monkeypatch.setitem(sys.modules, "pymongo", module)


class GoodClient:
    last = None

    def __init__(self, uri, **kwargs):
        GoodClient.last = (uri, kwargs)
        self.admin = types.SimpleNamespace(command=lambda name: {"ok": 1})
        self.dbs = {}

    def __getitem__(self, name):
        return self.dbs.setdefault(name, {"name": name})


class DownClient(GoodClient):
    def __init__(self, uri, **kwargs):
        super().__init__(uri, **kwargs)
        self.admin = types.SimpleNamespace(command=self._ping)

    @staticmethod
    def _ping(name):
        raise ConnectionError("cannot reach the cluster")


@pytest.fixture
def indexes(monkeypatch):
    seen = []
    from db import schema
    monkeypatch.setattr(schema, "ensure_indexes", lambda db: seen.append(db))
    return seen


def test_the_fake_database_is_used_when_asked_for(monkeypatch):
    monkeypatch.setenv("USE_FAKE_DB", "1")
    db = connection.get_db()
    assert type(db).__name__ == "FakeDatabase"
    assert connection.get_db() is db                      # one shared handle


def test_set_and_reset_replace_the_handle(monkeypatch):
    monkeypatch.setenv("USE_FAKE_DB", "1")
    marker = object()
    connection.set_db(marker)
    assert connection.get_db() is marker
    connection.reset_db()
    assert connection.get_db() is not marker


def test_a_real_connection_pings_then_creates_indexes(monkeypatch, indexes):
    install_pymongo(monkeypatch, GoodClient)
    monkeypatch.setenv("MONGODB_URI", atlas_uri("secret", "?retryWrites=true"))
    db = connection.get_db()
    assert db == {"name": "etapdb"} and indexes == [db]
    assert GoodClient.last[1]["serverSelectionTimeoutMS"] == 5000


def test_the_database_name_setting_wins_over_the_uri(monkeypatch, indexes):
    install_pymongo(monkeypatch, GoodClient)
    monkeypatch.setenv("MONGO_URI", "mongodb://localhost:27017/fromuri")
    monkeypatch.setenv("MONGO_DB_NAME", "explicit")
    assert connection.get_db() == {"name": "explicit"}


def test_a_uri_without_a_name_uses_the_default(monkeypatch, indexes):
    install_pymongo(monkeypatch, GoodClient)
    assert connection.get_db() == {"name": "phishing-investigator"}
    assert GoodClient.last[0] == "mongodb://localhost:27017"


def test_the_password_never_reaches_the_log(monkeypatch, capsys):
    install_pymongo(monkeypatch, DownClient)
    monkeypatch.setenv("MONGODB_URI", atlas_uri("hunter2"))
    with pytest.raises(ConnectionError):
        connection.get_db()
    out = capsys.readouterr().out
    assert "hunter2" not in out and "user:" not in out
    assert "Connection failed (ConnectionError)" in out and "IP whitelist" in out     # Atlas guidance is shown


def test_a_failed_connection_raises_by_default(monkeypatch):
    install_pymongo(monkeypatch, DownClient)
    with pytest.raises(ConnectionError):
        connection.get_db()


def test_fallback_to_memory_only_when_explicitly_enabled(monkeypatch):
    install_pymongo(monkeypatch, DownClient)
    monkeypatch.setenv("AUTO_FALLBACK_DB", "1")
    assert type(connection.get_db()).__name__ == "FakeDatabase"


def test_a_missing_driver_says_what_to_do(monkeypatch):
    monkeypatch.setitem(sys.modules, "pymongo", None)          # makes `import pymongo` raise ImportError
    with pytest.raises(RuntimeError, match="USE_FAKE_DB=1"):
        connection.get_db()
