"""Read-side calculations: daily/weekly/monthly summaries and narratives.

Revenue, cash collected, credit sales, cost of goods sold, gross profit,
operating expenses and net operating result are separate numbers.  Profit is
labelled exact / estimated / unavailable and is never presented as revenue.
All money arithmetic uses integer paise.
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta

from sqlmodel import Session, select

from ..models import (
    CreditTransaction,
    Expense,
    Product,
    Sale,
    SaleItem,
    SalePayment,
)
from .ledger import balances_by_customer, product_out
from .money import line_total_paise, qty, rupees, stock_value_paise, to_paise

MONTHS = {
    "en": [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ],
    "hi": [
        "जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून",
        "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर",
    ],
    "mr": [
        "जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून",
        "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर",
    ],
}

DEVANAGARI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


def localize_digits(text: str, lang: str) -> str:
    return text.translate(DEVANAGARI_DIGITS) if lang in ("mr", "hi") else text


def format_day(value: date, lang: str = "en") -> str:
    month = MONTHS.get(lang, MONTHS["en"])[value.month - 1]
    return localize_digits(f"{value.day} {month} {value.year}", lang)


def amount_text(paise: int, lang: str = "en") -> str:
    from .money import inr_paise

    plain = inr_paise(paise, symbol=False)
    if lang == "en":
        return f"₹{plain}"
    return f"{localize_digits(plain, lang)} रुपये"


# --------------------------------------------------------------------------- #
# Period helpers
# --------------------------------------------------------------------------- #

def week_bounds(day: date) -> tuple[date, date]:
    """Monday to Sunday containing the given day."""
    start = day - timedelta(days=day.weekday())
    return start, start + timedelta(days=6)


def month_bounds(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, monthrange(year, month)[1])


def period_range(period: str, today: date | None = None) -> tuple[date, date] | None:
    today = today or date.today()
    if period == "today":
        return today, today
    if period == "yesterday":
        day = today - timedelta(days=1)
        return day, day
    if period == "week":
        return week_bounds(today)
    if period == "last_week":
        start, end = week_bounds(today)
        return start - timedelta(days=7), end - timedelta(days=7)
    if period == "month":
        return month_bounds(today.year, today.month)
    if period == "last_month":
        first = date(today.year, today.month, 1) - timedelta(days=1)
        return month_bounds(first.year, first.month)
    return None


def range_label(start: date, end: date, lang: str = "en", kind: str = "range") -> str:
    if kind == "monthly" and start.day == 1:
        month = MONTHS.get(lang, MONTHS["en"])[start.month - 1]
        return localize_digits(f"{month} {start.year}", lang)
    if kind == "weekly":
        if start.month == end.month:
            return localize_digits(f"{start.day}–{end.day} ", lang) + (
                f"{MONTHS.get(lang, MONTHS['en'])[start.month - 1]} {start.year}"
            )
        return f"{format_day(start, lang)} – {format_day(end, lang)}"
    if start == end:
        return format_day(start, lang)
    return f"{format_day(start, lang)} – {format_day(end, lang)}"


# --------------------------------------------------------------------------- #
# Summary
# --------------------------------------------------------------------------- #

def _completed_sales(session: Session, start: date, end: date) -> list[Sale]:
    return list(
        session.exec(
            select(Sale).where(
                Sale.sale_date >= start,
                Sale.sale_date <= end,
                Sale.status == "completed",
            )
        ).all()
    )


def summary_for_range(session: Session, start: date, end: date) -> dict:
    sales = _completed_sales(session, start, end)
    sale_ids = [s.id for s in sales if s.id is not None]
    items: list[SaleItem] = []
    payments: list[SalePayment] = []
    if sale_ids:
        items = list(
            session.exec(select(SaleItem).where(SaleItem.sale_id.in_(sale_ids))).all()
        )
        payments = list(
            session.exec(select(SalePayment).where(SalePayment.sale_id.in_(sale_ids))).all()
        )

    sales_paise = sum(s.subtotal_paise for s in sales)
    collected_paise = sum(s.amount_paid_paise for s in sales)
    credit_sales_paise = sum(s.credit_paise for s in sales)
    cogs_paise = sum(
        line_total_paise(item.unit_cost_paise, item.quantity) for item in items
    )
    missing_items = any(s.item_count == 0 for s in sales)
    missing_cost = any(item.unit_cost_paise <= 0 for item in items)

    if sales_paise <= 0:
        gross_profit_paise: int | None = 0
        profit_basis = "exact"
    elif cogs_paise <= 0:
        gross_profit_paise = None
        profit_basis = "unavailable"
    else:
        gross_profit_paise = sales_paise - cogs_paise
        profit_basis = "estimated" if (missing_items or missing_cost) else "exact"

    expenses = list(
        session.exec(
            select(Expense).where(
                Expense.expense_date >= start, Expense.expense_date <= end
            )
        ).all()
    )
    expenses_paise = sum(e.amount_paise for e in expenses)

    credit_rows = list(
        session.exec(
            select(CreditTransaction).where(
                CreditTransaction.occurred_on >= start,
                CreditTransaction.occurred_on <= end,
            )
        ).all()
    )
    credit_given_paise = sum(c.amount_paise for c in credit_rows if c.kind == "credit")
    repayments_paise = sum(c.amount_paise for c in credit_rows if c.kind == "repayment")

    balances = balances_by_customer(session)
    outstanding_paise = sum(max(0, b) for b in balances.values())
    customers_with_dues = sum(1 for b in balances.values() if b > 0)

    net_paise = (
        gross_profit_paise - expenses_paise if gross_profit_paise is not None else None
    )

    cash_paise = sum(p.amount_paise for p in payments if p.method == "cash")
    digital_paise = collected_paise - cash_paise
    payment_methods: dict[str, int] = {}
    for payment in payments:
        payment_methods[payment.method] = payment_methods.get(payment.method, 0) + payment.amount_paise

    by_product: dict[tuple[str, str], dict] = {}
    for item in items:
        key = (item.product_name, item.unit)
        entry = by_product.setdefault(
            key,
            {
                "product_name": item.product_name,
                "unit": item.unit,
                "quantity": 0.0,
                "revenue_paise": 0,
            },
        )
        entry["quantity"] = qty(entry["quantity"] + item.quantity)
        entry["revenue_paise"] += item.line_total_paise
    sales_by_product = sorted(
        by_product.values(), key=lambda row: row["revenue_paise"], reverse=True
    )
    for row in sales_by_product:
        row["revenue"] = rupees(row.pop("revenue_paise"))

    by_category: dict[str, int] = {}
    for expense in expenses:
        by_category[expense.category] = by_category.get(expense.category, 0) + expense.amount_paise
    expenses_by_category = [
        {
            "category": name,
            "total": rupees(total),
            "share": round(total / expenses_paise * 100, 1) if expenses_paise else 0.0,
        }
        for name, total in sorted(by_category.items(), key=lambda kv: kv[1], reverse=True)
    ]

    products = list(session.exec(select(Product)).all())
    low_stock = [p for p in products if p.stock_qty <= p.low_stock_threshold]
    inventory_value_paise = sum(
        stock_value_paise(p.stock_qty, p.purchase_price_paise) for p in products
    )

    return {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "sales_total": rupees(sales_paise),
        "sales_count": len(sales),
        "collected_total": rupees(collected_paise),
        "cash_received": rupees(cash_paise),
        "digital_received": rupees(digital_paise),
        "credit_sales": rupees(credit_sales_paise),
        "payments_by_method": [
            {"method": method, "total": rupees(total)}
            for method, total in sorted(payment_methods.items(), key=lambda kv: kv[1], reverse=True)
        ],
        "expenses_total": rupees(expenses_paise),
        "expenses_count": len(expenses),
        "cogs": rupees(cogs_paise),
        "gross_profit": rupees(gross_profit_paise) if gross_profit_paise is not None else None,
        "profit_basis": profit_basis,
        "profit_is_estimate": profit_basis != "exact",
        "profit_available": gross_profit_paise is not None,
        "net_profit": rupees(net_paise) if net_paise is not None else None,
        "net_result_label": (
            "unavailable"
            if net_paise is None
            else "estimated"
            if profit_basis != "exact"
            else "exact"
        ),
        "credit_given": rupees(credit_given_paise),
        "repayments": rupees(repayments_paise),
        "credit_entries": len(credit_rows),
        "outstanding_total": rupees(outstanding_paise),
        "customers_with_dues": customers_with_dues,
        "transaction_count": len(sales) + len(expenses) + len(credit_rows),
        "sales_by_product": sales_by_product,
        "top_products": sales_by_product[:5],
        "expenses_by_category": expenses_by_category,
        "top_expense_categories": expenses_by_category[:5],
        "inventory_items": len(products),
        "inventory_value": rupees(inventory_value_paise),
        "low_stock_count": len(low_stock),
        "low_stock": [
            product_out(p) for p in sorted(low_stock, key=lambda p: p.stock_qty)[:8]
        ],
    }


def summary_for_day(session: Session, day: date) -> dict:
    return summary_for_range(session, day, day)


def summary_for_week(session: Session, day: date) -> dict:
    start, end = week_bounds(day)
    return summary_for_range(session, start, end)


def summary_for_month(session: Session, year: int, month: int) -> dict:
    start, end = month_bounds(year, month)
    return summary_for_range(session, start, end)


# --------------------------------------------------------------------------- #
# Narrative text (Marathi / Hindi / English)
# --------------------------------------------------------------------------- #

def _profit_sentence(summary: dict, lang: str) -> str:
    basis = summary["profit_basis"]
    gross = amount_text(to_paise(summary["gross_profit"] or 0), lang)
    if basis == "unavailable":
        return {
            "mr": "खरेदी किंमत उपलब्ध नसल्याने एकूण नफा काढता येत नाही. इन्व्हेंटरीमध्ये खरेदी किंमत भरा.",
            "hi": "खरीद कीमत उपलब्ध न होने से कुल मुनाफ़ा नहीं निकाला जा सकता. इन्वेंटरी में खरीद कीमत भरें.",
            "en": "Gross profit is unavailable because purchase costs are missing. Add purchase prices in Inventory.",
        }[lang]
    if basis == "estimated":
        return {
            "mr": f"अंदाजे एकूण नफा: {gross} (उपलब्ध खरेदी किमतींवर आधारित).",
            "hi": f"अनुमानित कुल मुनाफ़ा: {gross} (उपलब्ध खरीद कीमतों पर आधारित).",
            "en": f"Estimated gross profit: {gross} (based on the purchase costs available).",
        }[lang]
    return {
        "mr": f"एकूण नफा: {gross}.",
        "hi": f"कुल मुनाफ़ा: {gross}.",
        "en": f"Gross profit: {gross}.",
    }[lang]


def report_narrative(
    summary: dict,
    start: date,
    end: date,
    lang: str = "en",
    shop_name: str = "",
    kind: str = "range",
) -> str:
    label = range_label(start, end, lang, kind)
    sales = amount_text(to_paise(summary["sales_total"]), lang)
    collected = amount_text(to_paise(summary["collected_total"]), lang)
    cash = amount_text(to_paise(summary["cash_received"]), lang)
    digital = amount_text(to_paise(summary["digital_received"]), lang)
    credit_sales = amount_text(to_paise(summary["credit_sales"]), lang)
    expenses = amount_text(to_paise(summary["expenses_total"]), lang)
    cogs = amount_text(to_paise(summary["cogs"]), lang)
    net = amount_text(to_paise(summary["net_profit"] or 0), lang)
    credit_given = amount_text(to_paise(summary["credit_given"]), lang)
    repayments = amount_text(to_paise(summary["repayments"]), lang)
    outstanding = amount_text(to_paise(summary["outstanding_total"]), lang)
    inventory = amount_text(to_paise(summary["inventory_value"]), lang)
    count = localize_digits(str(summary["sales_count"]), lang)
    customers = localize_digits(str(summary["customers_with_dues"]), lang)
    top = summary["top_products"][0] if summary["top_products"] else None

    lines: list[str] = []
    if lang == "mr":
        lines.append(f"{label} चा व्यवसाय अहवाल")
        lines.append(f"विक्री महसूल: {sales}, {count} विक्रीतून.")
        lines.append(f"विक्रीवर मिळाले: {collected} (रोख {cash}, डिजिटल {digital}). उधार विक्री: {credit_sales}.")
        lines.append(f"विकल्या मालाची खरेदी किंमत: {cogs}. {_profit_sentence(summary, lang)}")
        lines.append(f"दुकानाचा खर्च: {expenses}.")
        if summary["net_profit"] is not None:
            net_label = "अंदाजे निव्वळ ऑपरेटिंग निकाल" if summary["profit_basis"] != "exact" else "निव्वळ ऑपरेटिंग निकाल"
            lines.append(f"{net_label}: {net} (एकूण नफा − खर्च).")
        lines.append(f"उधार दिले: {credit_given}. वसुली: {repayments}. बाकी: {outstanding}, {customers} ग्राहकांकडून.")
        if top:
            lines.append(f"सर्वाधिक विकला: {top['product_name']} ({amount_text(to_paise(top['revenue']), lang)}, {qty(top['quantity'])} {top['unit']}).")
        lines.append(f"इन्व्हेंटरीची खरेदी किंमत: {inventory}.")
    elif lang == "hi":
        lines.append(f"{label} का व्यवसाय रिपोर्ट")
        lines.append(f"बिक्री राजस्व: {sales}, {count} बिक्री से.")
        lines.append(f"बिक्री पर प्राप्त: {collected} (नकद {cash}, डिजिटल {digital}). उधार बिक्री: {credit_sales}.")
        lines.append(f"बेचे गए माल की खरीद लागत: {cogs}. {_profit_sentence(summary, lang)}")
        lines.append(f"दुकान का खर्च: {expenses}.")
        if summary["net_profit"] is not None:
            net_label = "अनुमानित शुद्ध ऑपरेटिंग परिणाम" if summary["profit_basis"] != "exact" else "शुद्ध ऑपरेटिंग परिणाम"
            lines.append(f"{net_label}: {net} (कुल मुनाफ़ा − खर्च).")
        lines.append(f"उधार दिया: {credit_given}. वसूली: {repayments}. बकाया: {outstanding}, {customers} ग्राहकों से.")
        if top:
            lines.append(f"सबसे ज़्यादा बिका: {top['product_name']} ({amount_text(to_paise(top['revenue']), lang)}, {qty(top['quantity'])} {top['unit']}).")
        lines.append(f"इन्वेंटरी की खरीद लागत: {inventory}.")
    else:
        lines.append(f"Business report for {label}")
        lines.append(f"Sales revenue: {sales} from {count} sale(s).")
        lines.append(f"Collected on sales: {collected} (cash {cash}, digital {digital}). Credit sales: {credit_sales}.")
        lines.append(f"Cost of goods sold: {cogs}. {_profit_sentence(summary, lang)}")
        lines.append(f"Operating expenses: {expenses}.")
        if summary["net_profit"] is not None:
            net_label = "Estimated net operating result" if summary["profit_basis"] != "exact" else "Net operating result"
            lines.append(f"{net_label}: {net} (gross profit − expenses).")
        lines.append(f"Credit given: {credit_given}. Repayments: {repayments}. Outstanding: {outstanding} from {customers} customer(s).")
        if top:
            lines.append(f"Best seller: {top['product_name']} ({amount_text(to_paise(top['revenue']), lang)}, {qty(top['quantity'])} {top['unit']}).")
        lines.append(f"Inventory value at purchase cost: {inventory}.")

    if shop_name:
        lines.append(shop_name)
    return "\n".join(lines)


def daily_narrative(summary: dict, day: date, lang: str = "en", shop_name: str = "") -> str:
    return report_narrative(summary, day, day, lang, shop_name, "daily")
