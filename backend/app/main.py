"""DukaanMitra FastAPI application."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .database import init_db
from .routers import (
    customers,
    dashboard,
    expenses,
    health,
    history,
    products,
    reports,
    sales,
    settings,
    voice,
)
from .services.ledger import BusinessError, NotFoundError


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="DukaanMitra API",
    version=__version__,
    description=(
        "Voice-first multilingual business assistant for small kirana stores. "
        "Data is stored locally in SQLite; no external API keys are required."
    ),
    lifespan=lifespan,
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080",
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(BusinessError)
async def business_error_handler(_request: Request, exc: BusinessError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(NotFoundError)
async def not_found_handler(_request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "app": "DukaanMitra",
        "version": __version__,
        "status": "running",
        "docs": "/docs",
        "time": datetime.now().isoformat(timespec="seconds"),
    }


for router in (
    health.router,
    dashboard.router,
    products.router,
    customers.router,
    sales.router,
    expenses.router,
    reports.router,
    history.router,
    voice.router,
    settings.router,
):
    app.include_router(router)


# Create the database as soon as the module is imported, so `uvicorn` and tests
# both see a ready schema even if the lifespan is not executed.
init_db()
