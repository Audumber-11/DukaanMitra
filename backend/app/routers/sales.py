"""Sales endpoints."""

from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, col, select

from ..database import get_session
from ..models import Sale
from ..schemas import SaleCreate
from ..services.ledger import (
    BusinessError,
    NotFoundError,
    cancel_sale,
    delete_sale,
    record_sale,
    sale_out,
)
from ..services.money import rupees

router = APIRouter(prefix="/api/sales", tags=["sales"])


@router.get("")
def list_sales(
    day: Optional[date] = Query(default=None, alias="date"),
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    status: Optional[str] = None,
    customer_id: Optional[int] = None,
    payment_status: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> dict:
    statement = select(Sale)
    if day:
        statement = statement.where(Sale.sale_date == day)
    if from_date:
        statement = statement.where(Sale.sale_date >= from_date)
    if to_date:
        statement = statement.where(Sale.sale_date <= to_date)
    if status:
        statement = statement.where(Sale.status == status)
    if customer_id:
        statement = statement.where(Sale.customer_id == customer_id)
    if payment_status:
        statement = statement.where(Sale.payment_status == payment_status)
    statement = statement.order_by(
        col(Sale.sale_date).desc(), col(Sale.created_at).desc(), col(Sale.id).desc()
    )

    all_rows = list(session.exec(statement).all())
    page = list(session.exec(statement.offset(offset).limit(limit)).all())
    completed = [s for s in all_rows if s.status == "completed"]
    return {
        "items": [sale_out(session, sale) for sale in page],
        "count": len(all_rows),
        "totals": {
            "revenue": rupees(sum(s.subtotal_paise for s in completed)),
            "collected": rupees(sum(s.amount_paid_paise for s in completed)),
            "credit": rupees(sum(s.credit_paise for s in completed)),
            "sales_count": len(completed),
            "cancelled_count": len(all_rows) - len(completed),
        },
    }


@router.post("", status_code=201)
def create_sale(payload: SaleCreate, session: Session = Depends(get_session)) -> dict:
    sale = record_sale(session, payload)
    return sale_out(session, sale)


@router.get("/{sale_id}")
def read_sale(sale_id: int, session: Session = Depends(get_session)) -> dict:
    sale = session.get(Sale, sale_id)
    if sale is None:
        raise NotFoundError("Sale not found")
    return sale_out(session, sale)


@router.post("/{sale_id}/cancel")
def cancel(sale_id: int, session: Session = Depends(get_session)) -> dict:
    sale = cancel_sale(session, sale_id)
    return {
        "sale": sale_out(session, sale),
        "message": "Sale cancelled, stock restored and credit reversed",
    }


@router.delete("/{sale_id}")
def remove(sale_id: int, session: Session = Depends(get_session)) -> dict:
    sale = session.get(Sale, sale_id)
    if sale is None:
        raise NotFoundError("Sale not found")
    if sale.status != "cancelled":
        raise BusinessError("Cancel the sale first, then delete it permanently")
    delete_sale(session, sale_id)
    return {"deleted": True, "id": sale_id}
