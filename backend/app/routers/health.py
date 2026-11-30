"""Health and service metadata endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlmodel import Session, select

from .. import __version__
from ..database import get_session
from ..models import Customer, Product, Sale

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/health")
def health(session: Session = Depends(get_session)) -> dict:
    database_status = "ok"
    try:
        session.execute(text("SELECT 1"))
        counts = {
            "products": len(session.exec(select(Product)).all()),
            "customers": len(session.exec(select(Customer)).all()),
            "sales": len(session.exec(select(Sale)).all()),
        }
    except Exception as exc:  # pragma: no cover - surfaced only on real db failure
        database_status = f"error: {exc}"
        counts = {}
    return {
        "status": "ok" if database_status == "ok" else "error",
        "app": "DukaanMitra",
        "version": __version__,
        "database": database_status,
        "counts": counts,
        "time": datetime.now().isoformat(timespec="seconds"),
    }


@router.get("")
def api_root() -> dict:
    return {
        "app": "DukaanMitra",
        "version": __version__,
        "description": "Voice-first business assistant for kirana stores",
        "docs": "/docs",
        "endpoints": [
            "/api/health",
            "/api/dashboard",
            "/api/products",
            "/api/customers",
            "/api/sales",
            "/api/expenses",
            "/api/reports/daily",
            "/api/reports/monthly",
            "/api/voice/command",
            "/api/settings",
        ],
    }
