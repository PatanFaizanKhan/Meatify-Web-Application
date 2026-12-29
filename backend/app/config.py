from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


PRODUCTION_STOREFRONT_ORIGIN = "https://meatify-web-application-1.onrender.com"


class Settings(BaseSettings):
    database_url: str = "sqlite:///./meatify.db"
    cors_origins: str = "http://localhost:5173"
    jwt_secret: str = ""
    jwt_expiry_minutes: int = 60
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    public_storefront_url: str = PRODUCTION_STOREFRONT_ORIGIN
    media_dir: str = "./media"
    public_media_url: str = "/media"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @property
    def allowed_origins(self) -> list[str]:
        origins = [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]
        if PRODUCTION_STOREFRONT_ORIGIN not in origins:
            origins.append(PRODUCTION_STOREFRONT_ORIGIN)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
