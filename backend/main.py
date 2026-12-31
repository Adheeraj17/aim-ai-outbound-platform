"""Main FastAPI Application for AIM COMPUTERS AI Outbound Calling Platform."""
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.routes import (
    agent_settings,
    analytics,
    appointments,
    auth,
    calling,
    calls,
    campaigns,
    compliance,
    dashboard,
    integrations,
    knowledge_base,
    leads,
    public_talk,
    webhooks,
)
from backend.security import SecurityAndRateLimitMiddleware
from database.config import get_settings
from database.seed import seed_initial_data
from database.session import SessionLocal, init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description=(
            "Production-oriented AI-powered outbound calling platform for AIM COMPUTERS "
            "(Tanuku, Andhra Pradesh) with Alex AI Voice Assistant, TRAI/DLT compliance controls, "
            "lead management, campaign orchestration, appointments, knowledge base RAG, and analytics."
        ),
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
    app.add_middleware(SecurityAndRateLimitMiddleware)

    @app.get("/api/health", tags=["System"])
    def health_check():
        return {
            "status": "ok",
            "service": settings.APP_NAME,
            "business": "AIM COMPUTERS, Tanuku, Andhra Pradesh",
            "agent": "Alex",
        }

    app.include_router(auth.router)
    app.include_router(dashboard.router)
    app.include_router(leads.router)
    app.include_router(campaigns.router)
    app.include_router(calling.router)
    app.include_router(calls.router)
    app.include_router(appointments.router)
    app.include_router(knowledge_base.router)
    app.include_router(agent_settings.router)
    app.include_router(analytics.router)
    app.include_router(integrations.router)
    app.include_router(compliance.router)
    app.include_router(public_talk.router)
    app.include_router(webhooks.router)

    # Serve built React SPA (frontend/dist) directly for unified single-service deployment (e.g. Render Free Tier)
    dist_dir = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found.")
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and str(candidate).startswith(str(dist_dir.resolve())):
                return FileResponse(str(candidate))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
