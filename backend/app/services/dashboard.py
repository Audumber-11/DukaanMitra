"""Dashboard aggregation: today's numbers, low stock, recent activity, chart."""

from __future__ import annotations

from datetime import date, timedelta

from sqlmodel import Session, select

from ..models import CreditTransaction, Customer, Expense, Product, Sale
from .demo import demo_present
from .ledger import balances_by_customer
from .money import rupees, to_paise
from .reports import summary_for_day


def _recent_transactions(session: Session, limit: int = 8) -> list[dict]:
    rows: list[dict] = []
    balances = balances_by_customer(session)
    customers = {c.id: c for c in session.exec(select(Customer)).all()}

    sales = session.exec(
        select(Sale).order_by(Sale.sale_date.desc(), Sale.created_at.desc()).limit(limit)
    ).all()
    for sale in sales:
        rows.append(
            {
                "key": f"sale-{sale.id}",
                "kind": "sale",
                "ref_id": sale.id,
                "date": sale.sale_date.isoformat(),
                "created_at": sale.created_at.isoformat(),
                "amount": rupees(sale.subtotal_paise),
                "direction": "in" if sale.status == "completed" else "neutral",
                "item_count": sale.item_count,
                "status": sale.status,
                "source": sale.source,
                "customer_name": sale.customer_name,
                "payment_status": sale.payment_status,
                "payment_method": sale.payment_method,
            }
        )

    expenses = session.exec(
        select(Expense).order_by(Expense.expense_date.desc(), Expense.created_at.desc()).limit(limit)
    ).all()
    for expense in expenses:
        rows.append(
            {
                "key": f"expense-{expense.id}",
                "kind": "expense",
                "ref_id": expense.id,
                "date": expense.expense_date.isoformat(),
                "created_at": expense.created_at.isoformat(),
                "amount": rupees(expense.amount_paise),
                "direction": "out",
                "category": expense.category,
                "status": "completed",
                "source": expense.source,
            }
        )

    credits = session.exec(
        select(CreditTransaction)
        .order_by(CreditTransaction.occurred_on.desc(), CreditTransaction.created_at.desc())
        .limit(limit)
    ).all()
    for entry in credits:
        customer = customers.get(entry.customer_id)
        rows.append(
            {
                "key": f"credit-{entry.id}",
                "kind": "credit" if entry.kind == "credit" else "repayment",
                "ref_id": entry.id,
                "date": entry.occurred_on.isoformat(),
                "created_at": entry.created_at.isoformat(),
                "amount": rupees(entry.amount_paise),
                "direction": "in" if entry.kind == "repayment" else "out",
                "customer_name": customer.name if customer else "",
                "customer_id": entry.customer_id,
                "status": "completed",
                "source": entry.source,
                "balance_after": rupees(balances.get(entry.customer_id, 0)),
            }
        )

    rows.sort(key=lambda row: (row["date"], row["created_at"]), reverse=True)
    return rows[:limit]


def _sales_chart(session: Session, end: date, days: int) -> list[dict]:
    start = end - timedelta(days=days - 1)
    sales = session.exec(
        select(Sale).where(
            Sale.sale_date >= start,
            Sale.sale_date <= end,
            Sale.status == "completed",
        )
    ).all()
    expenses = session.exec(
        select(Expense).where(Expense.expense_date >= start, Expense.expense_date <= end)
    ).all()
    sales_by_day: dict[str, int] = {}
    expenses_by_day: dict[str, int] = {}
    for sale in sales:
        key = sale.sale_date.isoformat()
        sales_by_day[key] = sales_by_day.get(key, 0) + sale.subtotal_paise
    for expense in expenses:
        key = expense.expense_date.isoformat()
        expenses_by_day[key] = expenses_by_day.get(key, 0) + expense.amount_paise

    chart = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        key = day.isoformat()
        chart.append(
            {
                "date": key,
                "sales": rupees(sales_by_day.get(key, 0)),
                "expenses": rupees(expenses_by_day.get(key, 0)),
            }
        )
    return chart


def dashboard_payload(session: Session, day: date, chart_days: int = 7) -> dict:
    summary = summary_for_day(session, day)
    products = session.exec(select(Product)).all()
    low_stock = sorted(
        [p for p in products if p.stock_qty <= p.low_stock_threshold],
        key=lambda p: p.stock_qty,
    )[:5]

    total_customers = len(session.exec(select(Customer)).all())
    has_data = bool(products) or total_customers > 0 or summary["sales_count"] > 0

    return {
        "date": day.isoformat(),
        "today": date.today().isoformat(),
        **summary,
        "customers_total": total_customers,
        "low_stock": [
            {
                "id": p.id,
                "name": p.name,
                "unit": p.unit,
                "stock_qty": p.stock_qty,
                "low_stock_threshold": p.low_stock_threshold,
                "category": p.category,
            }
            for p in low_stock
        ],
        "recent_transactions": _recent_transactions(session),
        "sales_chart": _sales_chart(session, day, max(3, min(chart_days, 31))),
        "has_data": has_data,
        "demo_data_present": demo_present(session),
    }
