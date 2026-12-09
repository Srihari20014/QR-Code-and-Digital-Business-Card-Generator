"""FastAPI application entrypoint for QR Code and Digital Business Card Generator."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.database.seed import seed_defaults
from app.database.session import SessionLocal
from app.routers import admin, ai, analytics, auth, campaigns, cards, leads, public, qr, users

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        seed_defaults(db)
    except Exception:
        # Allows the app to boot before migrations are run if DB is empty
        pass
    finally:
        db.close()
    yield


app = FastAPI(
    title="QR Code and Digital Business Card Generator",
    description="Production REST API for Digital Business Cards, Static & Dynamic QR Codes, Scan Analytics, Campaigns, and Admin Moderation.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(cards.router)
app.include_router(qr.router)
app.include_router(public.router)
app.include_router(analytics.router)
app.include_router(campaigns.router)
app.include_router(leads.router)
app.include_router(admin.router)
app.include_router(ai.router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "app": settings.APP_NAME}
