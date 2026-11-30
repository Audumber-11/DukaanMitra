"""Assistant wording for confirmations, answers and clarifications.

All templates are deterministic and available in Marathi, Hindi and English.
Amounts passed in ``data`` are rupee floats from serializers; they are converted
back to paise before formatting so the text matches the ledger exactly.
"""

from __future__ import annotations

from ..services.money import rupees, to_paise
from ..services.reports import amount_text, localize_digits
from .normalizer import fmt_number

CATEGORY_LABELS = {
    "Rent": {"en": "Rent", "hi": "किराया", "mr": "भाडे"},
    "Electricity": {"en": "Electricity", "hi": "बिजली", "mr": "वीज"},
    "Transport": {"en": "Transport", "hi": "परिवहन", "mr": "वाहतूक"},
    "Packaging": {"en": "Packaging", "hi": "पैकिंग", "mr": "पॅकिंग"},
    "Employee salary": {"en": "Employee salary", "hi": "कर्मचारी वेतन", "mr": "कर्मचारी पगार"},
    "Maintenance": {"en": "Maintenance", "hi": "रखरखाव", "mr": "दुरुस्ती"},
    "Other": {"en": "Other", "hi": "अन्य", "mr": "इतर"},
}

PAYMENT_LABELS = {
    "paid": {"en": "paid", "hi": "चुकता", "mr": "चुकता"},
    "partial": {"en": "partly paid", "hi": "आंशिक भुगतान", "mr": "अंशतः भरले"},
    "unpaid": {"en": "on udhaar", "hi": "उधार", "mr": "उधारीवर"},
    "cash": {"en": "cash", "hi": "नकद", "mr": "रोख"},
    "upi": {"en": "UPI", "hi": "UPI", "mr": "UPI"},
    "card": {"en": "card", "hi": "कार्ड", "mr": "कार्ड"},
    "digital": {"en": "digital", "hi": "डिजिटल", "mr": "डिजिटल"},
    "mixed": {"en": "cash + UPI", "hi": "नकद + UPI", "mr": "रोख + UPI"},
    "unspecified": {"en": "", "hi": "", "mr": ""},
    "credit": {"en": "udhaar", "hi": "उधार", "mr": "उधारी"},
}


def pick(lang: str, mr: str, hi: str, en: str) -> str:
    if lang == "mr":
        return mr
    if lang == "hi":
        return hi
    return en


def category_label(category: str, lang: str) -> str:
    if category in CATEGORY_LABELS:
        return CATEGORY_LABELS[category].get(lang, category)
    return category


def payment_label(value: str, lang: str) -> str:
    return PAYMENT_LABELS.get(value, {}).get(lang, value)


def qty_text(value: float, lang: str) -> str:
    return localize_digits(fmt_number(value), lang)


def money(value, lang: str) -> str:
    return amount_text(to_paise(value), lang)


def period_label(period: str, lang: str) -> str:
    return {
        "today": pick(lang, "आज", "आज", "today"),
        "yesterday": pick(lang, "काल", "कल", "yesterday"),
        "week": pick(lang, "या आठवड्यात", "इस हफ्ते", "this week"),
        "last_week": pick(lang, "मागील आठवड्यात", "पिछले हफ्ते", "last week"),
        "month": pick(lang, "या महिन्यात", "इस महीने", "this month"),
        "last_month": pick(lang, "मागील महिन्यात", "पिछले महीने", "last month"),
        "all": pick(lang, "आत्तापर्यंत", "अब तक", "in total"),
    }.get(period, period)


EXAMPLES = {
    "mr": [
        "सृष्टीने एक आटा १२५ रुपयांना घेतला. तिने पैसे दिले.",
        "प्रेमने तेल, बेकिंग सोडा, ३ किलो साखर आणि ४ पॅकेट दूध उधार घेतले.",
        "प्रेमने १००० रुपये उधारीचे दिले.",
        "नवीन स्प्राइट स्टॉक आला. खरेदी किंमत १२५ रुपये, १५ बाटल्या, विक्री किंमत ३६० रुपये.",
        "भाडे ५००० रुपये, वीज १२०० रुपये, पॅकिंग ३०० रुपये.",
        "माझा आठवड्याचा अहवाल द्या.",
        "प्रेमची उधारी किती बाकी आहे?",
    ],
    "hi": [
        "सृष्टि ने एक आटा 125 रुपये में लिया. उसने पैसे दिए.",
        "प्रेम ने तेल, बेकिंग सोडा, 3 किलो चीनी और 4 पैकेट दूध उधार लिए.",
        "प्रेम ने 1000 रुपये उधार चुकाया.",
        "नया स्प्राइट स्टॉक आया. खरीद कीमत 125 रुपये, 15 बोतलें, बिक्री कीमत 360 रुपये.",
        "किराया 5000 रुपये, बिजली 1200 रुपये, पैकिंग 300 रुपये.",
        "मेरी साप्ताहिक रिपोर्ट दो.",
        "प्रेम का उधार कितना बाकी है?",
    ],
    "en": [
        "Srishti took one atta for 125 rupees. She paid.",
        "Prem took edible oil, baking soda, 3 kilos of sugar and 4 packets of milk on udhaar.",
        "Prem paid 1000 rupees towards his udhaar.",
        "New Sprite stock arrived. Purchase price 125 rupees. Add 15 bottles. Selling price is 360 rupees.",
        "Rent 5000 rupees, electricity 1200 rupees, packaging 300 rupees.",
        "Give me my weekly report.",
        "How much udhaar does Prem have?",
    ],
}


def due_question(lang: str, name: str) -> str:
    return pick(
        lang,
        f"{name} यांची उधारी किती बाकी आहे?",
        f"{name} का उधार कितना बाकी है?",
        f"How much udhaar does {name} have?",
    )


def stock_question(lang: str, product_name: str) -> str:
    return pick(
        lang,
        f"{product_name} चा स्टॉक किती शिल्लक आहे?",
        f"{product_name} का स्टॉक कितना बचा है?",
        f"How much {product_name} stock is left?",
    )


def sale_example(lang: str, name: str, product_name: str, price: str) -> str:
    return pick(
        lang,
        f"{name} यांनी {product_name} {price} ला घेतले आणि पैसे दिले.",
        f"{name} ने {product_name} {price} में लिया और पैसे दिए.",
        f"{name} took {product_name} for {price} and paid.",
    )


def _live_examples(lang: str, customers: list[dict], products: list[dict]) -> list[str]:
    """Suggestions built from the shop's own customers, dues and products."""
    customer = next(
        (row for row in customers if (row.get("balance_paise") or 0) > 0),
        customers[0] if customers else None,
    )
    product = next(
        (row for row in products if (row.get("selling_price_paise") or 0) > 0),
        products[0] if products else None,
    )
    lines: list[str] = []
    if customer:
        lines.append(due_question(lang, customer["name"]))
    if customer and product:
        price = money(rupees(product.get("selling_price_paise") or 0), lang)
        lines.append(sale_example(lang, customer["name"], product["name"], price))
    if product:
        lines.append(stock_question(lang, product["name"]))
    return lines


def examples_for(
    lang: str, customers: list[dict] | None = None, products: list[dict] | None = None
) -> list[str]:
    """Live-data suggestions first, then the generic starter commands."""
    merged: list[str] = []
    live = _live_examples(lang, customers or [], products or [])
    for text in live + EXAMPLES.get(lang, EXAMPLES["en"]):
        if text not in merged:
            merged.append(text)
    return merged


# --------------------------------------------------------------------------- #
# Write confirmations
# --------------------------------------------------------------------------- #

def _items_text(items: list[dict], lang: str) -> str:
    parts = []
    for item in items:
        parts.append(
            f"{qty_text(item.get('quantity') or 0, lang)} {item.get('unit') or ''} "
            f"{item.get('product_name') or ''}".strip()
        )
    return ", ".join(parts)


def success_sale_text(lang: str, data: dict) -> str:
    total = money(data.get("total") or 0, lang)
    name = data.get("customer_name") or ""
    items_text = _items_text(data.get("items") or [], lang)
    status = data.get("payment_status") or "paid"
    paid = money(data.get("amount_paid") or 0, lang)
    credit = money(data.get("credit") or 0, lang)
    balance = money(data.get("balance") or 0, lang)
    day_total = money(data.get("total_day_sales") or 0, lang)
    is_today = data.get("is_today", True)
    day_label = data.get("day_label") or ""

    if status == "paid":
        if lang == "mr":
            base = f"विक्री नोंदवली. {name + ' यांनी ' if name else ''}{items_text} यासाठी {total} दिले."
            follow = f"आजची एकूण विक्री {day_total}." if is_today else f"{day_label} रोजीची एकूण विक्री {day_total}."
        elif lang == "hi":
            base = f"बिक्री दर्ज हुई. {name + ' ने ' if name else ''}{items_text} के लिए {total} दिए."
            follow = f"आज की कुल बिक्री {day_total}." if is_today else f"{day_label} की कुल बिक्री {day_total}."
        else:
            base = (
                f"Sale recorded. {name + ' purchased ' if name else ''}{items_text} "
                f"for {total}. Payment received."
            )
            follow = (
                f"Today's total sales are {day_total}."
                if is_today
                else f"Sales on {day_label} total {day_total}."
            )
        return f"{base} {follow}"

    if lang == "mr":
        if status == "partial":
            base = f"विक्री नोंदवली. एकूण {total}, {paid} मिळाले, उर्वरित {credit} उधार."
        else:
            base = f"विक्री नोंदवली. {name + ' यांची ' if name else ''}{items_text} साठी {total} उधार."
        return f"{base} {name + ' यांची बाकी उधारी आता ' if name else ''}{balance}."
    if lang == "hi":
        if status == "partial":
            base = f"बिक्री दर्ज हुई. कुल {total}, {paid} मिले, बाकी {credit} उधार."
        else:
            base = f"बिक्री दर्ज हुई. {name + ' का ' if name else ''}{items_text} के लिए {total} उधार."
        return f"{base} {name + ' का बकाया उधार अब ' if name else ''}{balance}."
    if status == "partial":
        base = f"Sale recorded for {total}. {paid} received, {credit} added to udhaar."
    else:
        base = f"Sale recorded for {total} on udhaar."
    return f"{base} {name + "'s balance is now " if name else ''}{balance}."


def success_expenses_text(lang: str, data: dict) -> str:
    entries = data.get("expenses") or []
    total = money(data.get("total") or 0, lang)
    day_total = money(data.get("day_total") or 0, lang)
    is_today = data.get("is_today", True)
    day_label = data.get("day_label") or ""
    if lang == "mr":
        parts = ", ".join(
            f"{category_label(e['category'], lang)} {money(e['amount'], lang)}" for e in entries
        )
        return f"{len(entries)} खर्च नोंदवले: {parts}. एकूण {total}. " + (
            f"आजचा एकूण खर्च {day_total}." if is_today else f"{day_label} चा एकूण खर्च {day_total}."
        )
    if lang == "hi":
        parts = ", ".join(
            f"{category_label(e['category'], lang)} {money(e['amount'], lang)}" for e in entries
        )
        return f"{len(entries)} खर्च दर्ज हुए: {parts}. कुल {total}. " + (
            f"आज का कुल खर्च {day_total}." if is_today else f"{day_label} का कुल खर्च {day_total}."
        )
    parts = ", ".join(
        f"{category_label(e['category'], lang)} {money(e['amount'], lang)}" for e in entries
    )
    return (
        f"{len(entries)} expense(s) saved: {parts}. Total {total}. "
        + (f"Today's expenses are now {day_total}." if is_today else f"Expenses on {day_label} total {day_total}.")
    )


def success_stock_text(lang: str, data: dict) -> str:
    name = data.get("product_name") or ""
    quantity = qty_text(data.get("quantity") or 0, lang)
    unit = data.get("unit") or ""
    stock_qty = qty_text(data.get("stock_qty") or 0, lang)
    purchase = data.get("purchase_price")
    selling = data.get("selling_price")
    inventory_value = money(data.get("inventory_value") or 0, lang)
    created = data.get("created")

    if lang == "mr":
        head = f"स्टॉक नोंदवला. {name}: {quantity} {unit} आले."
        if purchase is not None:
            head += f" खरेदी किंमत {money(purchase, lang)}."
        if selling is not None:
            head += f" विक्री किंमत {money(selling, lang)}."
        tail = f" स्टॉक आता {stock_qty} {unit}. इन्व्हेंटरी मूल्य {inventory_value}."
        return head + (" नवीन माल तयार केला." if created else "") + tail
    if lang == "hi":
        head = f"स्टॉक दर्ज हुआ. {name}: {quantity} {unit} आए."
        if purchase is not None:
            head += f" खरीद कीमत {money(purchase, lang)}."
        if selling is not None:
            head += f" बिक्री कीमत {money(selling, lang)}."
        tail = f" स्टॉक अब {stock_qty} {unit}. इन्वेंटरी मूल्य {inventory_value}."
        return head + (" नया माल बनाया." if created else "") + tail
    head = f"Stock updated. {name}: {quantity} {unit} received."
    if purchase is not None:
        head += f" Purchase price {money(purchase, lang)}."
    if selling is not None:
        head += f" Selling price {money(selling, lang)}."
    tail = f" Stock is now {stock_qty} {unit}. Inventory value {inventory_value}."
    return head + (" New product created." if created else "") + tail


def success_repayment_text(lang: str, data: dict) -> str:
    name = data.get("customer_name") or ""
    amount = money(data.get("amount") or 0, lang)
    balance = money(data.get("balance") or 0, lang)
    return pick(
        lang,
        f"वसुली नोंदवली. {name} यांनी {amount} दिले. बाकी उधारी आता {balance}.",
        f"वसूली दर्ज हुई. {name} ने {amount} दिए. बकाया उधार अब {balance}.",
        f"Repayment recorded. {name} paid {amount}. Outstanding balance is now {balance}.",
    )


# --------------------------------------------------------------------------- #
# Query answers
# --------------------------------------------------------------------------- #

def query_sales_text(lang: str, total: float, count: int, label: str, period: str) -> str:
    amount = money(total, lang)
    count_text = localize_digits(str(count), lang)
    if count == 0:
        return pick(
            lang,
            f"{label} कोणतीही विक्री नोंदवलेली नाही.",
            f"{label} कोई बिक्री दर्ज नहीं हुई.",
            f"No sales were recorded {label}.",
        )
    return pick(
        lang,
        f"{label} विक्री {amount} आहे, {count_text} विक्रीतून.",
        f"{label} बिक्री {amount} है, {count_text} बिक्री से.",
        f"Sales {label}: {amount} from {count_text} sale(s).",
    )


def query_customer_sales_text(
    lang: str, name: str, total: float, count: int, label: str
) -> str:
    amount = money(total, lang)
    count_text = localize_digits(str(count), lang)
    if count == 0:
        return pick(
            lang,
            f"{label} {name} यांना कोणतीही विक्री झालेली नाही.",
            f"{label} {name} को कोई बिक्री नहीं हुई.",
            f"No sales were made to {name} {label}.",
        )
    return pick(
        lang,
        f"{label} {name} यांना {amount} ची विक्री झाली, {count_text} वेळा.",
        f"{label} {name} को {amount} की बिक्री हुई, {count_text} बार.",
        f"You sold {amount} to {name} {label} ({count_text} sale(s)).",
    )


def query_due_unknown_text(lang: str, customer_name: str) -> str:
    return pick(
        lang,
        f"{customer_name} नावाची नोंद नाही, त्यामुळे उधारी बाकी नाही.",
        f"{customer_name} नाम का कोई रिकॉर्ड नहीं है, इसलिए उधार बाकी नहीं है.",
        f"No record for {customer_name} yet, so no udhaar is pending.",
    )


def query_due_text(lang: str, customer_name: str | None, balance: float, total: float, customers: int) -> str:
    if customer_name:
        amount = money(balance, lang)
        if balance <= 0:
            return pick(
                lang,
                f"{customer_name} यांची कोणतीही उधारी बाकी नाही.",
                f"{customer_name} का कोई उधार बाकी नहीं है.",
                f"{customer_name} has no udhaar pending.",
            )
        return pick(
            lang,
            f"{customer_name} यांची उधारी {amount} बाकी आहे.",
            f"{customer_name} का उधार {amount} बाकी है.",
            f"{customer_name}'s outstanding udhaar is {amount}.",
        )
    if total <= 0:
        return pick(lang, "कोणतीही उधारी बाकी नाही.", "कोई उधार बकाया नहीं है.", "No udhaar is pending.")
    amount = money(total, lang)
    count = localize_digits(str(customers), lang)
    return pick(
        lang,
        f"एकूण {amount} उधारी बाकी आहे, {count} ग्राहकांकडून.",
        f"कुल {amount} उधार बाकी है, {count} ग्राहकों से.",
        f"Total outstanding udhaar is {amount} from {count} customer(s).",
    )


def query_expense_text(
    lang: str, category: str | None, total: float, count: int, label: str
) -> str:
    amount = money(total, lang)
    count_text = localize_digits(str(count), lang)
    if category:
        cat = category_label(category, lang)
        if count == 0:
            return pick(
                lang,
                f"{label} {cat} खर्च नोंदवलेला नाही.",
                f"{label} {cat} खर्च दर्ज नहीं हुआ.",
                f"No {cat} expense was recorded {label}.",
            )
        return pick(
            lang,
            f"{label} {cat} खर्च {amount} आहे, {count_text} नोंदींमध्ये.",
            f"{label} {cat} खर्च {amount} है, {count_text} प्रविष्टियों में.",
            f"{cat} expense {label}: {amount} across {count_text} entr{'y' if count == 1 else 'ies'}.",
        )
    if count == 0:
        return pick(
            lang,
            f"{label} कोणताही खर्च नोंदवलेला नाही.",
            f"{label} कोई खर्च दर्ज नहीं हुआ.",
            f"No expenses were recorded {label}.",
        )
    return pick(
        lang,
        f"{label} एकूण खर्च {amount} आहे, {count_text} नोंदींमध्ये.",
        f"{label} कुल खर्च {amount} है, {count_text} प्रविष्टियों में.",
        f"Expenses {label}: {amount} across {count_text} entries.",
    )


def query_profit_text(lang: str, summary: dict, label: str) -> str:
    sales = money(summary.get("sales_total") or 0, lang)
    cogs = money(summary.get("cogs") or 0, lang)
    expenses = money(summary.get("expenses_total") or 0, lang)
    gross = money(summary.get("gross_profit") or 0, lang)
    net = money(summary.get("net_profit") or 0, lang)
    basis = summary.get("profit_basis")
    if basis == "unavailable":
        profit_line = pick(
            lang,
            "खरेदी किंमत उपलब्ध नसल्याने नफा काढता येत नाही.",
            "खरीद कीमत उपलब्ध न होने से मुनाफ़ा नहीं निकाला जा सकता.",
            "Profit is unavailable because purchase costs are missing.",
        )
    elif basis == "estimated":
        profit_line = pick(
            lang,
            f"अंदाजे एकूण नफा {gross}.",
            f"अनुमानित कुल मुनाफ़ा {gross}.",
            f"Estimated gross profit {gross}.",
        )
    else:
        profit_line = pick(
            lang, f"एकूण नफा {gross}.", f"कुल मुनाफ़ा {gross}.", f"Gross profit {gross}."
        )
    net_line = ""
    if summary.get("net_profit") is not None:
        net_label = pick(
            lang,
            "अंदाजे निव्वळ ऑपरेटिंग निकाल" if basis != "exact" else "निव्वळ ऑपरेटिंग निकाल",
            "अनुमानित शुद्ध ऑपरेटिंग परिणाम" if basis != "exact" else "शुद्ध ऑपरेटिंग परिणाम",
            "Estimated net operating result" if basis != "exact" else "Net operating result",
        )
        net_line = " " + f"{net_label} {net}."
    return pick(
        lang,
        f"{label} विक्री {sales}, विकल्या मालाची खरेदी किंमत {cogs}, खर्च {expenses}. {profit_line}{net_line}",
        f"{label} बिक्री {sales}, बेचे गेले माल की खरीद लागत {cogs}, खर्च {expenses}. {profit_line}{net_line}",
        f"{label} sales {sales}, cost of goods sold {cogs}, operating expenses {expenses}. {profit_line}{net_line}",
    )


def query_top_products_text(lang: str, rows: list[dict], label: str) -> str:
    if not rows:
        return pick(
            lang,
            f"{label} विक्रीची माहिती नाही.",
            f"{label} बिक्री की जानकारी नहीं है.",
            f"No product sales {label}.",
        )
    parts = [
        f"{row['product_name']} ({money(row['revenue'], lang)}, {qty_text(row['quantity'], lang)} {row['unit']})"
        for row in rows[:5]
    ]
    joined = "; ".join(parts)
    return pick(
        lang,
        f"{label} सर्वाधिक विकले: {joined}.",
        f"{label} सबसे ज़्यादा बिके: {joined}.",
        f"Best sellers {label}: {joined}.",
    )


def query_pending_customers_text(lang: str, rows: list[dict], total: float) -> str:
    if not rows:
        return pick(lang, "कोणतीही उधारी बाकी नाही.", "कोई उधार बाकी नहीं है.", "No customers owe you money.")
    parts = [f"{row['name']} {money(row['balance'], lang)}" for row in rows[:5]]
    joined = ", ".join(parts)
    return pick(
        lang,
        f"{len(rows)} ग्राहकांकडून एकूण {money(total, lang)} बाकी: {joined}.",
        f"{len(rows)} ग्राहकों से कुल {money(total, lang)} बाकी: {joined}.",
        f"{len(rows)} customer(s) owe {money(total, lang)} in total: {joined}.",
    )


def query_inventory_text(lang: str, data: dict) -> str:
    if data.get("product_name"):
        name = data["product_name"]
        quantity = qty_text(data.get("stock_qty") or 0, lang)
        unit = data.get("unit") or ""
        value = money(data.get("stock_value") or 0, lang)
        return pick(
            lang,
            f"{name} चा स्टॉक {quantity} {unit} आहे. खरेदी किमतीने मूल्य {value}.",
            f"{name} का स्टॉक {quantity} {unit} है. खरीद कीमत से मूल्य {value}.",
            f"{name} stock is {quantity} {unit}, worth {value} at purchase cost.",
        )
    items = localize_digits(str(data.get("inventory_items") or 0), lang)
    value = money(data.get("inventory_value") or 0, lang)
    low = localize_digits(str(data.get("low_stock_count") or 0), lang)
    return pick(
        lang,
        f"तुमच्याकडे {items} माल आहे. इन्व्हेंटरीची खरेदी किंमत {value}. {low} माल कमी स्टॉकमध्ये.",
        f"आपके पास {items} माल है. इन्वेंटरी की खरीद कीमत {value}. {low} माल कम स्टॉक में.",
        f"You have {items} product(s) in stock. Inventory value at purchase cost is {value}; {low} item(s) are low.",
    )


# --------------------------------------------------------------------------- #
# Clarifications and errors
# --------------------------------------------------------------------------- #

def clarification_text(intent: str, missing: list[str], lang: str, entities: dict | None = None) -> str:
    entities = entities or {}
    if intent == "unknown" or not intent:
        return pick(
            lang,
            "मला हे समजले नाही. उदा. 'सृष्टीने एक आटा १२५ रुपयांना घेतला. तिने पैसे दिले.' किंवा 'आजची विक्री किती?'",
            "मैं समझ नहीं पाया. जैसे: 'सृष्टि ने एक आटा 125 रुपये में लिया. उसने पैसे दिए.' या 'आज की बिक्री कितनी है?'",
            "I could not understand that. Try: 'Srishti took one atta for 125 rupees. She paid.' or 'How much sales today?'",
        )
    if "product_choice" in missing or "customer_choice" in missing:
        return pick(
            lang,
            "एकापेक्षा जास्त नावे जुळली. पूर्ण नाव सांगा.",
            "एक से ज़्यादा नाम मिले. पूरा नाम बताइए.",
            "More than one name matches. Please say the full name.",
        )
    if "product" in missing:
        terms = entities.get("unknown_terms") or []
        term = terms[0] if terms else ""
        if intent == "stock_in":
            return pick(
                lang,
                "हा माल इन्व्हेंटरीमध्ये नाही. 'नवीन' म्हणून सांगा किंवा आधी इन्व्हेंटरीमध्ये जोडा.",
                "यह माल इन्वेंटरी में नहीं है. 'नया' कहकर बताइए या पहले इन्वेंटरी में जोड़िए.",
                "That product is not in inventory. Say 'new' to create it, or add it in Inventory first.",
            )
        if term:
            return pick(
                lang,
                f"'{term}' इन्व्हेंटरीमध्ये सापडला नाही. आधी इन्व्हेंटरीमध्ये जोडा, मग पुन्हा सांगा. कोणतीही नोंद जतन केलेली नाही.",
                f"'{term}' इन्वेंटरी में नहीं मिला. पहले इन्वेंटरी में जोड़ें, फिर बताइए. कोई प्रविष्टि दर्ज नहीं हुई.",
                f"I could not find '{term}' in inventory. Add it in Inventory first, then repeat the command. Nothing was saved.",
            )
        return pick(
            lang,
            "कोणता माल विकला? मालाचे नाव सांगा. कोणतीही नोंद जतन केलेली नाही.",
            "कौन सा माल बेचा? माल का नाम बताइए. कोई प्रविष्टि दर्ज नहीं हुई.",
            "Which product was sold? Please say the product name. Nothing was saved.",
        )
    if "price_basis" in missing:
        return pick(
            lang,
            "ही किंमत प्रति नग आहे की एकूण? स्पष्ट सांगा, म्हणजे चुकीची नोंद होणार नाही.",
            "यह कीमत प्रति यूनिट है या कुल? साफ़ बताइए, ताकि गलत प्रविष्टि न हो.",
            "Is that price per unit or the total? Please say which, so the bill is recorded correctly.",
        )
    if "total_conflict" in missing:
        stated = money(entities.get("stated_total") or 0, lang)
        computed = money(entities.get("computed_total") or 0, lang)
        return pick(
            lang,
            f"तुम्ही एकूण {stated} म्हणालात, पण मालाची बेरीज {computed} होते. कोणती रक्कम बरोबर आहे?",
            f"आपने कुल {stated} कहा, लेकिन माल का जोड़ {computed} है. कौन सी रकम सही है?",
            f"You said the total is {stated}, but the item prices add up to {computed}. Which amount is correct?",
        )
    if "price_type" in missing:
        return pick(
            lang,
            "ही किंमत खरेदीची आहे की विक्रीची? 'खरेदी किंमत' किंवा 'विक्री किंमत' असे सांगा.",
            "यह कीमत खरीद की है या बिक्री की? 'खरीद कीमत' या 'बिक्री कीमत' बताइए.",
            "Is that the purchase price or the selling price? Please say which.",
        )
    if "price_conflict" in missing:
        return pick(
            lang,
            "खरेदी किंमत विक्री किमतीपेक्षा जास्त आहे. कृपया दोन्ही किमती पुन्हा सांगा.",
            "खरीद कीमत बिक्री कीमत से ज़्यादा है. कृपया दोनों कीमतें फिर बताइए.",
            "The purchase price is higher than the selling price. Please repeat both prices.",
        )
    if "unit" in missing:
        mismatch = entities.get("unit_mismatch") or {}
        product_unit = mismatch.get("product_unit", "")
        return pick(
            lang,
            f"हा माल {product_unit} मध्ये ठेवला जातो. कृपया {product_unit} मध्ये प्रमाण सांगा.",
            f"यह माल {product_unit} में रखा जाता है. कृपया {product_unit} में मात्रा बताइए.",
            f"This product is tracked in {product_unit}. Please say the quantity in {product_unit}.",
        )
    if "quantity" in missing:
        return pick(
            lang,
            "किती प्रमाण? उदा. '३ किलो साखर' किंवा '१५ बाटल्या'.",
            "कितनी मात्रा? जैसे: '3 किलो चीनी' या '15 बोतलें'.",
            "How much quantity? For example: '3 kg sugar' or '15 bottles'.",
        )
    if "customer" in missing:
        return pick(
            lang,
            "ग्राहकाचे नाव समजले नाही. उदा. 'प्रेमने ५००० रुपयांचा माल उधार घेतला'.",
            "ग्राहक का नाम समझ नहीं आया. जैसे: 'प्रेम ने 5000 रुपये का माल उधार लिया'.",
            "I could not catch the customer's name. For example: 'Prem took 5000 rupees of groceries on udhaar'.",
        )
    if "amount" in missing:
        return pick(
            lang,
            "रक्कम सांगा. उदा. 'भाडे ५००० रुपये'.",
            "रकम बताइए. जैसे: 'किराया 5000 रुपये'.",
            "Please say the amount. For example: 'Rent 5000 rupees'.",
        )
    return pick(
        lang,
        "थोडक्यात पुन्हा सांगा.",
        "थोड़ा साफ़ बोलिए.",
        "Please say that again, a little more clearly.",
    )


def failure_text(lang: str, error: str) -> str:
    return pick(
        lang,
        f"माफ करा, नोंद झाली नाही: {error}",
        f"माफ़ करें, दर्ज नहीं हुआ: {error}",
        f"Sorry, it was not recorded: {error}",
    )


def duplicate_text(lang: str) -> str:
    return pick(
        lang,
        "ही नोंद आत्ताच झाली आहे. दुबार नोंद केली नाही.",
        "यह प्रविष्टि अभी दर्ज हो चुकी है. दोबारा दर्ज नहीं की गई.",
        "This entry was just recorded a moment ago, so I did not save it twice.",
    )
