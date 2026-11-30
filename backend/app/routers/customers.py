"""Customers and udhaar ledger endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session, col, select

from ..database import get_session
from ..models import CreditTransaction, Customer, Sale
from ..schemas import CreditEntryCreate, CustomerCreate, CustomerUpdate
from ..services.ledger import (
    BusinessError,
    NotFoundError,
    add_credit_entry,
    balances_by_customer,
    credit_entry_out,
    customer_balance,
    customer_out,
    delete_credit_entry,
    get_customer,
)
from ..services.money import rupees

router = APIRouter(prefix="/api/customers", tags=["udhaar"])


@router.get("")
def list_customers(
    search: Optional[str] = None,
    only_with_dues: bool = False,
    session: Session = Depends(get_session),
) -> dict:
    statement = select(Customer).order_by(col(Customer.name))
    if search:
        statement = statement.where(col(Customer.name).ilike(f"%{search.strip()}%"))
    customers = list(session.exec(statement).all())
    balances = balances_by_customer(session)
    items = [customer_out(c, balances.get(c.id, 0)) for c in customers]
    if only_with_dues:
        items = [item for item in items if item["has_due"]]
    items.sort(key=lambda item: (-item["balance"], item["name"].lower()))
    return {
        "items": items,
        "count": len(items),
        "total_outstanding": rupees(sum(max(0, i) for i in balances.values())),
        "customers_with_dues": sum(1 for i in balances.values() if i > 0),
    }


@router.post("", status_code=201)
def create_customer(payload: CustomerCreate, session: Session = Depends(get_session)) -> dict:
    for existing in session.exec(select(Customer)).all():
        if existing.name.strip().lower() == payload.name.strip().lower():
            raise BusinessError(f"A customer named '{payload.name}' already exists")
    customer = Customer(name=payload.name, phone=payload.phone)
    session.add(customer)
    session.commit()
    session.refresh(customer)
    return customer_out(customer, 0)


@router.get("/{customer_id}")
def read_customer(customer_id: int, session: Session = Depends(get_session)) -> dict:
    customer = get_customer(session, customer_id)
    entries = session.exec(
        select(CreditTransaction)
        .where(CreditTransaction.customer_id == customer_id)
        .order_by(
            col(CreditTransaction.occurred_on).desc(),
            col(CreditTransaction.created_at).desc(),
            col(CreditTransaction.id).desc(),
        )
    ).all()
    balance = customer_balance(session, customer_id)
    data = customer_out(customer, balance)
    data["credit_total"] = rupees(
        sum(e.amount_paise for e in entries if e.kind == "credit")
    )
    data["repayment_total"] = rupees(
        sum(e.amount_paise for e in entries if e.kind == "repayment")
    )
    data["entries"] = [credit_entry_out(e) for e in entries]
    sales = session.exec(
        select(Sale)
        .where(Sale.customer_id == customer_id)
        .order_by(col(Sale.sale_date).desc(), col(Sale.id).desc())
        .limit(20)
    ).all()
    data["sales"] = [
        {
            "id": sale.id,
            "sale_date": sale.sale_date.isoformat(),
            "total_amount": rupees(sale.subtotal_paise),
            "payment_status": sale.payment_status,
            "credit_amount": rupees(sale.credit_paise),
            "status": sale.status,
        }
        for sale in sales
    ]
    return data


@router.patch("/{customer_id}")
def update_customer(
    customer_id: int, payload: CustomerUpdate, session: Session = Depends(get_session)
) -> dict:
    customer = get_customer(session, customer_id)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"]:
        for existing in session.exec(select(Customer)).all():
            if (
                existing.id != customer_id
                and existing.name.strip().lower() == updates["name"].strip().lower()
            ):
                raise BusinessError(f"A customer named '{updates['name']}' already exists")
    for key, value in updates.items():
        setattr(customer, key, value)
    session.add(customer)
    session.commit()
    session.refresh(customer)
    return customer_out(customer, customer_balance(session, customer_id))


@router.delete("/{customer_id}")
def remove_customer(customer_id: int, session: Session = Depends(get_session)) -> dict:
    get_customer(session, customer_id)
    entries = session.exec(
        select(CreditTransaction).where(CreditTransaction.customer_id == customer_id)
    ).all()
    if entries:
        raise BusinessError(
            "This customer has udhaar history. Keep the customer so the ledger stays accurate."
        )
    sales = session.exec(
        select(Sale).where(Sale.customer_id == customer_id).limit(1)
    ).first()
    if sales is not None:
        raise BusinessError(
            "This customer appears in past sales. Keep the customer so old sales stay accurate."
        )
    session.delete(get_customer(session, customer_id))
    session.commit()
    return {"deleted": True, "id": customer_id}


@router.post("/{customer_id}/entries", status_code=201)
def add_entry(
    customer_id: int, payload: CreditEntryCreate, session: Session = Depends(get_session)
) -> dict:
    get_customer(session, customer_id)
    return add_credit_entry(session, customer_id, payload)


@router.get("/{customer_id}/entries")
def list_entries(customer_id: int, session: Session = Depends(get_session)) -> dict:
    get_customer(session, customer_id)
    entries = session.exec(
        select(CreditTransaction)
        .where(CreditTransaction.customer_id == customer_id)
        .order_by(
            col(CreditTransaction.occurred_on).desc(),
            col(CreditTransaction.created_at).desc(),
            col(CreditTransaction.id).desc(),
        )
    ).all()
    return {
        "items": [credit_entry_out(e) for e in entries],
        "balance": rupees(customer_balance(session, customer_id)),
    }


@router.delete("/{customer_id}/entries/{entry_id}")
def remove_entry(
    customer_id: int, entry_id: int, session: Session = Depends(get_session)
) -> dict:
    get_customer(session, customer_id)
    entry = session.get(CreditTransaction, entry_id)
    if entry is None or entry.customer_id != customer_id:
        raise NotFoundError("Credit transaction not found")
    delete_credit_entry(session, entry_id)
    return {"deleted": True, "balance": rupees(customer_balance(session, customer_id))}
