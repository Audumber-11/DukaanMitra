"""Pydantic request models and validation helpers.

All rupee inputs are accepted as Decimals (JSON numbers are converted through
their decimal string), validated, then converted to integer paise by services.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Lang = Literal["mr", "hi", "en"]
PaymentMethod = Literal[
    "cash", "upi", "card", "digital", "other", "unspecified", "mixed", "credit"
]

MAX_RUPEES = Decimal("10000000")


def _clean_name(value: str) -> str:
    cleaned = " ".join(value.split()).strip()
    if not cleaned:
        raise ValueError("Name cannot be empty")
    if len(cleaned) > 120:
        raise ValueError("Name is too long (max 120 characters)")
    return cleaned


def _clean_optional(value: Optional[str], limit: int = 300) -> Optional[str]:
    if value is None:
        return None
    cleaned = " ".join(value.split()).strip()
    if not cleaned:
        return None
    if len(cleaned) > limit:
        raise ValueError(f"Text is too long (max {limit} characters)")
    return cleaned


class ProductCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="General", max_length=60)
    purchase_price: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_RUPEES)
    selling_price: Decimal = Field(default=Decimal("0"), ge=0, le=MAX_RUPEES)
    stock_qty: float = Field(default=0, ge=0, le=1_000_000)
    unit: str = Field(default="pcs", max_length=20)
    low_stock_threshold: float = Field(default=5, ge=0, le=1_000_000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("category", "unit")
    @classmethod
    def validate_label(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        return cleaned or "General"


class ProductUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Optional[str] = Field(default=None, max_length=120)
    category: Optional[str] = Field(default=None, max_length=60)
    purchase_price: Optional[Decimal] = Field(default=None, ge=0, le=MAX_RUPEES)
    selling_price: Optional[Decimal] = Field(default=None, ge=0, le=MAX_RUPEES)
    unit: Optional[str] = Field(default=None, max_length=20)
    low_stock_threshold: Optional[float] = Field(default=None, ge=0, le=1_000_000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        return _clean_name(value) if value is not None else None


class StockUpdate(BaseModel):
    quantity_delta: float = Field(ge=-1_000_000, le=1_000_000)
    kind: Literal["purchase", "adjustment"] = "purchase"
    note: Optional[str] = Field(default=None, max_length=300)
    purchase_price: Optional[Decimal] = Field(default=None, ge=0, le=MAX_RUPEES)
    selling_price: Optional[Decimal] = Field(default=None, ge=0, le=MAX_RUPEES)
    total_cost: Optional[Decimal] = Field(default=None, ge=0, le=MAX_RUPEES)

    @model_validator(mode="after")
    def not_zero(self) -> "StockUpdate":
        if self.quantity_delta == 0:
            raise ValueError("Quantity change cannot be zero")
        return self


class CustomerCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_name(value)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        digits = "".join(ch for ch in value if ch.isdigit() or ch == "+")
        if digits and len(digits.replace("+", "")) < 6:
            raise ValueError("Phone number looks too short")
        return digits or None


class CustomerUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: Optional[str] = Field(default=None, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: Optional[str]) -> Optional[str]:
        return _clean_name(value) if value is not None else None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        digits = "".join(ch for ch in value if ch.isdigit() or ch == "+")
        return digits or None


class CreditEntryCreate(BaseModel):
    kind: Literal["credit", "repayment"]
    amount: Decimal = Field(gt=0, le=MAX_RUPEES)
    occurred_on: Optional[date] = None
    method: Optional[PaymentMethod] = None
    note: Optional[str] = Field(default=None, max_length=300)

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class SaleItemCreate(BaseModel):
    product_id: int
    quantity: float = Field(gt=0, le=1_000_000)
    unit_price: Optional[Decimal] = Field(default=None, ge=0, le=MAX_RUPEES)


class SalePaymentCreate(BaseModel):
    method: PaymentMethod = "unspecified"
    amount: Decimal = Field(gt=0, le=MAX_RUPEES)


class SaleCreate(BaseModel):
    sale_date: Optional[date] = None
    customer_id: Optional[int] = None
    note: Optional[str] = Field(default=None, max_length=300)
    items: list[SaleItemCreate] = Field(default_factory=list)
    total_amount: Optional[Decimal] = Field(default=None, ge=0, le=MAX_RUPEES)
    amount_paid: Optional[Decimal] = Field(default=None, ge=0, le=MAX_RUPEES)
    payments: list[SalePaymentCreate] = Field(default_factory=list)
    payment_status: Optional[Literal["paid", "partial", "unpaid"]] = None
    payment_method: PaymentMethod = "unspecified"

    @field_validator("note")
    @classmethod
    def clean_note(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)

    @model_validator(mode="after")
    def validate_items_or_total(self) -> "SaleCreate":
        if not self.items and (self.total_amount is None or self.total_amount <= 0):
            raise ValueError("Add at least one product, or enter the total sale amount")
        if len(self.items) > 50:
            raise ValueError("A sale can contain at most 50 product lines")
        product_ids = [item.product_id for item in self.items]
        if len(set(product_ids)) != len(product_ids):
            raise ValueError("Each product can appear only once in a sale")
        if self.payments and self.amount_paid is not None:
            raise ValueError("Send either split payments or a paid amount, not both")
        return self


class ExpenseCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    category: str = Field(default="Other", max_length=60)
    amount: Decimal = Field(gt=0, le=MAX_RUPEES)
    expense_date: Optional[date] = None
    description: Optional[str] = Field(default=None, max_length=300)

    @field_validator("category")
    @classmethod
    def clean_category(cls, value: str) -> str:
        return " ".join(value.split()).strip() or "Other"

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: Optional[str]) -> Optional[str]:
        return _clean_optional(value)


class ShopSettingsUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    shop_name: Optional[str] = Field(default=None, max_length=120)
    owner_name: Optional[str] = Field(default=None, max_length=120)
    language: Optional[Lang] = None

    @field_validator("shop_name")
    @classmethod
    def clean_shop(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Shop name cannot be empty")
        return cleaned


class VoiceCommandRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=2000)
    language: Lang = "mr"
    confirm: bool = False
    use_demo_phrases: Optional[bool] = None

    @field_validator("transcript")
    @classmethod
    def clean_transcript(cls, value: str) -> str:
        cleaned = " ".join(value.split()).strip()
        if not cleaned:
            raise ValueError("Transcript cannot be empty")
        return cleaned
