"""Database models for DukaanMitra.

Money is stored as **integer paise** so no financial calculation ever uses
binary floating point.  API serializers convert paise to rupees only at the
JSON boundary.  Quantities remain REAL so kilograms, litres and packets can be
tracked with one column.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def local_now() -> datetime:
    """Timezone-aware UTC timestamp, used for audit columns and ordering."""
    return datetime.now(timezone.utc).replace(microsecond=0)


def today() -> date:
    return date.today()


class ShopProfile(SQLModel, table=True):
    __tablename__ = "shop_profile"

    id: Optional[int] = Field(default=1, primary_key=True)
    shop_name: str = Field(default="My Kirana Store", max_length=120)
    owner_name: str = Field(default="", max_length=120)
    language: str = Field(default="mr", max_length=5)
    created_at: datetime = Field(default_factory=local_now)


class Product(SQLModel, table=True):
    __tablename__ = "products"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, max_length=120)
    category: str = Field(default="General", max_length=60)
    purchase_price_paise: int = Field(default=0, ge=0)
    selling_price_paise: int = Field(default=0, ge=0)
    stock_qty: float = Field(default=0.0)
    unit: str = Field(default="pcs", max_length=20)
    low_stock_threshold: float = Field(default=5.0, ge=0)
    is_demo: bool = Field(default=False)
    created_at: datetime = Field(default_factory=local_now)
    updated_at: datetime = Field(default_factory=local_now)


class Customer(SQLModel, table=True):
    __tablename__ = "customers"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    is_demo: bool = Field(default=False)
    created_at: datetime = Field(default_factory=local_now)


class Sale(SQLModel, table=True):
    __tablename__ = "sales"

    id: Optional[int] = Field(default=None, primary_key=True)
    sale_date: date = Field(default_factory=today, index=True)
    customer_id: Optional[int] = Field(
        default=None, foreign_key="customers.id", index=True
    )
    customer_name: Optional[str] = Field(default=None, max_length=120)
    subtotal_paise: int = Field(default=0, ge=0)
    amount_paid_paise: int = Field(default=0, ge=0)
    credit_paise: int = Field(default=0, ge=0)
    payment_status: str = Field(default="paid", max_length=20)  # paid | partial | unpaid
    payment_method: str = Field(default="unspecified", max_length=20)
    item_count: int = Field(default=0, ge=0)
    note: Optional[str] = Field(default=None, max_length=300)
    source: str = Field(default="manual", max_length=20)  # manual | voice | demo
    status: str = Field(default="completed", max_length=20)  # completed | cancelled
    is_demo: bool = Field(default=False)
    created_at: datetime = Field(default_factory=local_now)
    cancelled_at: Optional[datetime] = Field(default=None)


class SaleItem(SQLModel, table=True):
    __tablename__ = "sale_items"

    id: Optional[int] = Field(default=None, primary_key=True)
    sale_id: int = Field(foreign_key="sales.id", index=True)
    product_id: Optional[int] = Field(default=None, index=True)
    product_name: str = Field(max_length=120)
    quantity: float = Field(ge=0)
    unit: str = Field(default="pcs", max_length=20)
    unit_price_paise: int = Field(ge=0)
    unit_cost_paise: int = Field(default=0, ge=0)
    line_total_paise: int = Field(ge=0)


class SalePayment(SQLModel, table=True):
    """A payment collected against a sale (supports split cash + UPI)."""

    __tablename__ = "sale_payments"

    id: Optional[int] = Field(default=None, primary_key=True)
    sale_id: int = Field(foreign_key="sales.id", index=True)
    method: str = Field(default="unspecified", max_length=20)
    amount_paise: int = Field(gt=0)
    created_at: datetime = Field(default_factory=local_now)


class CreditTransaction(SQLModel, table=True):
    __tablename__ = "credit_transactions"

    id: Optional[int] = Field(default=None, primary_key=True)
    customer_id: int = Field(foreign_key="customers.id", index=True)
    kind: str = Field(max_length=20)  # credit | repayment
    amount_paise: int = Field(gt=0)
    method: Optional[str] = Field(default=None, max_length=20)
    sale_id: Optional[int] = Field(default=None, foreign_key="sales.id", index=True)
    note: Optional[str] = Field(default=None, max_length=300)
    occurred_on: date = Field(default_factory=today, index=True)
    source: str = Field(default="manual", max_length=20)
    is_demo: bool = Field(default=False)
    created_at: datetime = Field(default_factory=local_now)


class Expense(SQLModel, table=True):
    __tablename__ = "expenses"

    id: Optional[int] = Field(default=None, primary_key=True)
    category: str = Field(default="Other", max_length=60)
    amount_paise: int = Field(gt=0)
    expense_date: date = Field(default_factory=today, index=True)
    description: Optional[str] = Field(default=None, max_length=300)
    source: str = Field(default="manual", max_length=20)
    is_demo: bool = Field(default=False)
    created_at: datetime = Field(default_factory=local_now)


class StockMovement(SQLModel, table=True):
    __tablename__ = "stock_movements"

    id: Optional[int] = Field(default=None, primary_key=True)
    product_id: int = Field(foreign_key="products.id", index=True)
    product_name: str = Field(max_length=120)
    kind: str = Field(max_length=24)  # purchase | adjustment | sale | sale_cancel | demo
    quantity_delta: float
    unit_cost_paise: Optional[int] = Field(default=None, ge=0)
    total_cost_paise: Optional[int] = Field(default=None, ge=0)
    source: str = Field(default="manual", max_length=20)
    note: Optional[str] = Field(default=None, max_length=300)
    sale_id: Optional[int] = Field(default=None, index=True)
    created_at: datetime = Field(default_factory=local_now)


class VoiceCommandLog(SQLModel, table=True):
    __tablename__ = "voice_command_logs"

    id: Optional[int] = Field(default=None, primary_key=True)
    transcript: str = Field(max_length=2000)
    language: str = Field(default="mr", max_length=5)
    intent: str = Field(default="unknown", max_length=32)
    confidence: float = Field(default=0.0)
    status: str = Field(default="parsed", max_length=20)
    understood: bool = Field(default=False)
    auto_saved: bool = Field(default=False)
    entity_type: Optional[str] = Field(default=None, max_length=24)
    entity_id: Optional[int] = Field(default=None)
    response_text: Optional[str] = Field(default=None, max_length=1000)
    created_at: datetime = Field(default_factory=local_now)
