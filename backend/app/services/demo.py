"""Optional demo data with fictional products, customers and transactions.

Everything seeded here is flagged ``is_demo`` so it can be removed again and is
labelled as demo data in the UI.  No real customer information is used.
"""

from __future__ import annotations

from datetime import date, timedelta

from sqlmodel import Session, select

from ..models import (
    CreditTransaction,
    Customer,
    Expense,
    Product,
    Sale,
    SaleItem,
    SalePayment,
    StockMovement,
    VoiceCommandLog,
)
from ..schemas import CreditEntryCreate, ExpenseCreate, SaleCreate, SaleItemCreate
from .ledger import BusinessError, add_credit_entry, record_expense, record_sale
from .money import to_paise

DEMO_PRODUCTS = [
    # name, category, purchase, selling, stock, unit, low_stock_threshold
    ("Rice", "Grains", 48, 62, 25, "kg", 8),
    ("Sugar", "Grains", 42, 52, 12, "kg", 5),
    ("Wheat Flour", "Grains", 34, 44, 18, "kg", 6),
    ("Cooking Oil", "Cooking", 128, 155, 9, "litre", 4),
    ("Biscuits", "Snacks", 8, 10, 40, "packet", 10),
    ("Tea Powder", "Beverages", 210, 260, 3, "kg", 4),
    ("Milk", "Dairy", 26, 30, 12, "litre", 10),
]

DEMO_CUSTOMERS = ["Ramesh", "Suresh", "Priya"]

DEMO_SALES = [
    (0, [("Rice", 2, None), ("Sugar", 1, None), ("Biscuits", 3, None)], "Morning counter sale"),
    (0, [("Cooking Oil", 1, None), ("Wheat Flour", 2, None), ("Milk", 2, None)], "Evening counter sale"),
    (1, [("Rice", 3, None), ("Tea Powder", 0.5, None), ("Biscuits", 5, None)], None),
    (2, [("Sugar", 2, None), ("Milk", 3, None)], None),
    (3, [("Wheat Flour", 3, None), ("Cooking Oil", 1, None)], None),
    (4, [("Rice", 4, None), ("Sugar", 1, None), ("Biscuits", 4, None)], None),
    (6, [("Milk", 2, None), ("Tea Powder", 0.5, None)], None),
]

DEMO_AGGREGATE_SALES = [
    (4, 1450, "Evening counter sales, entered without item details"),
]

DEMO_EXPENSES = [
    (0, "Transport", 120, "Tempo delivery charges"),
    (2, "Electricity", 850, "MSEB bill"),
    (3, "Packaging", 240, "Carry bags"),
    (5, "Rent", 4000, "Monthly shop rent"),
]

DEMO_CREDIT = [
    (5, "Ramesh", "credit", 1500),
    (2, "Ramesh", "repayment", 500),
    (4, "Suresh", "credit", 700),
    (3, "Priya", "credit", 1200),
    (0, "Priya", "repayment", 400),
]


def demo_product_count(session: Session) -> int:
    return len(session.exec(select(Product).where(Product.is_demo == True)).all())  # noqa: E712


def demo_present(session: Session) -> bool:
    return demo_product_count(session) > 0


def seed_demo_data(session: Session) -> dict:
    if demo_present(session):
        raise BusinessError(
            "Demo data is already loaded. Reset it first if you want to reload it."
        )
    existing_products = session.exec(select(Product)).all()
    if existing_products:
        raise BusinessError(
            "Your shop already has real products. Demo data can only be added to an empty shop."
        )

    try:
        return _seed_demo_data(session)
    except Exception:
        session.rollback()
        try:
            clear_demo_data(session)
        except Exception:  # pragma: no cover - best-effort cleanup
            session.rollback()
        raise


def _seed_demo_data(session: Session) -> dict:
    products: dict[str, Product] = {}
    for name, category, purchase, selling, stock, unit, threshold in DEMO_PRODUCTS:
        product = Product(
            name=name,
            category=category,
            purchase_price_paise=to_paise(purchase),
            selling_price_paise=to_paise(selling),
            stock_qty=float(stock),
            unit=unit,
            low_stock_threshold=float(threshold),
            is_demo=True,
        )
        session.add(product)
        products[name] = product
    session.commit()
    for product in products.values():
        session.refresh(product)

    customers: dict[str, Customer] = {}
    for name in DEMO_CUSTOMERS:
        customer = Customer(name=name, is_demo=True)
        session.add(customer)
        customers[name] = customer
    session.commit()
    for customer in customers.values():
        session.refresh(customer)

    sale_count = 0
    for days_ago, lines, note in DEMO_SALES:
        sale_date = date.today() - timedelta(days=days_ago)
        items = [
            SaleItemCreate(product_id=products[name].id, quantity=qty, unit_price=price)
            for name, qty, price in lines
        ]
        record_sale(
            session,
            SaleCreate(sale_date=sale_date, note=note, items=items, payment_method="cash"),
            source="demo",
            is_demo=True,
        )
        sale_count += 1

    for days_ago, total, note in DEMO_AGGREGATE_SALES:
        record_sale(
            session,
            SaleCreate(
                sale_date=date.today() - timedelta(days=days_ago),
                note=note,
                total_amount=float(total),
                payment_method="cash",
            ),
            source="demo",
            is_demo=True,
        )
        sale_count += 1

    for days_ago, category, amount, description in DEMO_EXPENSES:
        record_expense(
            session,
            ExpenseCreate(
                category=category,
                amount=float(amount),
                expense_date=date.today() - timedelta(days=days_ago),
                description=description,
            ),
            source="demo",
            is_demo=True,
        )

    for days_ago, customer_name, kind, amount in DEMO_CREDIT:
        add_credit_entry(
            session,
            customers[customer_name].id,
            CreditEntryCreate(
                kind=kind,
                amount=float(amount),
                occurred_on=date.today() - timedelta(days=days_ago),
                note="Demo record",
            ),
            source="demo",
            is_demo=True,
        )

    return {
        "products": len(products),
        "customers": len(customers),
        "sales": sale_count,
        "expenses": len(DEMO_EXPENSES),
        "credit_entries": len(DEMO_CREDIT),
    }


def clear_demo_data(session: Session) -> dict:
    """Remove every record that was created by the demo seeder."""
    demo_sales = list(session.exec(select(Sale).where(Sale.is_demo == True)).all())  # noqa: E712
    demo_sale_ids = [s.id for s in demo_sales if s.id is not None]

    if demo_sale_ids:
        for item in session.exec(select(SaleItem).where(SaleItem.sale_id.in_(demo_sale_ids))).all():
            session.delete(item)
        for payment in session.exec(
            select(SalePayment).where(SalePayment.sale_id.in_(demo_sale_ids))
        ).all():
            session.delete(payment)
        for movement in session.exec(
            select(StockMovement).where(StockMovement.sale_id.in_(demo_sale_ids))
        ).all():
            session.delete(movement)
        for credit in session.exec(
            select(CreditTransaction).where(CreditTransaction.sale_id.in_(demo_sale_ids))
        ).all():
            session.delete(credit)
    session.flush()
    for sale in demo_sales:
        session.delete(sale)

    for expense in session.exec(select(Expense).where(Expense.is_demo == True)).all():  # noqa: E712
        session.delete(expense)
    for entry in session.exec(
        select(CreditTransaction).where(CreditTransaction.is_demo == True)  # noqa: E712
    ).all():
        session.delete(entry)
    for customer in session.exec(select(Customer).where(Customer.is_demo == True)).all():  # noqa: E712
        session.delete(customer)

    demo_products = session.exec(select(Product).where(Product.is_demo == True)).all()  # noqa: E712
    demo_product_ids = [p.id for p in demo_products if p.id is not None]
    if demo_product_ids:
        for movement in session.exec(
            select(StockMovement).where(StockMovement.product_id.in_(demo_product_ids))
        ).all():
            session.delete(movement)
    session.flush()
    for product in demo_products:
        session.delete(product)

    session.commit()
    return {
        "sales": len(demo_sales),
        "products": len(demo_products),
    }


def reset_all_data(session: Session) -> dict:
    """Delete every business record (used by the 'start fresh' action)."""
    counts = {}
    for model, name in (
        (SalePayment, "sale_payments"),
        (StockMovement, "stock_movements"),
        (SaleItem, "sale_items"),
        (CreditTransaction, "credit_entries"),
        (Sale, "sales"),
        (Expense, "expenses"),
        (Customer, "customers"),
        (Product, "products"),
        (VoiceCommandLog, "voice_logs"),
    ):
        rows = session.exec(select(model)).all()
        counts[name] = len(rows)
        for row in rows:
            session.delete(row)
        session.flush()
    session.commit()
    return counts
