import logging
import os
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import Column, MetaData, PrimaryKeyConstraint, String, Table, inspect
from sqlalchemy.engine import Connection

from app.database import engine
from app.seed import seed

ALEMBIC_VERSION_COLUMN_LENGTH = 64


def _ensure_alembic_version_capacity(connection: Connection) -> None:
    inspector = inspect(connection)
    if not inspector.has_table("alembic_version"):
        if inspector.get_table_names():
            raise RuntimeError(
                "PostgreSQL has unversioned tables; refusing to initialize Alembic state. "
                "Verify the existing schema before stamping or migrating."
            )
        Table(
            "alembic_version",
            MetaData(),
            Column(
                "version_num",
                String(ALEMBIC_VERSION_COLUMN_LENGTH),
                nullable=False,
            ),
            PrimaryKeyConstraint("version_num", name="alembic_version_pkc"),
        ).create(connection)
        return

    version_column = next(
        (
            column
            for column in inspector.get_columns("alembic_version")
            if column["name"] == "version_num"
        ),
        None,
    )
    if version_column is None or not isinstance(version_column["type"], String):
        raise RuntimeError(
            "PostgreSQL alembic_version.version_num must be a string column."
        )

    current_length = version_column["type"].length
    if current_length is None or current_length >= ALEMBIC_VERSION_COLUMN_LENGTH:
        return
    if connection.dialect.name != "postgresql":
        raise RuntimeError(
            "Alembic version column resizing is supported only for PostgreSQL deployments."
        )

    connection.exec_driver_sql(
        "ALTER TABLE alembic_version "
        "ALTER COLUMN version_num TYPE VARCHAR(64)"
    )


def ensure_alembic_version_capacity() -> None:
    with engine.begin() as connection:
        _ensure_alembic_version_capacity(connection)


def initialize_database() -> None:
    if engine.dialect.name != "postgresql":
        raise RuntimeError(
            "Deployment requires PostgreSQL via DATABASE_URL; refusing to start with SQLite."
        )

    ensure_alembic_version_capacity()
    alembic_config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(alembic_config, "head")
    seed()
    logging.getLogger(__name__).info("Database migrations and starter catalog completed.")


def main() -> None:
    initialize_database()
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
    )


if __name__ == "__main__":
    main()
