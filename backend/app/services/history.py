"""Unified business history across sales, credit, stock and expenses."""

from __future__ import annotations

from datetime import date
from typing import Optional

from sqlmodel import Session, select

from ..models import (
    CreditTransaction,
    Customer,
    Expense,
    Sale,
    SaleItem,
    StockMovement,
)
from .money import qty, rupees
from .reports import period_range

TYPE_SALE = "sale"
TYPE_CREDIT = "credit"
TYPE_REPAYMENT = "repayment"
TYPE_STOCK_PURCHASE = "stock_purchase"
TYPE_STOCK_ADJUSTMENT = "stock_adjustment"
TYPE_EXPENSE = "expense"

ALL_TYPES = {
    TYPE_SALE,
    TYPE_CREDIT,
    TYPE_REPAYMENT,
    TYPE_STOCK_PURCHASE,
    TYPE_STOCK_ADJUSTMENT,
    TYPE_EXPENSE,
}


def _resolve_range(
    period: Optional[str], from_date: Optional[date], to_date: Optional[date]
) -> tuple[Optional[date], Optional[date]]:
    if from_date or to_date:
        return from_date, to_date
    if period:
        window = period_range(period)
        if window:
            return window
    return None, None


def build_history(
    session: Session,
    *,
    period: Optional[str] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
    types: Optional[set[str]] = None,
    customer_id: Optional[int] = None,
    product_id: Optional[int] = None,
    payment_status: Optional[str] = None,
    source: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> dict:
    start, end = _resolve_range(period, from_date, to_date)
    wanted = {t for t in (types or ALL_TYPES) if t in ALL_TYPES}
    entries: list[dict] = []

    customers = {c.id: c for c in session.exec(select(Customer)).all()}

    def in_range(value: date) -> bool:
        if start and value < start:
            return False
        if end and value > end:
            return False
        return True

    # ------------------------------------------------------------------ sales
    if TYPE_SALE in wanted:
        sale_ids_for_product: Optional[set[int]] = None
        if product_id:
            sale_ids_for_product = {
                row.sale_id
                for row in session.exec(
                    select(SaleItem).where(SaleItem.product_id == product_id)
                ).all()
            }
        statement = select(Sale)
        if start:
            statement = statement.where(Sale.sale_date >= start)
        if end:
            statement = statement.where(Sale.sale_date <= end)
        if customer_id:
            statement = statement.where(Sale.customer_id == customer_id)
        if payment_status:
            statement = statement.where(Sale.payment_status == payment_status)
        if source:
            statement = statement.where(Sale.source == source)
        for sale in session.exec(statement).all():
            if sale_ids_for_product is not None and sale.id not in sale_ids_for_product:
                continue
            paid = sale.amount_paid_paise
            entries.append(
                {
                    "key": f"sale-{sale.id}",
                    "type": TYPE_SALE,
                    "date": sale.sale_date.isoformat(),
                    "created_at": sale.created_at.isoformat(),
                    "title": f"Sale #{sale.id}",
                    "subtitle": sale.customer_name or ("Walk-in customer" if sale.item_count else "Counter sale"),
                    "amount": rupees(sale.subtotal_paise),
                    "paid": rupees(paid),
                    "credit": rupees(sale.credit_paise),
                    "direction": "in",
                    "source": sale.source,
                    "status": sale.status,
                    "customer_id": sale.customer_id,
                    "customer_name": sale.customer_name,
                    "product_id": None,
                    "product_name": None,
                    "quantity": None,
                    "unit": None,
                    "payment_status": sale.payment_status,
                    "payment_method": sale.payment_method,
                    "ref_id": sale.id,
                    "sale_id": sale.id,
                }
            )

    # --------------------------------------------------------------- credits
    if TYPE_CREDIT in wanted or TYPE_REPAYMENT in wanted:
        statement = select(CreditTransaction)
        if start:
            statement = statement.where(CreditTransaction.occurred_on >= start)
        if end:
            statement = statement.where(CreditTransaction.occurred_on <= end)
        if customer_id:
            statement = statement.where(CreditTransaction.customer_id == customer_id)
        if source:
            statement = statement.where(CreditTransaction.source == source)
        for entry in session.exec(statement).all():
            kind = TYPE_CREDIT if entry.kind == "credit" else TYPE_REPAYMENT
            if kind not in wanted:
                continue
            customer = customers.get(entry.customer_id)
            entries.append(
                {
                    "key": f"credit-{entry.id}",
                    "type": kind,
                    "date": entry.occurred_on.isoformat(),
                    "created_at": entry.created_at.isoformat(),
                    "title": "Udhaar given" if kind == TYPE_CREDIT else "Udhaar repayment",
                    "subtitle": (customer.name if customer else "Customer")
                    + (f" · Sale #{entry.sale_id}" if entry.sale_id else ""),
                    "amount": rupees(entry.amount_paise),
                    "paid": None,
                    "credit": None,
                    "direction": "out" if kind == TYPE_CREDIT else "in",
                    "source": entry.source,
                    "status": "completed",
                    "customer_id": entry.customer_id,
                    "customer_name": customer.name if customer else None,
                    "product_id": None,
                    "product_name": None,
                    "quantity": None,
                    "unit": None,
                    "payment_status": None,
                    "payment_method": entry.method,
                    "ref_id": entry.id,
                    "sale_id": entry.sale_id,
                }
            )

    # ---------------------------------------------------------------- stock
    if TYPE_STOCK_PURCHASE in wanted or TYPE_STOCK_ADJUSTMENT in wanted:
        statement = select(StockMovement)
        if product_id:
            statement = statement.where(StockMovement.product_id == product_id)
        if source:
            statement = statement.where(StockMovement.source == source)
        for movement in session.exec(statement).all():
            if movement.kind not in ("purchase", "adjustment"):
                continue
            kind = TYPE_STOCK_PURCHASE if movement.kind == "purchase" else TYPE_STOCK_ADJUSTMENT
            if kind not in wanted:
                continue
            movement_date = movement.created_at.date()
            if not in_range(movement_date):
                continue
            total_cost = movement.total_cost_paise
            if total_cost is None and movement.unit_cost_paise:
                total_cost = int(abs(movement.quantity_delta) * movement.unit_cost_paise)
            entries.append(
                {
                    "key": f"stock-{movement.id}",
                    "type": kind,
                    "date": movement_date.isoformat(),
                    "created_at": movement.created_at.isoformat(),
                    "title": "Stock purchase" if kind == TYPE_STOCK_PURCHASE else "Stock adjustment",
                    "subtitle": movement.product_name,
                    "amount": rupees(total_cost) if total_cost is not None else None,
                    "paid": None,
                    "credit": None,
                    "direction": "in" if movement.quantity_delta > 0 else "out",
                    "source": movement.source,
                    "status": "completed",
                    "customer_id": None,
                    "customer_name": None,
                    "product_id": movement.product_id,
                    "product_name": movement.product_name,
                    "quantity": qty(movement.quantity_delta),
                    "unit": None,
                    "payment_status": None,
                    "payment_method": None,
                    "ref_id": movement.id,
                    "sale_id": movement.sale_id,
                }
            )

    # ------------------------------------------------------------- expenses
    if TYPE_EXPENSE in wanted and not (customer_id or product_id or payment_status):
        statement = select(Expense)
        if start:
            statement = statement.where(Expense.expense_date >= start)
        if end:
            statement = statement.where(Expense.expense_date <= end)
        if source:
            statement = statement.where(Expense.source == source)
        for expense in session.exec(statement).all():
            entries.append(
                {
                    "key": f"expense-{expense.id}",
                    "type": TYPE_EXPENSE,
                    "date": expense.expense_date.isoformat(),
                    "created_at": expense.created_at.isoformat(),
                    "title": expense.category,
                    "subtitle": expense.description or "Expense",
                    "amount": rupees(expense.amount_paise),
                    "paid": None,
                    "credit": None,
                    "direction": "out",
                    "source": expense.source,
                    "status": "completed",
                    "customer_id": None,
                    "customer_name": None,
                    "product_id": None,
                    "product_name": None,
                    "quantity": None,
                    "unit": None,
                    "payment_status": None,
                    "payment_method": None,
                    "ref_id": expense.id,
                    "sale_id": None,
                }
            )

    entries.sort(key=lambda row: (row["date"], row["created_at"], row["key"]), reverse=True)
    totals = {
        "sales": round(
            sum(
                e["amount"] or 0
                for e in entries
                if e["type"] == TYPE_SALE and e["status"] != "cancelled"
            ),
            2,
        ),
        "expenses": round(sum(e["amount"] or 0 for e in entries if e["type"] == TYPE_EXPENSE), 2),
        "credit_given": round(sum(e["amount"] or 0 for e in entries if e["type"] == TYPE_CREDIT), 2),
        "repayments": round(sum(e["amount"] or 0 for e in entries if e["type"] == TYPE_REPAYMENT), 2),
        "stock_purchases": round(
            sum(e["amount"] or 0 for e in entries if e["type"] == TYPE_STOCK_PURCHASE), 2
        ),
    }
    total = len(entries)
    page = entries[offset : offset + limit]
    return {
        "items": page,
        "count": len(page),
        "total": total,
        "totals": totals,
        "range": {
            "start": start.isoformat() if start else None,
            "end": end.isoformat() if end else None,
            "period": period,
        },
    }
