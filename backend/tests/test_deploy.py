from types import SimpleNamespace

import pytest
from sqlalchemy import String, create_engine, inspect, text

import app.deploy as deploy


def test_initialize_database_refuses_sqlite_before_migrating_or_seeding(monkeypatch):
    calls = []
    monkeypatch.setattr(
        deploy,
        "engine",
        SimpleNamespace(dialect=SimpleNamespace(name="sqlite")),
    )
    monkeypatch.setattr(
        deploy,
        "ensure_alembic_version_capacity",
        lambda: calls.append("version_table"),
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
        deploy,
        "ensure_alembic_version_capacity",
        lambda: calls.append("version_table"),
    )
    monkeypatch.setattr(
        deploy.command,
        "upgrade",
        lambda config, revision: calls.append(("upgrade", revision)),
    )
    monkeypatch.setattr(deploy, "seed", lambda: calls.append(("seed",)))

    deploy.initialize_database()

    assert calls == ["version_table", ("upgrade", "head"), ("seed",)]


def test_version_table_is_created_wide_for_an_empty_database():
    test_engine = create_engine("sqlite://")
    try:
        with test_engine.begin() as connection:
            deploy._ensure_alembic_version_capacity(connection)

        column = inspect(test_engine).get_columns("alembic_version")[0]
        assert column["name"] == "version_num"
        assert column["type"].length == deploy.ALEMBIC_VERSION_COLUMN_LENGTH
    finally:
        test_engine.dispose()


def test_unversioned_nonempty_database_is_not_modified():
    test_engine = create_engine("sqlite://")
    try:
        with test_engine.begin() as connection:
            connection.execute(text("CREATE TABLE existing_data (value INTEGER)"))

        with test_engine.begin() as connection:
            with pytest.raises(RuntimeError, match="unversioned tables"):
                deploy._ensure_alembic_version_capacity(connection)

        names = set(inspect(test_engine).get_table_names())
        assert names == {"existing_data"}
    finally:
        test_engine.dispose()


def test_postgres_version_column_is_widened_without_changing_revision(monkeypatch):
    class FakeInspector:
        def has_table(self, table_name):
            return True

        def get_columns(self, table_name):
            return [{"name": "version_num", "type": String(32)}]

    class FakeConnection:
        dialect = SimpleNamespace(name="postgresql")

        def __init__(self):
            self.statements = []

        def exec_driver_sql(self, statement):
            self.statements.append(statement)

    connection = FakeConnection()
    monkeypatch.setattr(deploy, "inspect", lambda _: FakeInspector())

    deploy._ensure_alembic_version_capacity(connection)

    assert connection.statements == [
        "ALTER TABLE alembic_version ALTER COLUMN version_num TYPE VARCHAR(64)"
    ]
