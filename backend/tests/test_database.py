import pytest

from app.database import normalize_database_url


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "postgres://user:password@host:5432/meatify",
            "postgresql+psycopg://user:password@host:5432/meatify",
        ),
        (
            "postgresql://user:password@host:5432/meatify",
            "postgresql+psycopg://user:password@host:5432/meatify",
        ),
        (
            "postgresql+psycopg://user:password@host:5432/meatify",
            "postgresql+psycopg://user:password@host:5432/meatify",
        ),
        ("sqlite:///./meatify.db", "sqlite:///./meatify.db"),
    ],
)
def test_normalize_database_url_for_installed_drivers(url: str, expected: str) -> None:
    assert normalize_database_url(url) == expected
