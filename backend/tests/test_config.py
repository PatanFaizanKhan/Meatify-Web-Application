from app.config import Settings, PRODUCTION_STOREFRONT_ORIGIN


def test_allowed_origins_always_includes_production_storefront():
    settings = Settings(cors_origins="http://localhost:5173")

    assert settings.allowed_origins == [
        "http://localhost:5173",
        PRODUCTION_STOREFRONT_ORIGIN,
    ]
