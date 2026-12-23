import logging
import os
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config

from app.database import engine
from app.seed import seed


def initialize_database() -> None:
    if engine.dialect.name != "postgresql":
        raise RuntimeError(
            "Deployment requires PostgreSQL via DATABASE_URL; refusing to start with SQLite."
        )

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
