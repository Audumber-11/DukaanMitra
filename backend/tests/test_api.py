"""API and voice-assistant tests for DukaanMitra.

Covers the eight required voice scenarios, automatic saving, multi-item bills,
payments/udhaar, stock purchases, expenses, reports, history and money safety.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.services.money import line_total_paise, to_paise
from tests.conftest import make_customer, make_product, voice

TODAY = date.today().isoformat()


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def add_product(
    client,
    name: str = "Rice",
    purchase: float = 100,
    selling: float = 150,
    stock: float = 20,
    unit: str = "kg",
) -> dict:
    return make_product(
        client,
        name=name,
        category="General",
        purchase_price=purchase,
        selling_price=selling,
        stock_qty=stock,
        unit=unit,
    )


def product(client, product_id: int) -> dict:
    response = client.get(f"/api/products/{product_id}")
    assert response.status_code == 200, response.text
    return response.json()


def customer(client, customer_id: int) -> dict:
    response = client.get(f"/api/customers/{customer_id}")
    assert response.status_code == 200, response.text
    return response.json()


def sales_today(client) -> dict:
    response = client.get(f"/api/sales?date={TODAY}")
    assert response.status_code == 200, response.text
    return response.json()


def credit_customer(client, customer_id: int, amount: float, kind: str = "credit") -> dict:
    response = client.post(
        f"/api/customers/{customer_id}/entries",
        json={"kind": kind, "amount": amount},
    )
    assert response.status_code == 201, response.text
    return response.json()


# --------------------------------------------------------------------------- #
# Core API
# --------------------------------------------------------------------------- #

def test_health_and_empty_start(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database"] == "ok"
    settings = client.get("/api/settings").json()
    assert settings["has_data"] is False
    assert settings["counts"]["products"] == 0


def test_decimal_safe_money_helpers():
    assert to_paise(0.1) + to_paise(0.2) == to_paise("0.3") == 30
    assert line_total_paise(to_paise("0.10"), 3) == 30
    assert line_total_paise(15500, 0.5) == 7750


def test_product_create_update_stock_and_value(client):
    item = add_product(client)
    assert item["purchase_price"] == 100
    assert item["stock_value"] == 2000
    response = client.post(
        f"/api/products/{item['id']}/stock",
        json={
            "quantity_delta": 5,
            "kind": "purchase",
            "purchase_price": 120,
            "selling_price": 180,
            "note": "New lot",
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()["product"]
    assert updated["stock_qty"] == 25
    assert updated["purchase_price"] == 120
    assert updated["selling_price"] == 180
    assert updated["stock_value"] == 3000
    movements = client.get(f"/api/products/{item['id']}/movements").json()
    assert len(movements["items"]) >= 2
    assert movements["items"][0]["total_cost"] == 600


def test_product_delete_blocked_when_used_in_sale(client):
    item = add_product(client)
    sale = client.post(
        "/api/sales",
        json={"items": [{"product_id": item["id"], "quantity": 1}]},
    )
    assert sale.status_code == 201
    response = client.delete(f"/api/products/{item['id']}")
    assert response.status_code == 400
    assert "past sales" in response.json()["detail"]


def test_multi_item_sale_updates_stock_and_records_payments(client):
    rice = add_product(client, "Rice", 100, 150, 10)
    oil = add_product(client, "Oil", 120, 160, 10, "litre")
    customer_row = make_customer(client, "Srishti")
    response = client.post(
        "/api/sales",
        json={
            "customer_id": customer_row["id"],
            "items": [
                {"product_id": rice["id"], "quantity": 2},
                {"product_id": oil["id"], "quantity": 1},
            ],
            "payment_method": "cash",
        },
    )
    assert response.status_code == 201, response.text
    sale = response.json()
    assert sale["total_amount"] == 460
    assert sale["amount_paid"] == 460
    assert sale["payment_status"] == "paid"
    assert sale["item_count"] == 2
    assert product(client, rice["id"])["stock_qty"] == 8
    assert product(client, oil["id"])["stock_qty"] == 9
    assert customer(client, customer_row["id"])["balance"] == 0


def test_insufficient_stock_rolls_back_everything(client):
    rice = add_product(client, stock=2)
    response = client.post(
        "/api/sales",
        json={"items": [{"product_id": rice["id"], "quantity": 99}]},
    )
    assert response.status_code == 400
    assert "Not enough stock" in response.json()["detail"]
    assert product(client, rice["id"])["stock_qty"] == 2
    assert sales_today(client)["count"] == 0


def test_credit_sale_requires_customer(client):
    rice = add_product(client)
    response = client.post(
        "/api/sales",
        json={"items": [{"product_id": rice["id"], "quantity": 1}], "payment_status": "unpaid"},
    )
    assert response.status_code == 400
    assert "customer" in response.json()["detail"].lower()


def test_partial_sale_creates_credit_balance(client):
    rice = add_product(client, selling=150, stock=5)
    srishti = make_customer(client, "Srishti")
    response = client.post(
        "/api/sales",
        json={
            "customer_id": srishti["id"],
            "items": [{"product_id": rice["id"], "quantity": 2}],
            "amount_paid": 100,
            "payment_method": "cash",
        },
    )
    assert response.status_code == 201, response.text
    sale = response.json()
    assert sale["total_amount"] == 300
    assert sale["amount_paid"] == 100
    assert sale["credit_amount"] == 200
    assert sale["payment_status"] == "partial"
    assert customer(client, srishti["id"])["balance"] == 200


def test_cancel_sale_restores_stock_and_reverses_credit(client):
    rice = add_product(client, selling=150, stock=5)
    srishti = make_customer(client, "Srishti")
    sale = client.post(
        "/api/sales",
        json={
            "customer_id": srishti["id"],
            "items": [{"product_id": rice["id"], "quantity": 2}],
            "payment_status": "unpaid",
        },
    ).json()
    assert customer(client, srishti["id"])["balance"] == 300
    response = client.post(f"/api/sales/{sale['id']}/cancel")
    assert response.status_code == 200, response.text
    assert product(client, rice["id"])["stock_qty"] == 5
    assert customer(client, srishti["id"])["balance"] == 0


def test_customer_repayment_and_overpayment_guard(client):
    prem = make_customer(client, "Prem")
    credit_customer(client, prem["id"], 1000)
    repaid = credit_customer(client, prem["id"], 400, kind="repayment")
    assert repaid["customer"]["balance"] == 600
    too_much = client.post(
        f"/api/customers/{prem['id']}/entries",
        json={"kind": "repayment", "amount": 900},
    )
    assert too_much.status_code == 400
    assert customer(client, prem["id"])["balance"] == 600


def test_expenses_and_custom_category(client):
    for category, amount in (("Rent", 5000), ("Electricity", 1200), ("Licence", 300)):
        response = client.post(
            "/api/expenses",
            json={"category": category, "amount": amount, "expense_date": TODAY},
        )
        assert response.status_code == 201, response.text
    listing = client.get(f"/api/expenses?date={TODAY}").json()
    assert listing["count"] == 3
    assert listing["total"] == 6500
    assert "Licence" in listing["custom_categories"]


# --------------------------------------------------------------------------- #
# Reports
# --------------------------------------------------------------------------- #

def test_profit_basis_exact_estimated_and_unavailable(client):
    rice = add_product(client, "Rice", 100, 150, 20)
    client.post(
        "/api/sales",
        json={
            "items": [{"product_id": rice["id"], "quantity": 2}],
            "payment_method": "cash",
        },
    )
    daily = client.get(f"/api/reports/daily?date={TODAY}&language=en").json()
    summary = daily["summary"]
    assert summary["sales_total"] == 300
    assert summary["cogs"] == 200
    assert summary["gross_profit"] == 100
    assert summary["profit_basis"] == "exact"

    client.post("/api/sales", json={"total_amount": 500, "payment_method": "cash"})
    estimated = client.get(f"/api/reports/daily?date={TODAY}&language=en").json()["summary"]
    assert estimated["sales_total"] == 800
    assert estimated["profit_basis"] == "estimated"
    assert "Estimated gross profit" in client.get(
        f"/api/reports/daily?date={TODAY}&language=en"
    ).json()["narrative"]

    client.post("/api/settings/reset")
    client.post("/api/sales", json={"total_amount": 500, "payment_method": "cash"})
    unavailable = client.get(f"/api/reports/daily?date={TODAY}&language=en").json()["summary"]
    assert unavailable["gross_profit"] is None
    assert unavailable["profit_basis"] == "unavailable"
    assert unavailable["net_profit"] is None


def test_daily_weekly_monthly_report_ranges(client):
    weekly = client.get("/api/reports/weekly?language=en").json()
    start = date.fromisoformat(weekly["start_date"])
    end = date.fromisoformat(weekly["end_date"])
    assert start.weekday() == 0
    assert (end - start).days == 6

    monthly = client.get("/api/reports/monthly?language=en").json()
    first = date.fromisoformat(monthly["start_date"])
    last = date.fromisoformat(monthly["end_date"])
    assert first.day == 1
    assert last.day >= 28


# --------------------------------------------------------------------------- #
# Voice scenario 1: single product, explicit price, paid
# --------------------------------------------------------------------------- #

def test_voice_sale_auto_saves_paid_single_item(client):
    atta = add_product(client, "Atta", 100, 120, stock=10, unit="pcs")
    make_customer(client, "Srishti")
    response = voice(client, "Srishti took one atta for 125 rupees. She paid.", "en")
    assert response["executed"] is True
    assert response["auto_saved"] is True
    assert response["needs_confirmation"] is False
    assert response["intent"] == "sale"
    sale = response["details"]["sale"]
    assert sale["total_amount"] == 125
    assert sale["amount_paid"] == 125
    assert sale["payment_status"] == "paid"
    assert sale["customer_name"] == "Srishti"
    assert sale["items"][0]["quantity"] == 1
    assert product(client, atta["id"])["stock_qty"] == 9
    assert sales_today(client)["count"] == 1


# --------------------------------------------------------------------------- #
# Voice scenario 2: aggregate credit sale
# --------------------------------------------------------------------------- #

def test_voice_aggregate_udhaar_sale_updates_ledger(client):
    prem = make_customer(client, "Prem")
    response = voice(client, "Prem took groceries worth 5000 rupees on udhaar.", "en")
    assert response["executed"] is True
    sale = response["details"]["sale"]
    assert sale["total_amount"] == 5000
    assert sale["credit_amount"] == 5000
    assert sale["payment_status"] == "unpaid"
    assert response["details"]["balance"] == 5000
    detail = customer(client, prem["id"])
    assert detail["balance"] == 5000
    assert len(detail["entries"]) == 1
    assert detail["entries"][0]["kind"] == "credit"


# --------------------------------------------------------------------------- #
# Voice scenario 3: multiple products in one sentence
# --------------------------------------------------------------------------- #

def test_voice_multi_product_udhaar_sale(client):
    oil = add_product(client, "Edible Oil", 120, 155, 10, "litre")
    soda = add_product(client, "Baking Soda", 30, 40, 20, "packet")
    sugar = add_product(client, "Sugar", 40, 52, 20, "kg")
    milk = add_product(client, "Milk", 24, 30, 20, "packet")
    prem = make_customer(client, "Prem")

    response = voice(
        client,
        "Prem took edible oil, baking soda, 3 kilos of sugar and 4 packets of milk on udhaar.",
        "en",
    )
    assert response["executed"] is True, response
    sale = response["details"]["sale"]
    assert sale["item_count"] == 4
    quantities = {item["product_name"]: item["quantity"] for item in sale["items"]}
    assert quantities == {
        "Edible Oil": 1,
        "Baking Soda": 1,
        "Sugar": 3,
        "Milk": 4,
    }
    assert sale["total_amount"] == 155 + 40 + 156 + 120
    assert sale["payment_status"] == "unpaid"
    assert product(client, oil["id"])["stock_qty"] == 9
    assert product(client, soda["id"])["stock_qty"] == 19
    assert product(client, sugar["id"])["stock_qty"] == 17
    assert product(client, milk["id"])["stock_qty"] == 16
    assert customer(client, prem["id"])["balance"] == 471
    assert len(customer(client, prem["id"])["entries"]) == 1


# --------------------------------------------------------------------------- #
# Voice scenario 4: new stock with purchase and selling price
# --------------------------------------------------------------------------- #

def test_voice_stock_purchase_creates_product_and_values(client):
    response = voice(
        client,
        "New Sprite stock arrived. Purchase price 125 rupees. Add 15 bottles. Selling price is 360 rupees.",
        "en",
    )
    assert response["executed"] is True, response
    details = response["details"]
    assert details["created"] is True
    assert details["product_name"] == "Sprite"
    assert details["stock_qty"] == 15
    assert details["unit"] == "bottle"
    assert details["purchase_price"] == 125
    assert details["selling_price"] == 360
    assert details["inventory_value"] == 1875
    listing = client.get("/api/products?search=Sprite").json()
    assert listing["count"] == 1
    assert listing["items"][0]["stock_value"] == 1875
    assert listing["items"][0]["unit"] == "bottle"


# --------------------------------------------------------------------------- #
# Voice scenario 5: several expenses in one command
# --------------------------------------------------------------------------- #

def test_voice_multiple_expenses_are_saved_together(client):
    response = voice(
        client,
        "Rent 5000 rupees, electricity 1200 rupees, packaging 300 rupees.",
        "en",
    )
    assert response["executed"] is True, response
    expenses = response["details"]["expenses"]
    assert len(expenses) == 3
    assert {entry["category"]: entry["amount"] for entry in expenses} == {
        "Rent": 5000,
        "Electricity": 1200,
        "Packaging": 300,
    }
    listing = client.get(f"/api/expenses?date={TODAY}").json()
    assert listing["count"] == 3
    assert listing["total"] == 6500
    dashboard = client.get(f"/api/dashboard?date={TODAY}").json()
    assert dashboard["expenses_total"] == 6500


# --------------------------------------------------------------------------- #
# Voice scenario 6: weekly report
# --------------------------------------------------------------------------- #

def test_voice_weekly_report_uses_monday_to_sunday(client):
    rice = add_product(client, "Rice", 100, 150, 20)
    client.post(
        "/api/sales",
        json={"items": [{"product_id": rice["id"], "quantity": 2}], "payment_method": "cash"},
    )
    response = voice(client, "Give me my weekly report.", "en")
    assert response["intent"] == "report"
    details = response["details"]
    start = date.fromisoformat(details["start_date"])
    end = date.fromisoformat(details["end_date"])
    assert start.weekday() == 0
    assert (end - start).days == 6
    assert details["summary"]["sales_total"] >= 300
    assert details["kind"] == "weekly"
    assert "Business report" in response["message"]


# --------------------------------------------------------------------------- #
# Voice scenario 7: repayment
# --------------------------------------------------------------------------- #

def test_voice_repayment_reduces_outstanding(client):
    prem = make_customer(client, "Prem")
    credit_customer(client, prem["id"], 5000)
    response = voice(client, "Prem paid 1000 rupees towards his udhaar.", "en")
    assert response["executed"] is True
    assert response["details"]["balance"] == 4000
    detail = customer(client, prem["id"])
    assert detail["balance"] == 4000
    assert len(detail["entries"]) == 2


# --------------------------------------------------------------------------- #
# Voice scenario 8: unknown product must not create a sale
# --------------------------------------------------------------------------- #

def test_voice_unknown_product_asks_and_saves_nothing(client):
    add_product(client, "Atta", 100, 120, 10, "pcs")
    make_customer(client, "Srishti")
    response = voice(
        client, "Srishti took 2 paneer for 200 rupees. She paid.", "en"
    )
    assert response["executed"] is False
    assert response["auto_saved"] is False
    assert "product" in response["missing"]
    assert "paneer" in response["message"].lower()
    assert sales_today(client)["count"] == 0


# --------------------------------------------------------------------------- #
# Voice: Marathi / Hindi
# --------------------------------------------------------------------------- #

def test_voice_marathi_sale_and_stock(client):
    atta = add_product(client, "Atta", 100, 120, 10, "pcs")
    sugar = add_product(client, "Sugar", 40, 52, 10, "kg")
    make_customer(client, "Srishti")

    sale_response = voice(
        client,
        "सृष्टीने एक आटा १२५ रुपयांना घेतला. तिने पैसे दिले.",
        "mr",
    )
    assert sale_response["executed"] is True, sale_response
    assert sale_response["details"]["sale"]["total_amount"] == 125
    assert product(client, atta["id"])["stock_qty"] == 9

    stock_response = voice(client, "साखरेचे ५ किलो स्टॉकमध्ये जोडा", "mr")
    assert stock_response["executed"] is True, stock_response
    assert stock_response["intent"] == "stock_in"
    assert product(client, sugar["id"])["stock_qty"] == 15


def test_voice_hindi_expense(client):
    response = voice(client, "आज 200 रुपये का खर्च हुआ", "hi")
    assert response["executed"] is True
    assert response["details"]["expenses"][0]["amount"] == 200


# --------------------------------------------------------------------------- #
# Voice: queries against real data
# --------------------------------------------------------------------------- #

def test_voice_queries_read_the_database(client):
    rice = add_product(client, "Rice", 100, 150, 20)
    srishti = make_customer(client, "Srishti")
    prem = make_customer(client, "Prem")
    client.post(
        "/api/sales",
        json={
            "customer_id": srishti["id"],
            "items": [{"product_id": rice["id"], "quantity": 2}],
            "payment_method": "upi",
        },
    )
    credit_customer(client, prem["id"], 1000)
    client.post(
        "/api/expenses",
        json={"category": "Rent", "amount": 5000, "expense_date": TODAY},
    )
    client.post(
        "/api/expenses",
        json={"category": "Electricity", "amount": 1200, "expense_date": TODAY},
    )

    sales = voice(client, "How much sales did I make today?", "en")
    assert sales["details"]["summary"]["sales_total"] == 300

    to_customer = voice(client, "How much did I sell to Srishti?", "en")
    assert to_customer["intent"] == "query_customer_sales"
    assert to_customer["details"]["total"] == 300

    due = voice(client, "How much udhaar does Prem have?", "en")
    assert due["details"]["balance"] == 1000

    rent = voice(client, "How much rent did I pay this month?", "en")
    assert rent["details"]["category"] == "Rent"
    assert rent["details"]["total"] == 5000

    top = voice(client, "Which products sold the most this week?", "en")
    assert top["details"]["top_products"][0]["product_name"] == "Rice"

    pending = voice(client, "Which customers still owe me money?", "en")
    assert pending["details"]["outstanding_total"] == 1000

    stock = voice(client, "How much stock do I have?", "en")
    assert stock["details"]["inventory_items"] == 1

    worth = voice(client, "How much is my inventory worth?", "en")
    assert worth["details"]["inventory_value"] == 1800

    profit = voice(client, "How much did I earn this month?", "en")
    assert profit["intent"] == "query_profit"
    assert profit["details"]["summary"]["sales_total"] == 300

    expenses = voice(client, "Show me this month's expenses.", "en")
    assert expenses["details"]["total"] == 6200


# --------------------------------------------------------------------------- #
# Voice: payments, duplicates and safety
# --------------------------------------------------------------------------- #

def test_voice_cash_sale_records_full_payment_method(client):
    add_product(client, "Rice", 100, 62, 10, "kg")
    ramesh = make_customer(client, "Ramesh")

    response = voice(client, "Ramesh took 2 kilos of rice and paid 124 rupees cash.", "en")
    assert response["executed"] is True, response
    sale = response["details"]["sale"]
    assert sale["total_amount"] == 124
    assert sale["amount_paid"] == 124
    assert sale["payment_method"] == "cash"
    assert sale["credit_amount"] == 0
    assert response["details"]["balance"] == 0


def test_voice_partial_cash_payment_keeps_remainder_on_udhaar(client):
    add_product(client, "Rice", 100, 62, 10, "kg")
    ramesh = make_customer(client, "Ramesh")

    response = voice(client, "Ramesh took 2 kilos of rice and paid 100 rupees cash.", "en")
    assert response["executed"] is True, response
    sale = response["details"]["sale"]
    assert sale["total_amount"] == 124
    assert sale["amount_paid"] == 100
    assert sale["credit_amount"] == 24
    assert sale["payment_method"] == "cash"
    assert response["details"]["balance"] == 24


def test_voice_split_cash_and_upi_repayment(client):
    ramesh = make_customer(client, "Ramesh")
    credit_customer(client, ramesh["id"], 1000)
    response = voice(client, "Ramesh paid 500 cash and 300 through UPI.", "en")
    assert response["executed"] is True, response
    assert response["details"]["balance"] == 200
    methods = sorted(entry["method"] for entry in response["details"]["entries"])
    assert methods == ["cash", "upi"]


def test_voice_duplicate_request_is_not_saved_twice(client):
    add_product(client, "Atta", 100, 120, 10, "pcs")
    make_customer(client, "Srishti")
    command = "Srishti took one atta for 125 rupees. She paid."
    first = voice(client, command, "en")
    second = voice(client, command, "en")
    assert first["executed"] is True
    assert second["duplicate"] is True
    assert second["executed"] is False
    assert sales_today(client)["count"] == 1


def test_voice_partial_payment_and_credit(client):
    rice = add_product(client, "Rice", 100, 150, 10)
    prem = make_customer(client, "Prem")
    response = voice(
        client,
        "Prem took 2 kilos of rice on udhaar and paid 100 cash.",
        "en",
    )
    assert response["executed"] is True, response
    sale = response["details"]["sale"]
    assert sale["total_amount"] == 300
    assert sale["amount_paid"] == 100
    assert sale["credit_amount"] == 200
    assert sale["payment_status"] == "partial"
    assert customer(client, prem["id"])["balance"] == 200


# --------------------------------------------------------------------------- #
# History
# --------------------------------------------------------------------------- #

def test_history_filters_and_sources(client):
    rice = add_product(client, "Rice", 100, 150, 20)
    srishti = make_customer(client, "Srishti")
    client.post(
        "/api/sales",
        json={
            "customer_id": srishti["id"],
            "items": [{"product_id": rice["id"], "quantity": 1}],
            "payment_status": "unpaid",
        },
    )
    client.post(
        "/api/expenses",
        json={"category": "Transport", "amount": 120, "expense_date": TODAY},
    )
    voice(client, "Prem took groceries worth 500 rupees on udhaar.", "en")

    all_rows = client.get(f"/api/history?period=today&limit=100").json()
    assert all_rows["total"] >= 3

    sales = client.get(f"/api/history?period=today&types=sale").json()
    assert sales["count"] >= 1
    assert all(item["type"] == "sale" for item in sales["items"])
    assert all(item["amount"] is not None for item in sales["items"])

    voice_sales = client.get(f"/api/history?period=today&types=sale&source=voice").json()
    assert voice_sales["count"] == 1
    assert voice_sales["items"][0]["source"] == "voice"

    unpaid = client.get(
        f"/api/history?period=today&types=sale&payment_status=unpaid"
    ).json()
    assert unpaid["count"] >= 1
    assert all(item["payment_status"] == "unpaid" for item in unpaid["items"])

    expenses = client.get(f"/api/history?period=today&types=expense").json()
    assert expenses["count"] == 1
    assert expenses["items"][0]["title"] == "Transport"


def test_history_totals_exclude_cancelled_sales(client):
    rice = add_product(client, "Rice", 100, 150, 10)
    sale = client.post(
        "/api/sales",
        json={"items": [{"product_id": rice["id"], "quantity": 1}]},
    )
    assert sale.status_code == 201
    sale_id = sale.json()["id"]
    cancelled = client.post(f"/api/sales/{sale_id}/cancel")
    assert cancelled.status_code == 200

    rows = client.get(f"/api/history?period=today&types=sale").json()
    assert rows["count"] == 1
    assert rows["items"][0]["status"] == "cancelled"
    assert rows["totals"]["sales"] == 0


def test_history_stock_purchase_entry(client):
    sugar = add_product(client, "Sugar", 40, 52, 10, "kg")
    client.post(
        f"/api/products/{sugar['id']}/stock",
        json={"quantity_delta": 5, "purchase_price": 45, "kind": "purchase"},
    )
    rows = client.get("/api/history?types=stock_purchase").json()
    # Opening stock plus the new purchase are both real stock purchases.
    assert rows["count"] == 2
    assert all(item["type"] == "stock_purchase" for item in rows["items"])
    assert sorted(item["amount"] for item in rows["items"]) == [225, 400]


def test_history_custom_range_customer_and_product_filters(client):
    rice = add_product(client, "Rice", 100, 150, 10)
    sugar = add_product(client, "Sugar", 40, 52, 10)
    srishti = make_customer(client, "Srishti")
    prem = make_customer(client, "Prem")
    client.post(
        "/api/sales",
        json={"customer_id": srishti["id"], "items": [{"product_id": rice["id"], "quantity": 1}]},
    )
    client.post(
        "/api/sales",
        json={"customer_id": prem["id"], "items": [{"product_id": sugar["id"], "quantity": 2}]},
    )

    by_customer = client.get(
        f"/api/history?from_date={TODAY}&to_date={TODAY}&types=sale&customer_id={srishti['id']}"
    ).json()
    assert by_customer["count"] == 1
    assert by_customer["items"][0]["customer_name"] == "Srishti"

    by_product = client.get(
        f"/api/history?from_date={TODAY}&to_date={TODAY}&types=sale&product_id={sugar['id']}"
    ).json()
    assert by_product["count"] == 1
    assert by_product["items"][0]["customer_name"] == "Prem"


# --------------------------------------------------------------------------- #
# Voice queries and reports
# --------------------------------------------------------------------------- #

def test_voice_expense_category_queries(client):
    for category, amount in (
        ("Rent", 5000),
        ("Electricity", 1200),
        ("Packaging", 300),
        ("Transport", 450),
    ):
        created = client.post(
            "/api/expenses",
            json={"category": category, "amount": amount, "expense_date": TODAY},
        )
        assert created.status_code == 201, created.text

    expectations = {
        "How much rent did I pay this month?": ("Rent", 5000),
        "How much electricity expense did I have?": ("Electricity", 1200),
        "How much money did I spend on packaging?": ("Packaging", 300),
        "How much transport expense did I have?": ("Transport", 450),
    }
    for command, (category, amount) in expectations.items():
        response = voice(client, command, "en")
        assert response["intent"] == "query_expense", response
        assert response["understood"] is True
        assert response["details"]["category"] == category
        assert response["details"]["total"] == amount


def test_voice_customer_sales_query_known_and_unknown(client):
    rice = add_product(client, "Rice", 100, 150, 10)
    srishti = make_customer(client, "Srishti")
    created = client.post(
        "/api/sales",
        json={"customer_id": srishti["id"], "items": [{"product_id": rice["id"], "quantity": 1}]},
    )
    assert created.status_code == 201

    known = voice(client, "How much did I sell to Srishti?", "en")
    assert known["intent"] == "query_customer_sales", known
    assert known["understood"] is True
    assert known["details"]["customer_name"] == "Srishti"
    assert known["details"]["total"] == 150

    unknown = voice(client, "How much did I sell to Anita?", "en")
    assert unknown["intent"] == "query_customer_sales", unknown
    assert unknown["understood"] is False
    assert unknown["executed"] is False
    assert "customer" in unknown["missing"]


def test_voice_udhaar_query_for_unrecorded_customer_still_answers(client):
    make_customer(client, "Prem")

    response = voice(client, "How much udhaar does Anita have?", "en")
    assert response["intent"] == "query_due", response
    assert response["understood"] is True
    assert response["executed"] is False
    assert response["details"]["matched"] is False
    assert "Anita" in response["message"]


def test_voice_udhaar_query_without_name_answers_shop_total(client):
    prem = make_customer(client, "Prem")
    credit_customer(client, prem["id"], 1000)
    make_customer(client, "Srishti")

    response = voice(client, "How much udhaar is pending?", "en")
    assert response["intent"] == "query_due", response
    assert response["understood"] is True, response
    assert response["executed"] is False
    assert response["details"]["outstanding_total"] == 1000
    assert response["details"]["customers_with_dues"] == 1


def test_voice_sale_never_uses_number_word_as_customer_name(client):
    add_product(client, "Biscuits", 20, 28, 10)

    english = voice(client, "One packet of biscuits on udhaar.", "en")
    assert english["intent"] == "sale", english
    assert english["executed"] is False
    assert "customer" in english["missing"]

    marathi = voice(client, "एक पॅकेट बिस्किट उधार घेतले", "mr")
    assert marathi["executed"] is False
    assert "customer" in marathi["missing"]

    names = [item["name"] for item in client.get("/api/customers").json()["items"]]
    assert "One" not in names
    assert "एक" not in names


def test_voice_examples_follow_live_shop_data(client):
    add_product(client, "Sugar", 40, 50, 10)
    make_customer(client, "Prem")
    voice(client, "Prem took 2 kilos of sugar on udhaar.", "en")

    due = voice(client, "How much udhaar does Prem have?", "en")
    assert due["intent"] == "query_due", due
    assert due["details"]["customer_name"] == "Prem"
    assert due["details"]["balance"] == 100

    examples = client.get("/api/voice/examples?language=en").json()["examples"]
    assert "How much udhaar does Prem have?" in examples
    assert any("Sugar" in line for line in examples)
    assert "Give me my weekly report." in examples


def test_voice_daily_weekly_monthly_report_ranges(client):
    add_product(client, "Rice", 100, 150, 10)
    make_customer(client, "Prem")
    voice(client, "Prem took 2 kilos of rice on udhaar.", "en")
    client.post("/api/expenses", json={"category": "Rent", "amount": 700, "expense_date": TODAY})

    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    weekly = voice(client, "Give me my weekly report.", "en")
    assert weekly["intent"] == "report", weekly
    assert weekly["details"]["kind"] == "weekly"
    assert weekly["details"]["start_date"] == week_start.isoformat()
    assert weekly["details"]["end_date"] == week_end.isoformat()
    assert weekly["details"]["summary"]["sales_total"] == 300
    assert weekly["details"]["summary"]["expenses_total"] == 700

    monthly = voice(client, "Give me the monthly business summary.", "en")
    assert monthly["intent"] == "report", monthly
    assert monthly["details"]["kind"] == "monthly"
    assert monthly["details"]["start_date"] == today.replace(day=1).isoformat()

    daily = voice(client, "Give me today's report.", "en")
    assert daily["intent"] == "report", daily
    assert daily["details"]["kind"] == "daily"
    assert daily["details"]["start_date"] == daily["details"]["end_date"] == TODAY


# --------------------------------------------------------------------------- #
# Demo data and settings
# --------------------------------------------------------------------------- #

def test_demo_data_load_and_remove(client):
    loaded = client.post("/api/settings/demo-data")
    assert loaded.status_code == 200, loaded.text
    assert loaded.json()["counts"]["sales"] >= 7
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["demo_data_present"] is True
    assert dashboard["has_data"] is True
    removed = client.delete("/api/settings/demo-data")
    assert removed.status_code == 200
    assert client.get("/api/settings").json()["counts"]["products"] == 0


def test_settings_language_update(client):
    response = client.patch("/api/settings", json={"shop_name": "Test Kirana", "language": "hi"})
    assert response.status_code == 200
    assert response.json()["shop_name"] == "Test Kirana"
    assert response.json()["language"] == "hi"
