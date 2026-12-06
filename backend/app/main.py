"""CompraClara FastAPI application entrypoint."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from backend.app.deps import get_dw_engine
from backend.routers import (
    anomalias,
    contrataciones,
    entidades,
    geografia,
    observabilidad,
    overview,
    proveedores,
)

app = FastAPI(
    title="CompraClara API",
    description=(
        "API analítica de contrataciones públicas del Perú basada en el estándar OCDS "
        "(OECE) y Datos Abiertos CONOSCE."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.api_route("/health", methods=["GET", "HEAD"], tags=["Sistema"])
def health_check():
    engine = get_dw_engine()
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "service": "compraclara-api"}


app.include_router(overview.router, prefix="/api/v1")
app.include_router(proveedores.router, prefix="/api/v1")
app.include_router(entidades.router, prefix="/api/v1")
app.include_router(contrataciones.router, prefix="/api/v1")
app.include_router(geografia.router, prefix="/api/v1")
app.include_router(anomalias.router, prefix="/api/v1")
app.include_router(observabilidad.router, prefix="/api/v1")

# Serve compiled React SPA in single-service deployments (e.g. Render)
_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _FRONTEND_DIST.is_dir():
    _assets_dir = _FRONTEND_DIST / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.api_route("/{full_path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "docs", "redoc", "openapi.json", "health")):
            raise HTTPException(status_code=404, detail="Not found")
        target = _FRONTEND_DIST / full_path
        if full_path and target.is_file():
            return FileResponse(str(target))
        return FileResponse(str(_FRONTEND_DIST / "index.html"))
