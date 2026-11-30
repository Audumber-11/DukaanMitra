"""Decimal-safe money helpers.

Everything financial is calculated in **integer paise**.  Rupee values only
appear at the API / UI boundary, which keeps totals exact (no 0.1 + 0.2 drift).
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

HUNDRED = Decimal("100")


def to_paise(value: Any) -> int:
    """Convert a rupee amount (int/float/str/Decimal) to integer paise."""
    if value is None or value == "":
        return 0
    try:
        amount = Decimal(str(value)) * HUNDRED
    except Exception:
        return 0
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def from_paise(paise: Any) -> Decimal:
    """Exact decimal rupees from integer paise."""
    return (Decimal(int(paise or 0)) / HUNDRED).quantize(Decimal("0.01"))


def rupees(paise: Any) -> float:
    """JSON boundary conversion. All arithmetic must stay in paise."""
    return float(from_paise(paise))


def qty(value: Any) -> float:
    """Round a stock quantity to 3 decimals."""
    try:
        return round(float(value or 0) + 0.0, 3)
    except (TypeError, ValueError):
        return 0.0


def line_total_paise(unit_price_paise: int, quantity: Any) -> int:
    """quantity may be fractional (0.5 kg); round the resulting paise."""
    try:
        amount = Decimal(int(unit_price_paise)) * Decimal(str(quantity))
    except Exception:
        return 0
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def stock_value_paise(stock_qty: Any, unit_cost_paise: int) -> int:
    return line_total_paise(unit_cost_paise, stock_qty)


def fmt_qty(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return f"{int(round(value))}"
    return f"{value:.3f}".rstrip("0").rstrip(".")


def _group_indian(digits: str) -> str:
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def inr_paise(paise: Any, symbol: bool = True) -> str:
    """Format integer paise with Indian grouping, e.g. 12500000 -> ₹1,25,000."""
    value = int(paise or 0)
    negative = value < 0
    value = abs(value)
    whole, fraction = divmod(value, 100)
    text = _group_indian(str(whole))
    if fraction:
        text = f"{text}.{fraction:02d}"
    prefix = "-" if negative else ""
    return f"{prefix}{'₹' if symbol else ''}{text}"


def inr(value: Any, symbol: bool = True) -> str:
    """Backwards-compatible rupee formatter."""
    return inr_paise(to_paise(value), symbol=symbol)
