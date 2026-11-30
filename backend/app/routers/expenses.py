"""Expense endpoints."""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, col, select

from ..database import get_session
from ..models import Expense
from ..schemas import ExpenseCreate
from ..services.ledger import BusinessError, delete_expense, expense_out, record_expense
from ..services.money import rupees

router = APIRouter(prefix="/api/expenses", tags=["expenses"])

CATEGORIES = [
    "Rent",
    "Electricity",
    "Packaging",
    "Transport",
    "Employee salary",
    "Maintenance",
    "Other",
]


def _month_bounds(month: str) -> tuple[date, date]:
    try:
        year_str, month_str = month.split("-")
        year, month_number = int(year_str), int(month_str)
        if not 1 <= month_number <= 12:
            raise ValueError
        last_day = monthrange(year, month_number)[1]
        return date(year, month_number, 1), date(year, month_number, last_day)
    except (ValueError, IndexError):
        raise BusinessError("Month must be in YYYY-MM format, for example 2026-11")


@router.get("")
def list_expenses(
    day: Optional[date] = Query(default=None, alias="date"),
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    category: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=300),
    session: Session = Depends(get_session),
) -> dict:
    statement = select(Expense)
    if day:
        statement = statement.where(Expense.expense_date == day)
    if from_date:
        statement = statement.where(Expense.expense_date >= from_date)
    if to_date:
        statement = statement.where(Expense.expense_date <= to_date)
    if category:
        statement = statement.where(Expense.category == category)
    statement = statement.order_by(col(Expense.expense_date).desc(), col(Expense.created_at).desc())
    rows = list(session.exec(statement.limit(limit)).all())
    custom = sorted({e.category for e in session.exec(select(Expense)).all() if e.category not in CATEGORIES})
    return {
        "items": [expense_out(e) for e in rows],
        "total": rupees(sum(e.amount_paise for e in rows)),
        "count": len(rows),
        "categories": CATEGORIES,
        "custom_categories": custom,
    }


@router.post("", status_code=201)
def create_expense(payload: ExpenseCreate, session: Session = Depends(get_session)) -> dict:
    expense = record_expense(session, payload)
    return expense_out(expense)


@router.get("/summary")
def expense_summary(
    month: str = Query(default="", description="YYYY-MM"),
    session: Session = Depends(get_session),
) -> dict:
    if not month:
        today = date.today()
        month = f"{today.year:04d}-{today.month:02d}"
    start, end = _month_bounds(month)
    rows = list(
        session.exec(
            select(Expense).where(Expense.expense_date >= start, Expense.expense_date <= end)
        ).all()
    )
    by_category: dict[str, int] = {}
    by_day: dict[str, int] = {}
    for expense in rows:
        by_category[expense.category] = (
            by_category.get(expense.category, 0) + expense.amount_paise
        )
        key = expense.expense_date.isoformat()
        by_day[key] = by_day.get(key, 0) + expense.amount_paise
    total = sum(e.amount_paise for e in rows)
    return {
        "month": month,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "total": rupees(total),
        "count": len(rows),
        "by_category": [
            {"category": name, "total": rupees(value)}
            for name, value in sorted(by_category.items(), key=lambda kv: kv[1], reverse=True)
        ],
        "by_day": [{"date": key, "total": rupees(by_day[key])} for key in sorted(by_day)],
        "categories": CATEGORIES,
    }


@router.delete("/{expense_id}")
def remove_expense(expense_id: int, session: Session = Depends(get_session)) -> dict:
    delete_expense(session, expense_id)
    return {"deleted": True, "id": expense_id}
