"""Write-side business logic: sales, payments, stock, udhaar ledger, expenses.

Each operation runs in a single database transaction.  A sale either saves its
items, payments, stock changes and credit entry together, or changes nothing.
All money arithmetic uses integer paise.
"""

from __future__ import annotations

from datetime import date
from typing import Iterable, Optional, Sequence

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
    local_now,
)
from ..schemas import CreditEntryCreate, ExpenseCreate, SaleCreate
from .money import (
    line_total_paise,
    qty,
    rupees,
    stock_value_paise,
    to_paise,
)


class BusinessError(ValueError):
    """A user-facing validation failure (mapped to HTTP 400 by the API)."""


class NotFoundError(LookupError):
    """A requested record does not exist (mapped to HTTP 404)."""


# --------------------------------------------------------------------------- #
# Serializers
# --------------------------------------------------------------------------- #

def product_out(product: Product) -> dict:
    low = product.stock_qty <= product.low_stock_threshold
    return {
        "id": product.id,
        "name": product.name,
        "category": product.category,
        "purchase_price": rupees(product.purchase_price_paise),
        "selling_price": rupees(product.selling_price_paise),
        "stock_qty": qty(product.stock_qty),
        "unit": product.unit,
        "low_stock_threshold": qty(product.low_stock_threshold),
        "is_low_stock": low,
        "stock_value": rupees(
            stock_value_paise(product.stock_qty, product.purchase_price_paise)
        ),
        "margin": rupees(product.selling_price_paise - product.purchase_price_paise),
        "is_demo": product.is_demo,
        "created_at": product.created_at.isoformat(),
    }


def customer_out(customer: Customer, balance_paise: int) -> dict:
    return {
        "id": customer.id,
        "name": customer.name,
        "phone": customer.phone,
        "balance": rupees(balance_paise),
        "has_due": balance_paise > 0,
        "advance": rupees(max(0, -balance_paise)),
        "is_demo": customer.is_demo,
        "created_at": customer.created_at.isoformat(),
    }


def credit_entry_out(entry: CreditTransaction) -> dict:
    return {
        "id": entry.id,
        "customer_id": entry.customer_id,
        "kind": entry.kind,
        "amount": rupees(entry.amount_paise),
        "method": entry.method,
        "sale_id": entry.sale_id,
        "note": entry.note,
        "occurred_on": entry.occurred_on.isoformat(),
        "source": entry.source,
        "created_at": entry.created_at.isoformat(),
    }


def expense_out(expense: Expense) -> dict:
    return {
        "id": expense.id,
        "category": expense.category,
        "amount": rupees(expense.amount_paise),
        "expense_date": expense.expense_date.isoformat(),
        "description": expense.description,
        "source": expense.source,
        "is_demo": expense.is_demo,
        "created_at": expense.created_at.isoformat(),
    }


def sale_items(session: Session, sale_id: int) -> list[SaleItem]:
    return list(
        session.exec(select(SaleItem).where(SaleItem.sale_id == sale_id)).all()
    )


def sale_payments(session: Session, sale_id: int) -> list[SalePayment]:
    return list(
        session.exec(select(SalePayment).where(SalePayment.sale_id == sale_id)).all()
    )


def sale_out(session: Session, sale: Sale, include_items: bool = True) -> dict:
    data = {
        "id": sale.id,
        "sale_date": sale.sale_date.isoformat(),
        "total_amount": rupees(sale.subtotal_paise),
        "amount_paid": rupees(sale.amount_paid_paise),
        "credit_amount": rupees(sale.credit_paise),
        "payment_status": sale.payment_status,
        "payment_method": sale.payment_method,
        "customer_id": sale.customer_id,
        "customer_name": sale.customer_name,
        "item_count": sale.item_count,
        "note": sale.note,
        "source": sale.source,
        "status": sale.status,
        "is_demo": sale.is_demo,
        "created_at": sale.created_at.isoformat(),
    }
    if include_items:
        data["items"] = [
            {
                "id": item.id,
                "product_id": item.product_id,
                "product_name": item.product_name,
                "quantity": qty(item.quantity),
                "unit": item.unit,
                "unit_price": rupees(item.unit_price_paise),
                "unit_cost": rupees(item.unit_cost_paise),
                "line_total": rupees(item.line_total_paise),
            }
            for item in sale_items(session, sale.id)
        ]
        data["payments"] = [
            {"id": payment.id, "method": payment.method, "amount": rupees(payment.amount_paise)}
            for payment in sale_payments(session, sale.id)
        ]
    return data


# --------------------------------------------------------------------------- #
# Customers and udhaar ledger
# --------------------------------------------------------------------------- #

def balances_by_customer(session: Session) -> dict[int, int]:
    """Outstanding udhaar per customer in paise, calculated from the ledger."""
    totals: dict[int, int] = {}
    for entry in session.exec(select(CreditTransaction)).all():
        sign = 1 if entry.kind == "credit" else -1
        totals[entry.customer_id] = totals.get(entry.customer_id, 0) + sign * entry.amount_paise
    return totals


def customer_balance(session: Session, customer_id: int) -> int:
    return balances_by_customer(session).get(customer_id, 0)


def get_customer(session: Session, customer_id: int) -> Customer:
    customer = session.get(Customer, customer_id)
    if customer is None:
        raise NotFoundError("Customer not found")
    return customer


def find_customer_by_name(session: Session, name: str) -> Optional[Customer]:
    lowered = name.strip().lower()
    if not lowered:
        return None
    for candidate in session.exec(select(Customer)).all():
        if candidate.name.strip().lower() == lowered:
            return candidate
    return None


def ensure_customer(session: Session, name: str, phone: Optional[str] = None) -> tuple[Customer, bool]:
    """Return (customer, created). Flushes but does not commit."""
    cleaned = " ".join(name.split()).strip()
    if not cleaned:
        raise BusinessError("Customer name is missing")
    existing = find_customer_by_name(session, cleaned)
    if existing is not None:
        return existing, False
    customer = Customer(name=cleaned[:120], phone=phone)
    session.add(customer)
    session.flush()
    return customer, True


def create_customer(session: Session, name: str, phone: Optional[str] = None) -> Customer:
    customer, _ = ensure_customer(session, name, phone)
    session.commit()
    session.refresh(customer)
    return customer


def _insert_credit_entries(
    session: Session,
    customer_id: int,
    entries: Sequence[tuple[str, int, Optional[str]]],
    occurred_on: date,
    note: Optional[str],
    source: str,
    is_demo: bool,
    sale_id: Optional[int] = None,
) -> list[CreditTransaction]:
    """entries = [(kind, amount_paise, method)] — caller validates and commits."""
    rows: list[CreditTransaction] = []
    for kind, amount_paise, method in entries:
        row = CreditTransaction(
            customer_id=customer_id,
            kind=kind,
            amount_paise=amount_paise,
            method=method,
            sale_id=sale_id,
            note=note,
            occurred_on=occurred_on,
            source=source,
            is_demo=is_demo,
        )
        session.add(row)
        rows.append(row)
    session.flush()
    return rows


def add_credit_entry(
    session: Session,
    customer_id: int,
    payload: CreditEntryCreate,
    source: str = "manual",
    is_demo: bool = False,
) -> dict:
    customer = get_customer(session, customer_id)
    amount = to_paise(payload.amount)
    if amount <= 0:
        raise BusinessError("Amount must be greater than zero")
    if payload.kind == "repayment":
        balance = customer_balance(session, customer_id)
        if amount > balance:
            raise BusinessError(
                f"Repayment is more than {customer.name}'s outstanding balance of "
                f"₹{rupees(balance):.2f}"
            )
    try:
        rows = _insert_credit_entries(
            session,
            customer_id,
            [(payload.kind, amount, payload.method or "unspecified")],
            payload.occurred_on or date.today(),
            payload.note,
            source,
            is_demo,
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(rows[0])
    return {
        "entry": credit_entry_out(rows[0]),
        "customer": customer_out(customer, customer_balance(session, customer_id)),
    }


def record_repayment_payments(
    session: Session,
    customer_id: int,
    payments: Sequence[tuple[str, int]],
    occurred_on: date,
    note: Optional[str],
    source: str = "voice",
) -> dict:
    """Record one repayment row per method (e.g. ₹500 cash + ₹300 UPI)."""
    customer = get_customer(session, customer_id)
    valid = [(method or "unspecified", amount) for method, amount in payments if amount > 0]
    total = sum(amount for _, amount in valid)
    if total <= 0:
        raise BusinessError("Repayment amount is missing")
    balance = customer_balance(session, customer_id)
    if total > balance:
        raise BusinessError(
            f"Repayment is more than {customer.name}'s outstanding balance of "
            f"₹{rupees(balance):.2f}"
        )
    try:
        rows = _insert_credit_entries(
            session,
            customer_id,
            [("repayment", amount, method) for method, amount in valid],
            occurred_on,
            note,
            source,
            False,
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return {
        "entries": [credit_entry_out(row) for row in rows],
        "total": rupees(total),
        "customer": customer_out(customer, customer_balance(session, customer_id)),
    }


def delete_credit_entry(session: Session, entry_id: int) -> None:
    entry = session.get(CreditTransaction, entry_id)
    if entry is None:
        raise NotFoundError("Credit transaction not found")
    customer_id = entry.customer_id
    if entry.kind == "repayment":
        # Removing a repayment increases the balance; that is allowed.
        session.delete(entry)
    else:
        balance = customer_balance(session, customer_id)
        if balance - entry.amount_paise < 0:
            raise BusinessError(
                "This credit entry is partly repaid. Delete the repayments first, "
                "or keep the ledger as it is."
            )
        session.delete(entry)
    session.commit()


# --------------------------------------------------------------------------- #
# Products and stock
# --------------------------------------------------------------------------- #

def get_product(session: Session, product_id: int) -> Product:
    product = session.get(Product, product_id)
    if product is None:
        raise NotFoundError("Product not found")
    return product


def apply_stock_change(
    session: Session,
    product: Product,
    delta: float,
    kind: str,
    note: Optional[str] = None,
    sale_id: Optional[int] = None,
    unit_cost_paise: Optional[int] = None,
    total_cost_paise: Optional[int] = None,
    source: str = "manual",
) -> None:
    """Mutate stock in-memory and append a stock movement (caller commits)."""
    new_qty = qty(product.stock_qty + delta)
    if new_qty < -1e-9:
        raise BusinessError(
            f"Not enough stock for {product.name}. Available: {product.stock_qty:g} {product.unit}"
        )
    product.stock_qty = max(new_qty, 0.0)
    product.updated_at = local_now()
    session.add(product)
    session.add(
        StockMovement(
            product_id=product.id,
            product_name=product.name,
            kind=kind,
            quantity_delta=qty(delta),
            unit_cost_paise=unit_cost_paise,
            total_cost_paise=total_cost_paise,
            source=source,
            note=note,
            sale_id=sale_id,
        )
    )


def create_product(
    session: Session,
    *,
    name: str,
    unit: str,
    category: str = "General",
    purchase_price_paise: int = 0,
    selling_price_paise: int = 0,
    stock_qty: float = 0,
    low_stock_threshold: float = 5,
    source: str = "manual",
    is_demo: bool = False,
    note: Optional[str] = None,
) -> Product:
    existing = None
    for candidate in session.exec(select(Product)).all():
        if candidate.name.strip().lower() == name.strip().lower():
            existing = candidate
            break
    if existing is not None:
        raise BusinessError(f"A product named '{name}' already exists")
    product = Product(
        name=name[:120],
        category=category or "General",
        unit=unit or "pcs",
        purchase_price_paise=max(0, int(purchase_price_paise)),
        selling_price_paise=max(0, int(selling_price_paise)),
        stock_qty=qty(stock_qty),
        low_stock_threshold=qty(low_stock_threshold),
        is_demo=is_demo,
    )
    session.add(product)
    session.flush()
    if product.stock_qty:
        session.add(
            StockMovement(
                product_id=product.id,
                product_name=product.name,
                kind="purchase",
                quantity_delta=product.stock_qty,
                unit_cost_paise=product.purchase_price_paise or None,
                total_cost_paise=stock_value_paise(
                    product.stock_qty, product.purchase_price_paise
                )
                or None,
                source=source,
                note=note or "Opening stock",
            )
        )
    return product


def add_stock(
    session: Session,
    product_id: int,
    delta: float,
    kind: str = "purchase",
    note: Optional[str] = None,
    purchase_price_paise: Optional[int] = None,
    selling_price_paise: Optional[int] = None,
    total_cost_paise: Optional[int] = None,
    source: str = "manual",
) -> dict:
    product = get_product(session, product_id)
    if delta == 0:
        raise BusinessError("Quantity change cannot be zero")
    if purchase_price_paise is not None and purchase_price_paise < 0:
        raise BusinessError("Purchase price cannot be negative")
    if selling_price_paise is not None and selling_price_paise < 0:
        raise BusinessError("Selling price cannot be negative")

    cost_price = (
        purchase_price_paise
        if purchase_price_paise is not None
        else product.purchase_price_paise
    )
    calculated_total = (
        stock_value_paise(delta, cost_price)
        if (kind == "purchase" and delta > 0 and cost_price)
        else None
    )
    if (
        total_cost_paise is not None
        and calculated_total is not None
        and total_cost_paise != calculated_total
    ):
        raise BusinessError(
            "The stated stock value does not match purchase price × quantity. "
            "Please say the purchase price per unit or the total value, not both."
        )

    try:
        if purchase_price_paise is not None:
            product.purchase_price_paise = purchase_price_paise
        if selling_price_paise is not None:
            product.selling_price_paise = selling_price_paise
        apply_stock_change(
            session,
            product,
            delta,
            kind,
            note,
            unit_cost_paise=cost_price if kind == "purchase" and delta > 0 else None,
            total_cost_paise=calculated_total,
            source=source,
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(product)
    return product_out(product)


def delete_product(session: Session, product_id: int) -> None:
    product = get_product(session, product_id)
    used_in_sale = session.exec(
        select(SaleItem).where(SaleItem.product_id == product_id).limit(1)
    ).first()
    if used_in_sale is not None:
        raise BusinessError(
            "This product appears in past sales. Keep it so old sales stay accurate, "
            "or edit it instead."
        )
    for movement in session.exec(
        select(StockMovement).where(StockMovement.product_id == product_id)
    ).all():
        session.delete(movement)
    session.flush()
    session.delete(product)
    session.commit()


# --------------------------------------------------------------------------- #
# Sales and payments
# --------------------------------------------------------------------------- #

def _payment_plan(
    payload: SaleCreate, total_paise: int, customer: Optional[Customer]
) -> tuple[int, int, str, list[tuple[str, int]]]:
    """Return (paid_paise, credit_paise, method, [(method, paise)])."""
    rows: list[tuple[str, int]] = []
    if payload.payments:
        for payment in payload.payments:
            amount = to_paise(payment.amount)
            if amount > 0:
                rows.append((payment.method, amount))
        paid = sum(amount for _, amount in rows)
    elif payload.amount_paid is not None:
        paid = to_paise(payload.amount_paid)
        if paid > 0:
            rows.append((payload.payment_method, paid))
    elif payload.payment_status == "unpaid":
        paid = 0
    else:
        paid = total_paise
        rows.append((payload.payment_method, paid))

    if paid > total_paise:
        raise BusinessError("Amount paid cannot be more than the sale total")
    credit = total_paise - paid

    if payload.payment_status == "paid" and credit > 0:
        raise BusinessError("Payment is less than the sale total, so the status cannot be 'paid'")
    if payload.payment_status == "unpaid" and paid > 0:
        raise BusinessError("An unpaid sale cannot have a payment amount")
    if credit > 0 and customer is None:
        raise BusinessError("Select a customer for a credit or partially paid sale")

    methods = {method for method, _ in rows}
    if len(methods) > 1:
        method = "mixed"
    elif methods:
        method = next(iter(methods))
    elif credit == total_paise:
        method = "credit"
    else:
        method = payload.payment_method
    return paid, credit, method, rows


def record_sale(
    session: Session,
    payload: SaleCreate,
    source: str = "manual",
    is_demo: bool = False,
) -> Sale:
    sale_date = payload.sale_date or date.today()
    customer = session.get(Customer, payload.customer_id) if payload.customer_id else None
    if payload.customer_id and customer is None:
        raise NotFoundError("Customer not found")

    try:
        lines: list[SaleItem] = []
        products: dict[int, Product] = {}
        if payload.items:
            product_ids = [item.product_id for item in payload.items]
            products = {
                p.id: p
                for p in session.exec(select(Product).where(Product.id.in_(product_ids))).all()
            }
            missing = [pid for pid in product_ids if pid not in products]
            if missing:
                raise BusinessError("One or more selected products no longer exist")

            total_paise = 0
            for item in payload.items:
                product = products[item.product_id]
                if item.quantity > product.stock_qty + 1e-9:
                    raise BusinessError(
                        f"Not enough stock for {product.name}. "
                        f"Available: {product.stock_qty:g} {product.unit}"
                    )
                unit_price = (
                    to_paise(item.unit_price)
                    if item.unit_price is not None
                    else product.selling_price_paise
                )
                if unit_price <= 0:
                    raise BusinessError(
                        f"{product.name} has no selling price. Set a price in Inventory first."
                    )
                line_total = line_total_paise(unit_price, item.quantity)
                total_paise += line_total
                lines.append(
                    SaleItem(
                        sale_id=0,
                        product_id=product.id,
                        product_name=product.name,
                        quantity=qty(item.quantity),
                        unit=product.unit,
                        unit_price_paise=unit_price,
                        unit_cost_paise=product.purchase_price_paise,
                        line_total_paise=line_total,
                    )
                )
        else:
            total_paise = to_paise(payload.total_amount)

        if total_paise <= 0:
            raise BusinessError("Sale total must be greater than zero")

        paid_paise, credit_paise, method, payment_rows = _payment_plan(
            payload, total_paise, customer
        )

        sale = Sale(
            sale_date=sale_date,
            customer_id=customer.id if customer else None,
            customer_name=customer.name if customer else None,
            subtotal_paise=total_paise,
            amount_paid_paise=paid_paise,
            credit_paise=credit_paise,
            payment_status=(
                "paid" if credit_paise == 0 else "unpaid" if paid_paise == 0 else "partial"
            ),
            payment_method=method,
            item_count=len(lines),
            note=payload.note,
            source=source,
            is_demo=is_demo,
        )
        session.add(sale)
        session.flush()

        for line in lines:
            line.sale_id = sale.id
            session.add(line)
        for item in payload.items:
            product = products[item.product_id]
            apply_stock_change(
                session,
                product,
                -item.quantity,
                "sale",
                note=f"Sale #{sale.id}",
                sale_id=sale.id,
                source=source,
            )
        for payment_method, amount in payment_rows:
            session.add(
                SalePayment(
                    sale_id=sale.id,
                    method=payment_method or "unspecified",
                    amount_paise=amount,
                )
            )
        if credit_paise > 0:
            _insert_credit_entries(
                session,
                customer.id,
                [("credit", credit_paise, method)],
                sale_date,
                f"Credit on sale #{sale.id}",
                source,
                is_demo,
                sale_id=sale.id,
            )
        sale.item_count = len(lines)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(sale)
    return sale


def cancel_sale(session: Session, sale_id: int) -> Sale:
    sale = session.get(Sale, sale_id)
    if sale is None:
        raise NotFoundError("Sale not found")
    if sale.status == "cancelled":
        raise BusinessError("This sale is already cancelled")
    try:
        products = {p.id: p for p in session.exec(select(Product)).all()}
        for item in sale_items(session, sale_id):
            product = products.get(item.product_id) if item.product_id else None
            if product is not None:
                apply_stock_change(
                    session,
                    product,
                    item.quantity,
                    "sale_cancel",
                    note=f"Cancelled sale #{sale.id}",
                    sale_id=sale.id,
                    source="system",
                )
        linked = session.exec(
            select(CreditTransaction).where(
                CreditTransaction.sale_id == sale_id,
                CreditTransaction.kind == "credit",
            )
        ).all()
        for entry in linked:
            balance = customer_balance(session, entry.customer_id)
            if balance - entry.amount_paise < 0:
                raise BusinessError(
                    "This credit sale has repayments against it. Adjust the customer "
                    "ledger before cancelling the sale."
                )
            session.delete(entry)
        sale.status = "cancelled"
        sale.cancelled_at = local_now()
        session.add(sale)
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(sale)
    return sale


def delete_sale(session: Session, sale_id: int) -> None:
    sale = session.get(Sale, sale_id)
    if sale is None:
        raise NotFoundError("Sale not found")
    if sale.status != "cancelled":
        raise BusinessError("Cancel the sale first, then delete it permanently")
    try:
        for item in sale_items(session, sale_id):
            session.delete(item)
        for payment in sale_payments(session, sale_id):
            session.delete(payment)
        for credit in session.exec(
            select(CreditTransaction).where(CreditTransaction.sale_id == sale_id)
        ).all():
            session.delete(credit)
        for movement in session.exec(
            select(StockMovement).where(StockMovement.sale_id == sale_id)
        ).all():
            session.delete(movement)
        session.delete(sale)
        session.commit()
    except Exception:
        session.rollback()
        raise


# --------------------------------------------------------------------------- #
# Expenses
# --------------------------------------------------------------------------- #

def record_expense(
    session: Session,
    payload: ExpenseCreate,
    source: str = "manual",
    is_demo: bool = False,
    commit: bool = True,
) -> Expense:
    amount = to_paise(payload.amount)
    if amount <= 0:
        raise BusinessError("Expense amount must be greater than zero")
    expense = Expense(
        category=payload.category,
        amount_paise=amount,
        expense_date=payload.expense_date or date.today(),
        description=payload.description,
        source=source,
        is_demo=is_demo,
    )
    session.add(expense)
    if commit:
        session.commit()
        session.refresh(expense)
    return expense


def record_expenses_bulk(
    session: Session,
    entries: Iterable[ExpenseCreate],
    source: str = "voice",
    is_demo: bool = False,
) -> list[Expense]:
    rows = [record_expense(session, entry, source, is_demo, commit=False) for entry in entries]
    if not rows:
        raise BusinessError("No expenses were found in the command")
    try:
        session.commit()
    except Exception:
        session.rollback()
        raise
    for row in rows:
        session.refresh(row)
    return rows


def delete_expense(session: Session, expense_id: int) -> None:
    expense = session.get(Expense, expense_id)
    if expense is None:
        raise NotFoundError("Expense not found")
    session.delete(expense)
    session.commit()


def entries_in_range(
    session: Session, model, date_field, start: date, end: date
) -> Iterable:
    return session.exec(
        select(model).where(date_field >= start, date_field <= end)
    ).all()
