from types import SimpleNamespace

import pytest

import app.deploy as deploy


def test_initialize_database_refuses_sqlite_before_migrating_or_seeding(monkeypatch):
    calls = []
    monkeypatch.setattr(
        deploy,
        "engine",
        SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
    )
    monkeypatch.setattr(deploy.command, "upgrade", lambda *args: calls.append("upgrade"))
    monkeypatch.setattr(deploy, "seed", lambda: calls.append("seed"))

    with pytest.raises(RuntimeError, match="requires PostgreSQL"):
        deploy.initialize_database()

    assert calls == []


def test_initialize_database_migrates_before_seeding(monkeypatch):
    calls = []
    monkeypatch.setattr(
        deploy,
        "engine",
        SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
    )
    monkeypatch.setattr(
        deploy.command,
        "upgrade",
        lambda config, revision: calls.append(("upgrade", revision)),
    )
    monkeypatch.setattr(deploy, "seed", lambda: calls.append(("seed",)))

    deploy.initialize_database()

    assert calls == [("upgrade", "head"), ("seed",)]
