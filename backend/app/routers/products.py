"""Product and inventory endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, col, select

from ..database import get_session
from ..models import Product, StockMovement
from ..schemas import ProductCreate, ProductUpdate, StockUpdate
from ..services.ledger import (
    BusinessError,
    add_stock,
    create_product,
    delete_product,
    get_product,
    product_out,
)
from ..services.money import to_paise

router = APIRouter(prefix="/api/products", tags=["inventory"])


def _find_by_name(session: Session, name: str, exclude_id: int | None = None) -> Product | None:
    lowered = name.strip().lower()
    for candidate in session.exec(select(Product)).all():
        if candidate.name.strip().lower() == lowered and candidate.id != exclude_id:
            return candidate
    return None


def _movement_out(movement: StockMovement, unit: str) -> dict:
    return {
        "id": movement.id,
        "kind": movement.kind,
        "quantity_delta": movement.quantity_delta,
        "unit": unit,
        "unit_cost": (
            round(movement.unit_cost_paise / 100, 2)
            if movement.unit_cost_paise is not None
            else None
        ),
        "total_cost": (
            round(movement.total_cost_paise / 100, 2)
            if movement.total_cost_paise is not None
            else None
        ),
        "source": movement.source,
        "note": movement.note,
        "sale_id": movement.sale_id,
        "created_at": movement.created_at.isoformat(),
    }


@router.get("")
def list_products(
    search: Optional[str] = None,
    category: Optional[str] = None,
    low_stock: bool = False,
    session: Session = Depends(get_session),
) -> dict:
    statement = select(Product).order_by(col(Product.name))
    if search:
        statement = statement.where(col(Product.name).ilike(f"%{search.strip()}%"))
    if category:
        statement = statement.where(Product.category == category)
    products = list(session.exec(statement).all())
    items = [product_out(p) for p in products]
    if low_stock:
        items = [item for item in items if item["is_low_stock"]]
    categories = sorted({p.category for p in session.exec(select(Product)).all() if p.category})
    return {
        "items": items,
        "count": len(items),
        "total_inventory_value": round(sum(item["stock_value"] for item in items), 2),
        "low_stock_count": sum(1 for item in items if item["is_low_stock"]),
        "categories": categories,
    }


@router.get("/categories")
def list_categories(session: Session = Depends(get_session)) -> dict:
    products = session.exec(select(Product)).all()
    return {"categories": sorted({p.category for p in products if p.category})}


@router.post("", status_code=201)
def create_new_product(payload: ProductCreate, session: Session = Depends(get_session)) -> dict:
    if _find_by_name(session, payload.name):
        raise BusinessError(f"A product named '{payload.name}' already exists")
    try:
        product = create_product(
            session,
            name=payload.name,
            category=payload.category,
            unit=payload.unit,
            purchase_price_paise=to_paise(payload.purchase_price),
            selling_price_paise=to_paise(payload.selling_price),
            stock_qty=payload.stock_qty,
            low_stock_threshold=payload.low_stock_threshold,
            source="manual",
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    session.refresh(product)
    return product_out(product)


@router.get("/{product_id}")
def read_product(product_id: int, session: Session = Depends(get_session)) -> dict:
    product = get_product(session, product_id)
    movements = session.exec(
        select(StockMovement)
        .where(StockMovement.product_id == product_id)
        .order_by(col(StockMovement.id).desc())
        .limit(50)
    ).all()
    data = product_out(product)
    data["movements"] = [_movement_out(m, product.unit) for m in movements]
    return data


@router.patch("/{product_id}")
def update_product(
    product_id: int, payload: ProductUpdate, session: Session = Depends(get_session)
) -> dict:
    product = get_product(session, product_id)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"]:
        if _find_by_name(session, updates["name"], exclude_id=product_id):
            raise BusinessError(f"A product named '{updates['name']}' already exists")
    for key, value in updates.items():
        if value is None:
            continue
        if key == "purchase_price":
            product.purchase_price_paise = to_paise(value)
        elif key == "selling_price":
            product.selling_price_paise = to_paise(value)
        else:
            setattr(product, key, value)
    session.add(product)
    session.commit()
    session.refresh(product)
    return product_out(product)


@router.delete("/{product_id}")
def remove_product(product_id: int, session: Session = Depends(get_session)) -> dict:
    product = get_product(session, product_id)
    name = product.name
    delete_product(session, product_id)
    return {"deleted": True, "id": product_id, "name": name}


@router.post("/{product_id}/stock")
def update_stock(
    product_id: int, payload: StockUpdate, session: Session = Depends(get_session)
) -> dict:
    product = get_product(session, product_id)
    if payload.kind == "purchase" and payload.quantity_delta < 0:
        raise BusinessError("To reduce stock, use an adjustment with a negative quantity")
    updated = add_stock(
        session,
        product.id,
        payload.quantity_delta,
        payload.kind,
        payload.note,
        purchase_price_paise=(
            to_paise(payload.purchase_price) if payload.purchase_price is not None else None
        ),
        selling_price_paise=(
            to_paise(payload.selling_price) if payload.selling_price is not None else None
        ),
        total_cost_paise=(
            to_paise(payload.total_cost) if payload.total_cost is not None else None
        ),
        source="manual",
    )
    return {"product": updated, "message": f"Stock updated for {product.name}"}


@router.get("/{product_id}/movements")
def list_movements(product_id: int, session: Session = Depends(get_session)) -> dict:
    product = get_product(session, product_id)
    movements = session.exec(
        select(StockMovement)
        .where(StockMovement.product_id == product_id)
        .order_by(col(StockMovement.id).desc())
        .limit(100)
    ).all()
    return {
        "product": product_out(product),
        "items": [_movement_out(m, product.unit) for m in movements],
    }
