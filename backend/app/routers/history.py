"""Unified transaction history with filters."""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from ..database import get_session
from ..services.history import build_history

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
def read_history(
    period: Optional[str] = Query(default=None, pattern="^(today|yesterday|week|last_week|month|last_month)$"),
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    types: Optional[str] = Query(default=None, description="Comma-separated transaction types"),
    customer_id: Optional[int] = None,
    product_id: Optional[int] = None,
    payment_status: Optional[str] = Query(default=None, pattern="^(paid|partial|unpaid)$"),
    source: Optional[str] = Query(default=None, pattern="^(manual|voice|demo)$"),
    limit: int = Query(default=100, ge=1, le=300),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> dict:
    selected = {t.strip() for t in types.split(",") if t.strip()} if types else None
    return build_history(
        session,
        period=period,
        from_date=from_date,
        to_date=to_date,
        types=selected,
        customer_id=customer_id,
        product_id=product_id,
        payment_status=payment_status,
        source=source,
        limit=limit,
        offset=offset,
    )
