"""Voice command orchestration.

Clear commands are saved automatically (no confirmation step):
    parse -> validate -> database transaction -> spoken confirmation.

Queries and reports read the real database.  Destructive operations are not
exposed through voice; the manual UI asks for confirmation before deleting.
"""

from __future__ import annotations

import logging
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from sqlmodel import Session, col, select

from ..models import CreditTransaction, Customer, Expense, Product, Sale, VoiceCommandLog, local_now
from ..schemas import (
    ExpenseCreate,
    SaleCreate,
    SaleItemCreate,
    SalePaymentCreate,
)
from ..services.ledger import (
    BusinessError,
    add_stock,
    balances_by_customer,
    create_product,
    ensure_customer,
    get_product,
    record_expenses_bulk,
    record_repayment_payments,
    record_sale,
    sale_out,
)
from ..services.money import line_total_paise, rupees, stock_value_paise, to_paise
from ..services.reports import (
    format_day,
    period_range,
    range_label,
    report_narrative,
    summary_for_range,
    week_bounds,
)
from .parser import ParseResult, parse_command
from .replies import (
    clarification_text,
    duplicate_text,
    failure_text,
    period_label,
    query_customer_sales_text,
    query_due_text,
    query_due_unknown_text,
    query_expense_text,
    query_inventory_text,
    query_pending_customers_text,
    query_profit_text,
    query_sales_text,
    query_top_products_text,
    success_expenses_text,
    success_repayment_text,
    success_sale_text,
    success_stock_text,
)

logger = logging.getLogger("dukaanmitra.voice")

DUPLICATE_WINDOW_SECONDS = 10


def _product_dicts(session: Session) -> list[dict]:
    return [
        {
            "id": p.id,
            "name": p.name,
            "unit": p.unit,
            "selling_price_paise": p.selling_price_paise,
        }
        for p in session.exec(select(Product)).all()
    ]


def _customer_dicts(session: Session) -> list[dict]:
    return [{"id": c.id, "name": c.name} for c in session.exec(select(Customer)).all()]


def _display_entities(parsed: ParseResult) -> dict:
    entities = parsed.entities
    return {
        "intent": parsed.intent,
        "amount": entities.get("amount"),
        "customer_id": entities.get("customer_id"),
        "customer_name": entities.get("customer_name"),
        "new_customer": bool(entities.get("new_customer")),
        "product_id": entities.get("product_id"),
        "product_name": entities.get("product_name"),
        "new_product": bool(entities.get("new_product")),
        "quantity": entities.get("quantity"),
        "unit": entities.get("unit"),
        "items": entities.get("items") or [],
        "expenses": entities.get("expenses") or [],
        "payments": entities.get("payments") or [],
        "payment_status": entities.get("payment_status"),
        "payment_method": entities.get("payment_method"),
        "category": entities.get("category"),
        "categories": entities.get("categories") or [],
        "purchase_price": entities.get("purchase_price"),
        "selling_price": entities.get("selling_price"),
        "period": entities.get("period"),
        "report_kind": entities.get("report_kind"),
        "date": entities.get("date"),
        "total": entities.get("total"),
    }


def _write_log(
    session: Session,
    transcript: str,
    language: str,
    parsed: ParseResult,
    status: str,
    message: str,
    understood: bool,
    auto_saved: bool = False,
    entity_type: str | None = None,
    entity_id: int | None = None,
) -> VoiceCommandLog:
    log = VoiceCommandLog(
        transcript=transcript[:2000],
        language=language,
        intent=parsed.intent,
        confidence=parsed.confidence,
        status=status,
        understood=understood,
        auto_saved=auto_saved,
        entity_type=entity_type,
        entity_id=entity_id,
        response_text=message[:1000],
    )
    session.add(log)
    session.commit()
    session.refresh(log)
    return log


def _response(
    *,
    parsed: ParseResult,
    message: str,
    log: VoiceCommandLog,
    executed: bool = False,
    duplicate: bool = False,
    details: dict | None = None,
    error: str | None = None,
) -> dict:
    spoken = " ".join(message.split())
    return {
        "understood": parsed.understood,
        "intent": parsed.intent,
        "confidence": round(parsed.confidence, 2),
        "needs_confirmation": False,
        "executed": executed,
        "auto_saved": executed,
        "duplicate": duplicate,
        "message": message,
        "spoken": spoken,
        "clarification": message if not parsed.understood else None,
        "missing": list(parsed.missing),
        "entities": _display_entities(parsed),
        "details": details or {},
        "log_id": log.id,
        "error": error,
    }


def _recent_duplicate(session: Session, transcript: str) -> bool:
    recent = session.exec(
        select(VoiceCommandLog)
        .where(VoiceCommandLog.transcript == transcript, VoiceCommandLog.status == "executed")
        .order_by(VoiceCommandLog.id.desc())
        .limit(1)
    ).first()
    if recent is None:
        return False
    delta = (local_now() - recent.created_at).total_seconds()
    return 0 <= delta <= DUPLICATE_WINDOW_SECONDS


# --------------------------------------------------------------------------- #
# Query helpers
# --------------------------------------------------------------------------- #

def _range_for(period: str, reference: date) -> tuple[date, date]:
    window = period_range(period, reference)
    if window is None:
        return date(1970, 1, 1), reference
    return window


def _label_for(period: str, lang: str, start: date, end: date) -> str:
    return period_label(period, lang)


def _customer_sales(session: Session, customer_id: int, start: date, end: date) -> dict:
    sales = session.exec(
        select(Sale).where(
            Sale.customer_id == customer_id,
            Sale.sale_date >= start,
            Sale.sale_date <= end,
            Sale.status == "completed",
        )
    ).all()
    return {
        "total_paise": sum(s.subtotal_paise for s in sales),
        "count": len(sales),
        "credit_paise": sum(s.credit_paise for s in sales),
    }


def _expense_total(session: Session, start: date, end: date, category: str | None) -> dict:
    statement = select(Expense).where(
        Expense.expense_date >= start, Expense.expense_date <= end
    )
    if category:
        statement = statement.where(Expense.category == category)
    rows = session.exec(statement).all()
    return {"total_paise": sum(r.amount_paise for r in rows), "count": len(rows)}


def _pending_customers(session: Session) -> tuple[list[dict], int]:
    balances = balances_by_customer(session)
    customers = {c.id: c for c in session.exec(select(Customer)).all()}
    rows = [
        {
            "name": customers[cid].name if cid in customers else "Customer",
            "balance_paise": balance,
        }
        for cid, balance in balances.items()
        if balance > 0
    ]
    rows.sort(key=lambda row: row["balance_paise"], reverse=True)
    total = sum(row["balance_paise"] for row in rows)
    return rows, total


def _inventory_payload(session: Session, product_id: int | None) -> dict:
    products = list(session.exec(select(Product)).all())
    if product_id:
        product = next((p for p in products if p.id == product_id), None)
        if product is None:
            raise BusinessError("Product not found")
        return {
            "product_name": product.name,
            "stock_qty": round(product.stock_qty, 3),
            "unit": product.unit,
            "stock_value": rupees(
                stock_value_paise(product.stock_qty, product.purchase_price_paise)
            ),
        }
    return {
        "inventory_items": len(products),
        "inventory_value": rupees(
            sum(stock_value_paise(p.stock_qty, p.purchase_price_paise) for p in products)
        ),
        "low_stock_count": sum(1 for p in products if p.stock_qty <= p.low_stock_threshold),
    }


def _build_report(session: Session, parsed: ParseResult, lang: str) -> dict:
    period = parsed.entities.get("period") or "today"
    kind = parsed.entities.get("report_kind") or "daily"
    reference = date.fromisoformat(parsed.entities.get("date") or date.today().isoformat())
    if period == "last_week":
        kind = "weekly"
        start, end = week_bounds(reference - timedelta(days=7))
        label = range_label(start, end, lang, "weekly")
    elif period == "week" or kind == "weekly":
        kind = "weekly"
        start, end = week_bounds(reference)
        label = range_label(start, end, lang, "weekly")
    elif period == "last_month":
        kind = "monthly"
        first = date(reference.year, reference.month, 1)
        previous = first - timedelta(days=1)
        start = previous.replace(day=1)
        end = previous
        label = range_label(start, end, lang, "monthly")
    elif period == "month" or kind == "monthly":
        kind = "monthly"
        start = reference.replace(day=1)
        end = date(reference.year, reference.month, monthrange(reference.year, reference.month)[1])
        label = range_label(start, end, lang, "monthly")
    else:
        kind = "daily"
        start = end = reference
        label = format_day(reference, lang)
    summary = summary_for_range(session, start, end)
    narrative = report_narrative(summary, start, end, lang, "", kind)
    return {
        "kind": kind,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "label": label,
        "summary": summary,
        "narrative": narrative,
    }


# --------------------------------------------------------------------------- #
# Command handler
# --------------------------------------------------------------------------- #

def handle_voice_command(
    session: Session, transcript: str, language: str, confirm: bool = False
) -> dict:
    lang = language if language in ("mr", "hi", "en") else "mr"
    parsed = parse_command(transcript, _product_dicts(session), _customer_dicts(session))
    entities = parsed.entities

    # ------------------------------------------------------------- read-only
    if parsed.intent in (
        "query_sales",
        "query_customer_sales",
        "query_due",
        "query_expense",
        "query_profit",
        "query_top_products",
        "query_pending_customers",
        "query_inventory",
        "report",
    ):
        if not parsed.understood:
            message = clarification_text(parsed.intent, parsed.missing, lang, entities)
            log = _write_log(session, transcript, lang, parsed, "clarification", message, False)
            return _response(parsed=parsed, message=message, log=log)

        reference = date.fromisoformat(entities.get("date") or date.today().isoformat())
        period = entities.get("period") or "today"
        start, end = _range_for(period, reference)
        label = _label_for(period, lang, start, end)
        details: dict = {}

        if parsed.intent == "query_sales":
            summary = summary_for_range(session, start, end)
            message = query_sales_text(
                lang, summary["sales_total"], summary["sales_count"], label, period
            )
            details = {"summary": summary, "period": period}

        elif parsed.intent == "query_customer_sales":
            customer = session.get(Customer, entities.get("customer_id"))
            if customer is None:
                message = clarification_text(parsed.intent, ["customer"], lang, entities)
                log = _write_log(session, transcript, lang, parsed, "clarification", message, False)
                return _response(parsed=parsed, message=message, log=log)
            result = _customer_sales(session, customer.id, start, end)
            message = query_customer_sales_text(
                lang, customer.name, rupees(result["total_paise"]), result["count"], label
            )
            details = {
                "customer_id": customer.id,
                "customer_name": customer.name,
                "total": rupees(result["total_paise"]),
                "credit": rupees(result["credit_paise"]),
                "count": result["count"],
                "period": period,
            }

        elif parsed.intent == "query_due":
            balances = balances_by_customer(session)
            customer_id = entities.get("customer_id")
            if customer_id:
                customer = session.get(Customer, customer_id)
                balance = balances.get(customer_id, 0)
                message = query_due_text(
                    lang, customer.name if customer else None, rupees(balance), 0, 0
                )
                details = {
                    "customer_id": customer_id,
                    "customer_name": customer.name if customer else None,
                    "balance": rupees(balance),
                }
            elif entities.get("customer_name") and not entities.get("customer_known", True):
                message = query_due_unknown_text(lang, entities["customer_name"])
                details = {
                    "customer_name": entities["customer_name"],
                    "balance": 0,
                    "matched": False,
                }
            else:
                total_paise = sum(max(0, b) for b in balances.values())
                count = sum(1 for b in balances.values() if b > 0)
                message = query_due_text(lang, None, 0, rupees(total_paise), count)
                details = {
                    "outstanding_total": rupees(total_paise),
                    "customers_with_dues": count,
                }

        elif parsed.intent == "query_expense":
            category = entities.get("category")
            result = _expense_total(session, start, end, category)
            message = query_expense_text(
                lang, category, rupees(result["total_paise"]), result["count"], label
            )
            details = {
                "category": category,
                "total": rupees(result["total_paise"]),
                "count": result["count"],
                "period": period,
            }

        elif parsed.intent == "query_profit":
            summary = summary_for_range(session, start, end)
            message = query_profit_text(lang, summary, label)
            details = {"summary": summary, "period": period}

        elif parsed.intent == "query_top_products":
            summary = summary_for_range(session, start, end)
            message = query_top_products_text(lang, summary["top_products"], label)
            details = {"top_products": summary["top_products"], "period": period}

        elif parsed.intent == "query_pending_customers":
            rows, total_paise = _pending_customers(session)
            message = query_pending_customers_text(
                lang,
                [{**row, "balance": rupees(row["balance_paise"])} for row in rows],
                rupees(total_paise),
            )
            details = {
                "customers": [
                    {"name": row["name"], "balance": rupees(row["balance_paise"])}
                    for row in rows
                ],
                "outstanding_total": rupees(total_paise),
            }

        elif parsed.intent == "query_inventory":
            payload = _inventory_payload(session, entities.get("product_id"))
            message = query_inventory_text(lang, payload)
            details = payload

        else:  # report
            report = _build_report(session, parsed, lang)
            message = report["narrative"]
            details = report

        log = _write_log(session, transcript, lang, parsed, "answered", message, True)
        return _response(parsed=parsed, message=message, log=log, details=details)

    # ---------------------------------------------------------- write intents
    if not parsed.understood:
        message = clarification_text(parsed.intent, parsed.missing, lang, entities)
        log = _write_log(session, transcript, lang, parsed, "clarification", message, False)
        return _response(parsed=parsed, message=message, log=log)

    if _recent_duplicate(session, transcript):
        message = duplicate_text(lang)
        log = _write_log(session, transcript, lang, parsed, "duplicate", message, True)
        return _response(parsed=parsed, message=message, log=log, duplicate=True)

    day = date.fromisoformat(entities.get("date") or date.today().isoformat())
    day_label = format_day(day, lang)
    is_today = day == date.today()
    note = f"Voice: {transcript}"[:300]
    entity_type: str | None = None
    entity_id: int | None = None

    try:
        if parsed.intent == "sale":
            customer = None
            created_customer = False
            if entities.get("customer_id"):
                customer = session.get(Customer, entities["customer_id"])
            elif entities.get("customer_name"):
                customer, created_customer = ensure_customer(
                    session, entities["customer_name"]
                )

            items_payload = [
                SaleItemCreate(
                    product_id=item["product_id"],
                    quantity=item["quantity"],
                    unit_price=Decimal(str(item["unit_price"]))
                    if item.get("unit_price") is not None
                    else None,
                )
                for item in entities.get("items") or []
            ]
            payments_payload = [
                SalePaymentCreate(
                    method=payment.get("method") or "unspecified",
                    amount=Decimal(str(payment["amount"])),
                )
                for payment in entities.get("payments") or []
                if payment.get("amount")
            ]
            amount_paid = entities.get("amount_paid")
            status = entities.get("payment_status")
            payload = SaleCreate(
                sale_date=day,
                customer_id=customer.id if customer else None,
                items=items_payload,
                total_amount=(
                    Decimal(str(entities["total"]))
                    if not items_payload and entities.get("total") is not None
                    else None
                ),
                payments=payments_payload,
                amount_paid=(
                    Decimal(str(amount_paid))
                    if amount_paid is not None and not payments_payload
                    else None
                ),
                payment_status=status if status in ("paid", "partial", "unpaid") else None,
                payment_method=entities.get("payment_method") or "unspecified",
                note=note,
            )
            sale = record_sale(session, payload, source="voice")
            sale_data = sale_out(session, sale)
            day_summary = summary_for_range(session, sale.sale_date, sale.sale_date)
            balance = 0
            if customer is not None:
                balance = balances_by_customer(session).get(customer.id, 0)
            message = success_sale_text(
                lang,
                {
                    "total": sale_data["total_amount"],
                    "amount_paid": sale_data["amount_paid"],
                    "credit": sale_data["credit_amount"],
                    "payment_status": sale_data["payment_status"],
                    "payment_method": sale_data["payment_method"],
                    "customer_name": sale_data["customer_name"],
                    "items": sale_data["items"],
                    "balance": rupees(balance),
                    "total_day_sales": day_summary["sales_total"],
                    "is_today": is_today,
                    "day_label": day_label,
                },
            )
            entity_type, entity_id = "sale", sale.id
            details = {
                "sale": sale_data,
                "sale_id": sale.id,
                "customer_id": customer.id if customer else None,
                "customer_name": customer.name if customer else None,
                "created_customer": created_customer,
                "balance": rupees(balance),
                "day_sales_total": day_summary["sales_total"],
            }

        elif parsed.intent == "expense":
            entries = [
                ExpenseCreate(
                    category=entry["category"],
                    amount=Decimal(str(entry["amount"])),
                    expense_date=day,
                    description=note,
                )
                for entry in entities.get("expenses") or []
            ]
            expenses = record_expenses_bulk(session, entries, source="voice")
            day_summary = summary_for_range(session, day, day)
            message = success_expenses_text(
                lang,
                {
                    "expenses": [
                        {"category": e.category, "amount": rupees(e.amount_paise)}
                        for e in expenses
                    ],
                    "total": rupees(sum(e.amount_paise for e in expenses)),
                    "day_total": day_summary["expenses_total"],
                    "is_today": is_today,
                    "day_label": day_label,
                },
            )
            entity_type, entity_id = "expense", expenses[0].id
            details = {
                "expense_ids": [e.id for e in expenses],
                "expenses": [
                    {
                        "id": e.id,
                        "category": e.category,
                        "amount": rupees(e.amount_paise),
                    }
                    for e in expenses
                ],
                "day_expenses_total": day_summary["expenses_total"],
            }

        elif parsed.intent == "stock_in":
            quantity = float(entities.get("quantity") or 0)
            purchase_price = entities.get("purchase_price")
            selling_price = entities.get("selling_price")
            stated_value = entities.get("stock_value")
            created = False

            product: Product | None = None
            if entities.get("product_id"):
                product = get_product(session, entities["product_id"])
            elif entities.get("product_name"):
                lowered = str(entities["product_name"]).strip().lower()
                product = next(
                    (
                        p
                        for p in session.exec(select(Product)).all()
                        if p.name.strip().lower() == lowered
                    ),
                    None,
                )

            purchase_paise = to_paise(purchase_price) if purchase_price is not None else None
            selling_paise = to_paise(selling_price) if selling_price is not None else None
            stated_value_paise = to_paise(stated_value) if stated_value is not None else None

            if product is None:
                if not entities.get("new_product"):
                    raise BusinessError(
                        "That product is not in inventory. Say 'new' to create it, or add it in Inventory first."
                    )
                if stated_value_paise and purchase_paise is None and quantity:
                    purchase_paise = int(round(stated_value_paise / quantity))
                if (
                    stated_value_paise
                    and purchase_paise is not None
                    and quantity
                    and abs(line_total_paise(purchase_paise, quantity) - stated_value_paise) > 100
                ):
                    raise BusinessError(
                        "The stated stock value does not match purchase price × quantity."
                    )
                product = create_product(
                    session,
                    name=str(entities["product_name"]),
                    unit=str(entities.get("unit") or "pcs"),
                    category="General",
                    purchase_price_paise=purchase_paise or 0,
                    selling_price_paise=selling_paise or 0,
                    stock_qty=quantity,
                    low_stock_threshold=5,
                    source="voice",
                    note=note,
                )
                session.commit()
                session.refresh(product)
                created = True
                updated = None
            else:
                updated = add_stock(
                    session,
                    product.id,
                    quantity,
                    kind="purchase",
                    note=note,
                    purchase_price_paise=purchase_paise,
                    selling_price_paise=selling_paise,
                    total_cost_paise=stated_value_paise,
                    source="voice",
                )
                session.refresh(product)

            inventory_value = stock_value_paise(
                product.stock_qty, product.purchase_price_paise
            )
            message = success_stock_text(
                lang,
                {
                    "product_name": product.name,
                    "quantity": quantity,
                    "unit": product.unit,
                    "stock_qty": product.stock_qty,
                    "purchase_price": rupees(product.purchase_price_paise),
                    "selling_price": rupees(product.selling_price_paise),
                    "inventory_value": rupees(inventory_value),
                    "created": created,
                },
            )
            entity_type, entity_id = "product", product.id
            details = {
                "product_id": product.id,
                "product_name": product.name,
                "stock_qty": round(product.stock_qty, 3),
                "unit": product.unit,
                "purchase_price": rupees(product.purchase_price_paise),
                "selling_price": rupees(product.selling_price_paise),
                "inventory_value": rupees(inventory_value),
                "created": created,
                "product": updated,
            }

        elif parsed.intent == "repayment":
            customer = None
            created_customer = False
            if entities.get("customer_id"):
                customer = session.get(Customer, entities["customer_id"])
            elif entities.get("customer_name"):
                customer, created_customer = ensure_customer(
                    session, entities["customer_name"]
                )
            if customer is None:
                raise BusinessError("Customer name is missing")

            payment_rows = [
                (payment.get("method") or "unspecified", to_paise(payment["amount"]))
                for payment in entities.get("payments") or []
                if payment.get("amount")
            ]
            if not payment_rows:
                payment_rows = [
                    (
                        entities.get("payment_method") or "unspecified",
                        to_paise(entities.get("amount") or 0),
                    )
                ]
            result = record_repayment_payments(
                session, customer.id, payment_rows, day, note, source="voice"
            )
            message = success_repayment_text(
                lang,
                {
                    "customer_name": customer.name,
                    "amount": result["total"],
                    "balance": result["customer"]["balance"],
                },
            )
            entity_type, entity_id = "credit", customer.id
            details = {
                "customer_id": customer.id,
                "customer_name": customer.name,
                "amount": result["total"],
                "balance": result["customer"]["balance"],
                "entries": result["entries"],
                "created_customer": created_customer,
            }
        else:
            raise BusinessError("Unsupported command")

    except BusinessError as exc:
        session.rollback()
        message = failure_text(lang, str(exc))
        log = _write_log(session, transcript, lang, parsed, "failed", message, True)
        return _response(parsed=parsed, message=message, log=log, error=str(exc))
    except Exception:  # pragma: no cover - unexpected errors are logged, not hidden
        session.rollback()
        logger.exception("Voice command failed: %s", transcript)
        message = failure_text(lang, "unexpected error")
        log = _write_log(session, transcript, lang, parsed, "failed", message, True)
        return _response(parsed=parsed, message=message, log=log, error="unexpected")

    log = _write_log(
        session,
        transcript,
        lang,
        parsed,
        "executed",
        message,
        True,
        auto_saved=True,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    return _response(
        parsed=parsed, message=message, log=log, executed=True, details=details
    )
