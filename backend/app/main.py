from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.commerce import router as commerce_router
from app.api.delivery import router as delivery_router
from app.api.engagement import router as engagement_router
from app.api.routes import router as api_router
from app.config import get_settings


settings = get_settings()
app = FastAPI(
    title="MEATIFY API",
    description="REST API for the MEATIFY customer storefront.",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(api_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(commerce_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(delivery_router, prefix="/api/v1")
app.include_router(engagement_router, prefix="/api/v1")

media_path = Path(settings.media_dir).resolve()
media_path.mkdir(parents=True, exist_ok=True)
app.mount(settings.public_media_url, StaticFiles(directory=media_path), name="media")

product_images_path = Path(__file__).resolve().parent / "static" / "product-images"
app.mount(
    "/product-images",
    StaticFiles(directory=product_images_path),
    name="product-images",
)
