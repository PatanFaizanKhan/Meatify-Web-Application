from logging.config import fileConfig

from alembic import context
from app.config import get_settings
from app.database import Base, build_engine, normalize_database_url
import app.models

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def database_url() -> str:
    url = normalize_database_url(
        config.get_main_option("sqlalchemy.url") or get_settings().database_url
    )
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return url


def run_migrations_offline() -> None:
    url = database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = build_engine(database_url())
    try:
        with connectable.connect() as connection:
            sqlite = connection.dialect.name == "sqlite"
            raw_connection = connection.connection.driver_connection if sqlite else None
            if sqlite:
                raw_connection.execute("PRAGMA foreign_keys=OFF")
            try:
                context.configure(
                    connection=connection,
                    target_metadata=target_metadata,
                    compare_type=True,
                    render_as_batch=sqlite,
                )

                with context.begin_transaction():
                    context.run_migrations()
            except BaseException:
                if sqlite:
                    connection.rollback()
                    raw_connection.execute("PRAGMA foreign_keys=ON")
                raise
            else:
                if sqlite:
                    raw_connection.execute("PRAGMA foreign_keys=ON")
                    if raw_connection.execute("PRAGMA foreign_key_check").fetchone():
                        raise RuntimeError("Foreign key violations found after SQLite migration")
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
