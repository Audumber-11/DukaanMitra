"""Dashboard endpoint."""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from ..database import get_session
from ..models import ShopProfile
from ..services.dashboard import dashboard_payload

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def read_dashboard(
    day: Optional[date] = Query(default=None, alias="date"),
    chart_days: int = Query(default=7, ge=3, le=31),
    session: Session = Depends(get_session),
) -> dict:
    target = day or date.today()
    payload = dashboard_payload(session, target, chart_days)
    profile = session.exec(select(ShopProfile).where(ShopProfile.id == 1)).first()
    payload["shop"] = {
        "shop_name": profile.shop_name if profile else "My Kirana Store",
        "owner_name": profile.owner_name if profile else "",
        "language": profile.language if profile else "mr",
    }
    return payload
