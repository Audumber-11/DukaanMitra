"""Daily, weekly and monthly business reports."""

from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from ..database import get_session
from ..models import ShopProfile
from ..services.ledger import BusinessError
from ..services.reports import (
    format_day,
    month_bounds,
    range_label,
    report_narrative,
    summary_for_day,
    summary_for_range,
    summary_for_week,
    week_bounds,
)

router = APIRouter(prefix="/api/reports", tags=["reports"])

Language = Literal["mr", "hi", "en"]


def _shop_name(session: Session) -> str:
    profile = session.exec(select(ShopProfile).where(ShopProfile.id == 1)).first()
    return profile.shop_name if profile else ""


@router.get("/daily")
def daily_report(
    day: Optional[date] = Query(default=None, alias="date"),
    language: Language = "mr",
    session: Session = Depends(get_session),
) -> dict:
    target = day or date.today()
    summary = summary_for_day(session, target)
    return {
        "kind": "daily",
        "date": target.isoformat(),
        "start_date": target.isoformat(),
        "end_date": target.isoformat(),
        "date_label": format_day(target, language),
        "language": language,
        "summary": summary,
        "narrative": report_narrative(
            summary, target, target, language, _shop_name(session), "daily"
        ),
    }


@router.get("/weekly")
def weekly_report(
    day: Optional[date] = Query(default=None, alias="date"),
    language: Language = "mr",
    session: Session = Depends(get_session),
) -> dict:
    target = day or date.today()
    start, end = week_bounds(target)
    summary = summary_for_range(session, start, end)
    return {
        "kind": "weekly",
        "date": target.isoformat(),
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "date_label": range_label(start, end, language, "weekly"),
        "language": language,
        "summary": summary,
        "narrative": report_narrative(
            summary, start, end, language, _shop_name(session), "weekly"
        ),
    }


@router.get("/monthly")
def monthly_report(
    month: str = Query(default="", description="YYYY-MM"),
    language: Language = "mr",
    session: Session = Depends(get_session),
) -> dict:
    if not month:
        today = date.today()
        month = f"{today.year:04d}-{today.month:02d}"
    try:
        year_str, month_str = month.split("-")
        year, month_number = int(year_str), int(month_str)
        if not 1 <= month_number <= 12:
            raise ValueError
    except (ValueError, IndexError):
        raise BusinessError("Month must be in YYYY-MM format, for example 2026-11")
    first, last = month_bounds(year, month_number)
    summary = summary_for_range(session, first, last)
    return {
        "kind": "monthly",
        "month": month,
        "start_date": first.isoformat(),
        "end_date": last.isoformat(),
        "date_label": range_label(first, last, language, "monthly"),
        "language": language,
        "summary": summary,
        "narrative": report_narrative(
            summary, first, last, language, _shop_name(session), "monthly"
        ),
    }
