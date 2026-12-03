"""CompraClara FastAPI application entrypoint."""

from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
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


@app.get("/health", tags=["Sistema"])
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
