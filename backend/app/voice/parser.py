"""Deterministic multilingual command parser.

Pipeline position:
    transcript -> normalise -> intent -> entities -> product/customer matching
    -> validation (``missing``) -> voice service executes against the database.

Supported intents
-----------------
Writes:
    create_sale (single or multiple products, paid / partial / udhaar / aggregate)
    record_expense (one or many expenses in one sentence)
    stock_purchase (new or existing product, purchase & selling price, units)
    repayment (single or split cash + UPI)
Reads:
    query_sales, query_customer_sales, query_due, query_expense, query_profit,
    query_top_products, query_pending_customers, query_inventory, report

The parser never touches the database and never invents a product or price.
Anything uncertain is returned in ``missing`` so the assistant can ask.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Iterable, Optional

from .normalizer import (
    CURRENCY_TOKENS,
    STOPWORDS,
    UNIT_WORDS,
    WORD_NUMBERS,
    convert_quantity,
    extract_money,
    normalize,
    number_positions,
    tokenize,
)

# --------------------------------------------------------------------------- #
# Vocabulary
# --------------------------------------------------------------------------- #

SALE_VERBS = [
    "took", "take", "bought", "buy", "purchased", "purchase", "sold", "sell",
    "gave", "bought", "घेतले", "घेतला", "घेतली", "घेतलं", "विकले", "विकली",
    "विकला", "दिले", "दिली", "दिला", "बेचा", "बेची", "बेच", "लिया", "लिए",
    "खरीदा", "खरीदी", "बेच दिया",
]
SALE_WORDS = ["sale", "sales", "bikri", "vikri", "विक्री", "बिक्री", "sold", "sell"]
CREDIT_CUES = [
    "udhaar", "udhar", "udhari", "credit", "on credit", "unpaid", "क्रेडिट",
    "उधार", "उधारी", "उधारीवर", "उधारीचे", "कर्ज", "कर्जाऊ", "बाकी", "बाकीवर",
]
REPAY_STRONG = [
    "towards", "previous", "paid back", "pay back", "repay", "repaid",
    "repayment", "settled", "फेडले", "फेडली", "चुकाया", "चुकाई", "चुकता",
    "वसुली", "जमा", "भरले", "भरली", "वापस किया", "दे दिया", "भर दिया",
]
PAID_WORDS = [
    "paid", "pay", "दिले", "दिली", "दिला", "दिए", "दिया", "भरले", "भरली",
    "जमा", "चुकाया", "दिया",
]
CASH_WORDS = ["cash", "रोख", "नगद", "कॅश", "कैश"]
UPI_WORDS = ["upi", "gpay", "google pay", "phonepe", "phone pe", "paytm", "online", "digital", "डिजिटल", "यूपीआय"]
CARD_WORDS = ["card", "कार्ड", "debit", "credit card"]
STOCK_WORDS = [
    "stock", "inventory", "स्टॉक", "स्टॉकमध्ये", "भंडार", "इन्व्हेंटरी", "साठा", "साठ्यात",
]
STOCK_ADD_WORDS = [
    "add", "arrived", "arrive", "received", "receive", "new", "purchase", "bought",
    "जोडा", "जोड", "आले", "आला", "नवीन", "नया", "मिळाला", "मिला", "भरा", "खरेदी",
]
EXPENSE_WORDS = [
    "expense", "expenses", "spent", "spend", "खर्च", "खर्चा", "खर्चात", "kharch",
    "kharcha",
]
QUESTION_WORDS = [
    "how much", "how many", "what", "which", "किती", "कितना", "कितनी", "केवढ",
    "कौन", "कुण", "काय", "क्या", "show", "give", "tell", "दाखव", "सांग", "बताओ",
]
REPORT_WORDS = ["report", "summary", "अहवाल", "रिपोर्ट", "सारांश", "हिसाब", "रिपोर्ट"]
PROFIT_WORDS = ["profit", "earn", "earned", "earning", "नफा", "नफ़ा", "कमाई", "मुनाफा", "मुनाफ़ा", "kamai"]
DUE_WORDS = [
    "udhaar", "udhar", "udhari", "outstanding", "balance", "pending", "due",
    "baki", "बाकी", "उधार", "उधारी", "शिल्लक", "बकाया",
]
TOP_WORDS = [
    "best selling", "best-selling", "top product", "top products", "top selling",
    "sold the most", "which products sold", "सर्वाधिक विकले", "सर्वाधिक विकला",
    "सबसे ज़्यादा बिक", "सबसे ज्यादा बिक", "टॉप प्रॉडक्ट",
]
PENDING_CUSTOMER_WORDS = [
    "who owes", "who owe", "still owe", "owes me", "owe me", "pending customers",
    "customers still", "कुणाकडे उधार", "कुणाकडे", "कौन बाकी", "किसका उधार",
    "बाकी असलेले", "ग्राहक बाकी",
]
INVENTORY_QUERY_WORDS = [
    "inventory worth", "inventory value", "stock worth", "stock value",
    "how much stock", "stock do i have", "inventory do i have",
    "स्टॉक किती", "साठा किती", "माल किती", "इन्व्हेंटरी किती",
]

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "Rent": ["rent", "भाडे", "भाडं", "किराया", "किराया"],
    "Electricity": [
        "electricity", "electric", "light bill", "mseb", "mahavitaran",
        "वीज", "विज", "बिजली", "वीज बिल", "बिजली बिल",
    ],
    "Packaging": [
        "packaging", "packing", "carry bags", "carry bag", "bags", "polythene",
        "पॅकिंग", "पैकिंग", "पिशव्या", "पिशवी", "पॉलीथिन", "कॅरी बॅग",
    ],
    "Transport": [
        "transport", "tempo", "delivery", "petrol", "diesel", "freight", "auto",
        "वाहतूक", "टेम्पो", "परिवहन", "डिझेल", "पेट्रोल", "ढुलाई", "भाडं वाहन",
    ],
    "Employee salary": [
        "salary", "wages", "employee", "staff", "worker", "मजुरी", "पगार",
        "वेतन", "कर्मचारी", "सॅलरी",
    ],
    "Maintenance": [
        "maintenance", "repair", "repairs", "servicing", "दुरुस्ती", "मेंटेनन्स",
        "रिपेयर", "मरम्मत",
    ],
    "Other": ["miscellaneous", "misc", "other", "इतर", "अन्य"],
}

CUSTOMER_NAME_ALIASES = {
    "रमेश": "ramesh", "सुरेश": "suresh", "प्रिया": "priya", "अमित": "amit",
    "संजय": "sanjay", "विजय": "vijay", "अनिल": "anil", "सुनील": "sunil",
    "राजेश": "rajesh", "महेश": "mahesh", "दिनेश": "dinesh", "गणेश": "ganesh",
    "पूजा": "pooja", "सुनीता": "sunita", "मीना": "meena", "आशा": "asha",
    "कविता": "kavita", "राहुल": "rahul", "श्रीष्टी": "srishti", "सृष्टी": "srishti",
    "सृष्टि": "srishti", "प्रेम": "prem", "श्रीति": "srishti",
}

PRODUCT_ALIASES: dict[str, list[str]] = {
    "rice": ["तांदूळ", "तांदुळ", "तांदळाचे", "चावल", "tandul", "chawal", "भात"],
    "sugar": ["साखर", "साखरे", "साखरेचे", "साखरेचा", "चीनी", "chini", "sakhar", "shakar"],
    "wheat flour": [
        "गहू", "गव्हाचे पीठ", "गव्हाचे", "आटा", "गेहूं", "atta", "aata",
        "flour", "pith", "maida", "मैदा",
    ],
    "atta": ["आटा", "गहू", "गव्हाचे पीठ", "wheat flour", "aata"],
    "cooking oil": [
        "तेल", "तेलाची", "तेलाचे", "तेलाचा", "refined oil", "tel", "oil",
        "edible oil", "सरसों तेल", "खाद्य तेल",
    ],
    "edible oil": ["तेल", "तेलाचे", "cooking oil", "oil", "खाद्य तेल"],
    "baking soda": ["बेकिंग सोडा", "खाने का सोडा", "मीठा सोडा", "soda", "meetha soda"],
    "biscuits": ["बिस्किट", "बिस्किटे", "बिस्किटांचे", "बिस्कीट", "biscuit", "बिस्कुट"],
    "tea powder": ["चहा", "चहापावडर", "चहाची", "चाय", "चायपत्ती", "chaha", "tea", "chai"],
    "milk": ["दूध", "दुधाचे", "दुधाची", "dudh", "doodh"],
    "salt": ["मीठ", "नमक", "salt"],
    "dal": ["डाळ", "डाळीचे", "दाल", "dal", "toor"],
    "soap": ["साबण", "साबुन", "soap"],
    "shampoo": ["शॅम्पू", "शैम्पू", "shampoo"],
    "matchbox": ["जुळणी", "माचिस", "matchbox"],
    "sprite": ["स्प्राइट", "sprite"],
}

GENERIC_PRODUCT_WORDS = {
    "groceries", "grocery", "items", "item", "goods", "things", "products", "product",
    "sale", "sales", "stuff", "order", "सामान", "किराणा", "माल", "वस्तू", "जिन्नस",
}
PRICE_CUES = ["price", "rate", "किंमत", "किमत", "दर", "mrp"]
PURCHASE_CUES = ["purchase", "cost", "buy", "खरेदी", "लागत", "खरेदी किंमत"]
SELLING_CUES = ["selling", "sell", "विक्री", "विक्री किंमत", "बिक्री"]
DATE_YESTERDAY = {"काल", "कालच", "कल", "yesterday"}
CATEGORY_LABEL_HINTS = {kw for words in CATEGORY_KEYWORDS.values() for kw in words}
PRODUCT_UNIT_DEFAULT = "pcs"


@dataclass
class ParseResult:
    intent: str = "unknown"
    confidence: float = 0.0
    entities: dict = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)
    matched_product: dict | None = None
    matched_customer: dict | None = None

    @property
    def understood(self) -> bool:
        return self.intent != "unknown" and not self.missing

    def to_dict(self) -> dict:
        return {
            "intent": self.intent,
            "confidence": round(self.confidence, 2),
            "entities": self.entities,
            "missing": list(self.missing),
            "understood": self.understood,
        }


# --------------------------------------------------------------------------- #
# Matching helpers
# --------------------------------------------------------------------------- #

def _has(text: str, words: Iterable[str]) -> bool:
    for word in words:
        if word != word.strip():
            if word in text:
                return True
        elif re.search(r"[\u0900-\u097F]", word):
            if word in text:
                return True
        elif re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", text):
            return True
    return False


def _form_tokens(form: str) -> list[str]:
    return tokenize(normalize(form))


def _product_forms(product: dict) -> set[str]:
    name = (product.get("name") or "").strip().lower()
    if not name:
        return set()
    forms = {name}
    forms.update(PRODUCT_ALIASES.get(name, []))
    return forms


def _customer_forms(customer: dict) -> set[str]:
    name = (customer.get("name") or "").strip().lower()
    if not name:
        return set()
    forms = {name}
    canonical = CUSTOMER_NAME_ALIASES.get(name, name)
    for alias, canon in CUSTOMER_NAME_ALIASES.items():
        if canon == canonical:
            forms.add(alias)
    return forms


def _match_customers(text: str, customers: list[dict]) -> list[dict]:
    matches: list[dict] = []
    for customer in customers:
        best_len = 0
        for form in _customer_forms(customer):
            if form and _has(text, [form]):
                best_len = max(best_len, len(form))
        if best_len:
            matches.append({**customer, "_match_len": best_len})
    matches.sort(key=lambda c: c["_match_len"], reverse=True)
    return matches


def _find_sequences(tokens: list[str], sequence: list[str]) -> list[int]:
    if not sequence:
        return []
    size = len(sequence)
    return [
        index
        for index in range(0, len(tokens) - size + 1)
        if tokens[index : index + size] == sequence
    ]


def _product_matches(tokens: list[str], products: list[dict]) -> list[dict]:
    raw: list[tuple[int, int, int, dict]] = []
    for product in products:
        for form in _product_forms(product):
            sequence = _form_tokens(form)
            for start in _find_sequences(tokens, sequence):
                raw.append((start, start + len(sequence), len(sequence), product))
    # Longest form first so "edible oil" wins over "oil".
    raw.sort(key=lambda row: (-row[2], row[0]))
    chosen: list[tuple[int, int, int, dict]] = []
    for start, end, length, product in raw:
        if any(start < other_end and end > other_start for other_start, other_end, _, _ in chosen):
            continue
        chosen.append((start, end, length, product))
    chosen.sort(key=lambda row: row[0])
    return [
        {"start": start, "end": end, "product": product,
         "selling_price_paise": int(product.get("selling_price_paise") or 0)}
        for start, end, _, product in chosen
    ]


def _is_currency(tokens: list[str], index: int) -> bool:
    # A number sitting directly next to a unit word is a quantity, never money,
    # even if a currency word happens to be nearby (e.g. "125 rupees, 15 bottles").
    for offset in (-1, 1):
        neighbour = index + offset
        if 0 <= neighbour < len(tokens) and tokens[neighbour] in UNIT_WORDS:
            return False
    for offset in (1, 2, -1):
        neighbour = index + offset
        if 0 <= neighbour < len(tokens) and tokens[neighbour] in CURRENCY_TOKENS:
            return True
    return False


def _number_value(token: str) -> Optional[float]:
    if re.fullmatch(r"\d+(?:\.\d+)?", token):
        value = float(token)
        return int(value) if value.is_integer() else value
    return None


def _quantity_near(tokens: list[str], start: int, end: int, default_unit: str) -> tuple[float, str, bool]:
    """Find quantity + spoken unit around a product mention."""
    for distance in range(1, 5):
        index = start - distance
        if index < 0:
            break
        token = tokens[index]
        if token in UNIT_WORDS:
            unit = UNIT_WORDS[token]
            for number_offset in (1, 2):
                number_index = index - number_offset
                if number_index >= 0:
                    value = _number_value(tokens[number_index])
                    if value is not None and not _is_currency(tokens, number_index):
                        return float(value), unit, False
        value = _number_value(token)
        if value is not None and not _is_currency(tokens, index):
            # A bare number directly before the product ("2 atta").
            if distance == 1 or tokens[index + 1] in UNIT_WORDS:
                return float(value), default_unit, False

    for distance in range(0, 5):
        index = end + distance
        if index >= len(tokens):
            break
        token = tokens[index]
        if token in UNIT_WORDS:
            unit = UNIT_WORDS[token]
            for number_offset in (-1, 1):
                number_index = index + number_offset
                if 0 <= number_index < len(tokens):
                    value = _number_value(tokens[number_index])
                    if value is not None and not _is_currency(tokens, number_index):
                        return float(value), unit, False
        elif distance == 0:
            value = _number_value(token)
            if value is not None and not _is_currency(tokens, index):
                if index + 1 < len(tokens) and tokens[index + 1] in UNIT_WORDS:
                    continue
                return float(value), default_unit, False
    return 1.0, default_unit, True


def _is_total_marker(tokens: list[str], index: int) -> bool:
    for back in (1, 2):
        neighbour = index - back
        if 0 <= neighbour < len(tokens) and tokens[neighbour] in (
            "worth", "total", "किमतीचे", "किमतीचा", "किमतीची", "की", "का"
        ):
            return True
    return False


def _price_near(tokens: list[str], start: int, end: int) -> Optional[float]:
    window = range(max(0, start - 5), min(len(tokens), end + 7))
    candidates: list[tuple[int, float]] = []
    for index in window:
        value = _number_value(tokens[index])
        if value is not None and _is_currency(tokens, index) and not _is_total_marker(tokens, index):
            distance = 0 if start <= index < end else min(abs(index - start), abs(index - end))
            candidates.append((distance, float(value)))
    if not candidates:
        return None
    candidates.sort(key=lambda row: row[0])
    return candidates[0][1]


def _extract_period(text: str) -> str:
    if _has(text, ["last week", "मागील आठवड", "मागील सप्ताह", "पिछले हफ्ते", "पिछले सप्ताह"]):
        return "last_week"
    if _has(text, ["last month", "मागील महिन", "पिछले महीने", "पिछला महीना"]):
        return "last_month"
    if _has(text, ["this week", "weekly", "week", "आठवड", "सप्ताह", "हफ्ते", "हफ़्ते"]):
        return "week"
    if _has(text, ["this month", "monthly", "month", "महिन", "महीने", "महीना"]):
        return "month"
    if any(token in DATE_YESTERDAY for token in tokenize(text)):
        return "yesterday"
    return "today"


def _write_date(text: str) -> date:
    if any(token in DATE_YESTERDAY for token in tokenize(text)):
        return date.today() - timedelta(days=1)
    return date.today()


def _detect_category(text: str) -> Optional[str]:
    scores: list[tuple[int, str]] = []
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if _has(text, [keyword]):
                scores.append((len(keyword), category))
    if not scores:
        return None
    scores.sort(reverse=True)
    return scores[0][1]


def _category_custom(text: str) -> Optional[str]:
    match = re.search(r"(?:custom category|category)\s+([a-z]+)", text)
    if match:
        return match.group(1).title()
    return None


# --------------------------------------------------------------------------- #
# Customer name guessing
# --------------------------------------------------------------------------- #

NAME_SUFFIXES = ("कडून", "ने", "नी", "ला", "च्या", "चे", "ची")
NUMBER_WORD_TOKENS = {word.lower() for word in WORD_NUMBERS}


def _guess_customer_name(raw: str) -> Optional[str]:
    raw_tokens = re.findall(r"[A-Za-z][A-Za-z.]*|[\u0900-\u097F]+", raw)
    for token in raw_tokens:
        lowered = token.lower().strip(".")
        if lowered in STOPWORDS or lowered in CATEGORY_LABEL_HINTS:
            continue
        if lowered in NUMBER_WORD_TOKENS or lowered in UNIT_WORDS:
            continue
        if lowered in SALE_VERBS or lowered in CASH_WORDS or lowered in UPI_WORDS:
            continue
        if any(lowered in words for words in PRODUCT_ALIASES.values()):
            continue
        candidate = token
        for suffix in NAME_SUFFIXES:
            if candidate.endswith(suffix) and len(candidate) > len(suffix) + 1:
                candidate = candidate[: -len(suffix)]
                break
        candidate = candidate.strip(".")
        if len(candidate) < 2 or candidate.lower() in STOPWORDS:
            continue
        if re.fullmatch(r"[A-Za-z]+", candidate):
            if candidate[0].isupper():
                return candidate
            continue
        if re.fullmatch(r"[\u0900-\u097F]+", candidate):
            return candidate
    return None


def _guess_product_name(raw: str, tokens: list[str]) -> Optional[str]:
    raw_tokens = re.findall(r"[A-Za-z][A-Za-z0-9]*|[\u0900-\u097F]+", raw)
    for index, token in enumerate(raw_tokens):
        if token.lower() in ("new", "नवीन", "नया", "नई"):
            for candidate in raw_tokens[index + 1 : index + 4]:
                if candidate.lower() in STOPWORDS:
                    continue
                if candidate.lower() in STOCK_WORDS or candidate.lower() in STOCK_ADD_WORDS:
                    continue
                return candidate.title() if re.fullmatch(r"[A-Za-z]+", candidate) else candidate
    for index, token in enumerate(tokens):
        if token in ("stock", "स्टॉक", "साठा", "भंडार") and index > 0:
            candidate = tokens[index - 1]
            if (
                not re.fullmatch(r"\d+(?:\.\d+)?", candidate)
                and candidate not in STOPWORDS
                and candidate not in UNIT_WORDS
            ):
                return candidate.title()
    for token in raw_tokens:
        if re.fullmatch(r"[A-Za-z]+", token) and token[0].isupper():
            if token.lower() not in STOPWORDS and token.lower() not in CATEGORY_LABEL_HINTS:
                return token
    return None


# --------------------------------------------------------------------------- #
# Payment extraction
# --------------------------------------------------------------------------- #

def _method_at(tokens: list[str]) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for index, token in enumerate(tokens):
        if token in CASH_WORDS:
            found.append((index, "cash"))
        elif token in UPI_WORDS:
            found.append((index, "upi"))
        elif token in CARD_WORDS:
            found.append((index, "card"))
    return found


def _payment_rows(tokens: list[str]) -> list[tuple[str, float]]:
    rows: list[tuple[str, float]] = []
    used: set[int] = set()
    for index, method in _method_at(tokens):
        best: tuple[int, float] | None = None
        for offset in (-1, -2, -3, 1, 2, 3):
            number_index = index + offset
            if number_index in used or not (0 <= number_index < len(tokens)):
                continue
            value = _number_value(tokens[number_index])
            if value is None:
                continue
            if number_index + 1 < len(tokens) and tokens[number_index + 1] in UNIT_WORDS:
                continue
            if best is None or abs(offset) < abs(best[0]):
                best = (offset, float(value))
        if best is not None:
            number_index = index + best[0]
            used.add(number_index)
            rows.append((method, best[1]))
    return rows


def _paid_amount(tokens: list[str]) -> Optional[float]:
    paid_indices = [i for i, token in enumerate(tokens) if token in PAID_WORDS]
    best: tuple[int, float] | None = None
    for paid_index in paid_indices:
        for offset in (-1, -2, 1, 2):
            number_index = paid_index + offset
            if not (0 <= number_index < len(tokens)):
                continue
            value = _number_value(tokens[number_index])
            if value is None:
                continue
            # "paid 100 rupees" states the amount to pay; a price that merely
            # precedes the cue ("40 rupees, paid") does not.
            if offset < 0 and _is_currency(tokens, number_index):
                continue
            if number_index + 1 < len(tokens) and tokens[number_index + 1] in UNIT_WORDS:
                continue
            if best is None or abs(offset) < abs(best[0]):
                best = (offset, float(value))
    return best[1] if best else None


def _stated_total(tokens: list[str]) -> Optional[float]:
    cues = ["worth", "total", "किमतीचे", "किमतीचा", "किमतीची", "की", "का"]
    for index, token in enumerate(tokens):
        if token not in cues:
            continue
        for offset in (-2, -1, 1, 2, 3):
            neighbour = index + offset
            if not (0 <= neighbour < len(tokens)):
                continue
            value = _number_value(tokens[neighbour])
            if value is not None:
                return float(value)
    return None


# --------------------------------------------------------------------------- #
# Intent detection
# --------------------------------------------------------------------------- #

def detect_intent(text: str, tokens: list[str], products: list[dict], customers: list[dict]) -> tuple[str, float]:
    question = _has(text, QUESTION_WORDS) or "?" in text

    if _has(text, REPORT_WORDS):
        return "report", 0.94
    if _has(text, PENDING_CUSTOMER_WORDS):
        return "query_pending_customers", 0.93
    if _has(text, TOP_WORDS):
        return "query_top_products", 0.93
    if question and _has(text, SALE_WORDS) and (
        " to " in text or _has(text, ["ला", "को"])
    ):
        # "How much did I sell to <name>?" must stay a per-customer query even when the
        # name is unknown: the caller then asks for the customer instead of answering
        # with the whole shop's sales.
        return "query_customer_sales", 0.9
    if question and _detect_category(text) and _has(
        text, ["how much", "किती", "कितना", "कितनी", "expense", "spent", "pay", "खर्च", "दिले"]
    ):
        return "query_expense", 0.92
    if question and _has(text, PROFIT_WORDS):
        return "query_profit", 0.93
    if question and _has(text, SALE_WORDS) and _has(
        text, ["how much", "total", "किती", "कितना", "एकूण"]
    ):
        return "query_sales", 0.92
    if question and _has(text, INVENTORY_QUERY_WORDS):
        return "query_inventory", 0.93
    if question and _has(text, STOCK_WORDS):
        return "query_inventory", 0.88
    if question and _has(text, DUE_WORDS):
        return "query_due", 0.92
    if _has(text, STOCK_WORDS) and (
        _has(text, STOCK_ADD_WORDS)
        or _has(text, ["purchase price", "selling price", "खरेदी किंमत", "विक्री किंमत"])
    ):
        return "stock_in", 0.9
    if _has(text, REPAY_STRONG):
        return "repayment", 0.92
    if _detect_category(text) and not question:
        return "expense", 0.9
    if question and _has(text, EXPENSE_WORDS):
        return "query_expense", 0.9
    if _has(text, EXPENSE_WORDS) and not _has(text, SALE_VERBS):
        return "expense", 0.86
    if _has(text, PAID_WORDS) and not _has(text, SALE_VERBS) and not _product_matches(tokens, products):
        return "repayment", 0.84
    if _has(text, SALE_VERBS) or _has(text, SALE_WORDS):
        return "sale", 0.92
    if _has(text, CREDIT_CUES):
        return "sale", 0.86
    return "unknown", 0.2


# --------------------------------------------------------------------------- #
# Write-intent extraction
# --------------------------------------------------------------------------- #

def _match_or_guess_customer(
    raw: str, text: str, customers: list[dict], allow_guess: bool
) -> tuple[Optional[dict], Optional[str], bool, list[str]]:
    missing: list[str] = []
    matches = _match_customers(text, customers)
    if matches:
        if len(matches) > 1 and matches[0]["_match_len"] == matches[1]["_match_len"]:
            missing.append("customer_choice")
        return matches[0], matches[0].get("name"), False, missing
    if allow_guess:
        guessed = _guess_customer_name(raw)
        if guessed:
            return None, guessed, True, missing
    missing.append("customer")
    return None, None, False, missing


def _unknown_sale_noun(
    tokens: list[str], spans: list[tuple[int, int]], products: list[dict]
) -> Optional[str]:
    covered = set()
    for start, end in spans:
        covered.update(range(start, end))
    product_tokens = {
        token
        for product in products
        for form in _product_forms(product)
        for token in _form_tokens(form)
    }
    verb_indices = [i for i, token in enumerate(tokens) if token in SALE_VERBS]
    for verb_index in verb_indices:
        for index in range(verb_index + 1, min(len(tokens), verb_index + 6)):
            token = tokens[index]
            if index in covered:
                return None
            if (
                re.fullmatch(r"\d+(?:\.\d+)?", token)
                or token in UNIT_WORDS
                or token in STOPWORDS
                or token in CURRENCY_TOKENS
                or token in CREDIT_CUES
                or token in GENERIC_PRODUCT_WORDS
                or token in product_tokens
            ):
                continue
            return token
    return None


def _sale_line_items(
    text: str, products: list[dict]
) -> tuple[list[dict], list[str], bool, int]:
    """Extract one line per product, scoped to its comma/and clause."""
    items: list[dict] = []
    missing: list[str] = []
    price_basis_ambiguous = False
    computed_paise = 0

    for clause in _split_clauses(text):
        clause_tokens = tokenize(clause)
        matches = _product_matches(clause_tokens, products)
        for match in matches:
            product = match["product"]
            product_unit = (product.get("unit") or PRODUCT_UNIT_DEFAULT).lower()
            quantity, spoken_unit, _ = _quantity_near(
                clause_tokens, match["start"], match["end"], product_unit
            )
            if quantity <= 0:
                missing.append("quantity")
                continue
            converted = convert_quantity(quantity, spoken_unit, product_unit)
            if converted is None:
                missing.append("unit")
                if "unit_mismatch" not in missing:
                    missing.append("unit_mismatch")
                continue
            price = _price_near(clause_tokens, match["start"], match["end"])
            unit_price = None
            if price is not None:
                if converted == 1:
                    unit_price = price
                else:
                    price_basis_ambiguous = True
            price_paise = (
                int(round(unit_price * 100))
                if unit_price is not None
                else int(product.get("selling_price_paise") or 0)
            )
            computed_paise += int(round(price_paise * converted))
            items.append(
                {
                    "product_id": product.get("id"),
                    "product_name": product.get("name"),
                    "quantity": converted,
                    "unit": product_unit,
                    "spoken_unit": spoken_unit,
                    "unit_price": unit_price,
                    "price_from_db": unit_price is None,
                }
            )

    merged: dict[int, dict] = {}
    for item in items:
        key = item["product_id"]
        if key in merged:
            merged[key]["quantity"] = round(merged[key]["quantity"] + item["quantity"], 3)
        else:
            merged[key] = item
    return list(merged.values()), missing, price_basis_ambiguous, computed_paise


def _unknown_sale_noun_in_clauses(
    text: str, products: list[dict], customers: list[dict]
) -> Optional[str]:
    customer_tokens = {
        token
        for customer in customers
        for form in _customer_forms(customer)
        for token in _form_tokens(form)
    }
    for clause in _split_clauses(text):
        clause_tokens = tokenize(clause)
        if _product_matches(clause_tokens, products):
            continue
        if _has(clause, GENERIC_PRODUCT_WORDS):
            continue
        verb_positions = [i for i, t in enumerate(clause_tokens) if t in SALE_VERBS]
        start = verb_positions[0] + 1 if verb_positions else 0
        for token in clause_tokens[start:]:
            if (
                re.fullmatch(r"\d+(?:\.\d+)?", token)
                or token in UNIT_WORDS
                or token in STOPWORDS
                or token in CURRENCY_TOKENS
                or token in CREDIT_CUES
                or token in GENERIC_PRODUCT_WORDS
                or token in customer_tokens
            ):
                continue
            return token
    return None


def _extract_sale(raw: str, text: str, tokens: list[str], products: list[dict], customers: list[dict]) -> ParseResult:
    result = ParseResult(intent="sale", confidence=0.92)
    day = _write_date(text)
    entities = result.entities
    entities["date"] = day.isoformat()
    missing: list[str] = []

    credit = _has(text, CREDIT_CUES)
    paid_rows = _payment_rows(tokens)
    paid_amount = _paid_amount(tokens)
    methods = [method for method, _ in paid_rows]
    if not methods:
        # "... and paid cash" names the method without repeating an amount.
        spoken_methods = {method for _, method in _method_at(tokens)}
        if len(spoken_methods) == 1:
            methods = list(spoken_methods)
    payment_method = methods[0] if len(set(methods)) == 1 else ("mixed" if methods else "unspecified")

    items, item_missing, price_basis_ambiguous, computed_paise = _sale_line_items(text, products)
    if item_missing:
        missing.extend(item_missing)
        unit_match = None
        for clause in _split_clauses(text):
            clause_tokens = tokenize(clause)
            for match in _product_matches(clause_tokens, products):
                product_unit = (match["product"].get("unit") or PRODUCT_UNIT_DEFAULT).lower()
                quantity, spoken_unit, _ = _quantity_near(
                    clause_tokens, match["start"], match["end"], product_unit
                )
                if convert_quantity(quantity, spoken_unit, product_unit) is None:
                    unit_match = {
                        "product_unit": product_unit,
                        "spoken_unit": spoken_unit,
                        "product_name": match["product"].get("name"),
                    }
                    break
            if unit_match:
                break
        if unit_match:
            entities["unit_mismatch"] = unit_match
        missing = [m for m in missing if m != "unit_mismatch"]

    stated_total = _stated_total(tokens)
    unknown = _unknown_sale_noun_in_clauses(text, products, customers)
    generic = _has(text, GENERIC_PRODUCT_WORDS)

    if unknown and not generic:
        missing.append("product")
        entities["unknown_terms"] = [unknown.title()]
    if price_basis_ambiguous:
        missing.append("price_basis")
    if stated_total is not None and items and abs(computed_paise - int(round(stated_total * 100))) > 100:
        missing.append("total_conflict")
        entities["stated_total"] = stated_total
        entities["computed_total"] = computed_paise / 100

    # Payment plan.
    explicit_paid = paid_amount
    split_paid = sum(amount for _, amount in paid_rows)
    paid = max(explicit_paid or 0.0, split_paid)
    total_reference = stated_total if stated_total is not None else computed_paise / 100
    if credit:
        status = "paid" if total_reference and paid >= total_reference else ("partial" if paid > 0 else "unpaid")
    else:
        status = "paid"
    if not credit and paid > 0:
        # A stated amount smaller than the bill means the rest stays on credit.
        if total_reference and paid + 0.01 < total_reference:
            status = "partial"
            credit = True

    total = stated_total if stated_total is not None and not items else (computed_paise / 100 if items else stated_total)
    if not items and total is None:
        total = extract_money(tokens)
        if total is None:
            missing.append("amount")
    if items and total is None:
        total = computed_paise / 100

    # A paid utterance with no product and no amount is a repayment, not a sale.
    if (
        not items
        and unknown is None
        and not _has(text, SALE_VERBS)
        and not _has(text, SALE_WORDS)
        and not generic
    ):
        missing.append("product")

    if status in ("unpaid", "partial"):
        customer_required = True
    else:
        customer_required = False

    customer, customer_name, new_customer, customer_missing = _match_or_guess_customer(
        raw, text, customers, allow_guess=True
    )
    if customer_missing and (customer_required or customer is not None or customer_name):
        missing.extend([m for m in customer_missing if m not in missing])
    elif customer_missing and not items and not generic:
        missing.extend([m for m in customer_missing if m not in missing])

    entities.update(
        {
            "customer_id": customer.get("id") if customer else None,
            "customer_name": customer_name,
            "new_customer": new_customer,
            "items": items,
            "total": total,
            "amount": total,
            "amount_paid": paid if (credit or paid > 0) else None,
            "payments": [{"method": method, "amount": amount} for method, amount in paid_rows],
            "payment_method": payment_method,
            "payment_status": status,
            "credit": credit,
            "unknown_terms": entities.get("unknown_terms", []),
        }
    )
    result.missing = sorted(set(missing))
    result.matched_customer = customer
    result.confidence = 0.55 if result.missing else 0.92
    return result


def _extract_repayment(raw: str, text: str, tokens: list[str], customers: list[dict]) -> ParseResult:
    result = ParseResult(intent="repayment", confidence=0.9)
    entities = result.entities
    entities["date"] = _write_date(text).isoformat()
    missing: list[str] = []

    customer, customer_name, new_customer, customer_missing = _match_or_guess_customer(
        raw, text, customers, allow_guess=True
    )
    if customer_missing:
        missing.extend(customer_missing)
    entities["customer_id"] = customer.get("id") if customer else None
    entities["customer_name"] = customer_name
    entities["new_customer"] = new_customer

    rows = _payment_rows(tokens)
    amount = sum(value for _, value in rows)
    if amount <= 0:
        single = _paid_amount(tokens) or extract_money(tokens)
        if single:
            rows = [("unspecified", float(single))]
            amount = float(single)
    if amount <= 0:
        missing.append("amount")
    entities["amount"] = amount or None
    entities["payments"] = [{"method": method, "amount": value} for method, value in rows]
    entities["payment_method"] = rows[0][0] if len(rows) == 1 else ("mixed" if rows else "unspecified")

    result.missing = sorted(set(missing))
    result.matched_customer = customer
    result.confidence = 0.5 if result.missing else 0.9
    return result


def _split_clauses(text: str) -> list[str]:
    parts = re.split(r",| and | आणि | और ", text)
    return [part.strip() for part in parts if part.strip()]


def _extract_expense(raw: str, text: str, tokens: list[str]) -> ParseResult:
    result = ParseResult(intent="expense", confidence=0.9)
    entities = result.entities
    entities["date"] = _write_date(text).isoformat()
    expenses: list[dict] = []
    missing: list[str] = []

    clauses = _split_clauses(text)
    for clause in clauses:
        category = _detect_category(clause) or _category_custom(clause)
        clause_tokens = tokenize(clause)
        amount = extract_money(clause_tokens)
        if category is None and amount is None:
            continue
        if amount is None:
            missing.append("amount")
            continue
        expenses.append({"category": category or "Other", "amount": float(amount)})

    if not expenses:
        amount = extract_money(tokens)
        category = _detect_category(text) or _category_custom(text)
        if amount:
            expenses.append({"category": category or "Other", "amount": float(amount)})
        else:
            missing.append("amount")

    entities["expenses"] = expenses
    entities["amount"] = sum(entry["amount"] for entry in expenses) or None
    entities["category"] = expenses[0]["category"] if len(expenses) == 1 else "Multiple"
    entities["categories"] = [entry["category"] for entry in expenses]
    result.missing = sorted(set(missing))
    result.confidence = 0.5 if result.missing else 0.9
    return result


def _price_after_cue(tokens: list[str], cues: list[str]) -> Optional[float]:
    for index, token in enumerate(tokens):
        if token not in cues:
            continue
        for offset in range(1, 5):
            neighbour = index + offset
            if neighbour >= len(tokens):
                break
            value = _number_value(tokens[neighbour])
            if value is not None:
                return float(value)
    return None


def _extract_stock(raw: str, text: str, tokens: list[str], products: list[dict]) -> ParseResult:
    result = ParseResult(intent="stock_in", confidence=0.9)
    entities = result.entities
    entities["date"] = _write_date(text).isoformat()
    missing: list[str] = []

    matches = _product_matches(tokens, products)
    product = matches[0]["product"] if matches else None
    new_product = False
    product_name = product.get("name") if product else _guess_product_name(raw, tokens)
    if product is None:
        if product_name and _has(text, ["new", "नवीन", "नया", "नई", "arrived", "आले", "आला"]):
            new_product = True
        else:
            missing.append("product")
    if product is None and not product_name:
        missing.append("product")

    quantity, spoken_unit = _quantity_anywhere(tokens)
    if quantity is None or quantity <= 0:
        missing.append("quantity")
        quantity = 0.0

    product_unit = (product.get("unit") if product else spoken_unit) or PRODUCT_UNIT_DEFAULT
    converted = quantity
    if product is not None and spoken_unit and quantity:
        converted = convert_quantity(quantity, spoken_unit, product_unit)
        if converted is None:
            missing.append("unit")
            entities["unit_mismatch"] = {
                "product_unit": product_unit,
                "spoken_unit": spoken_unit,
                "product_name": product_name,
            }
            converted = quantity

    purchase_price = _price_after_cue(tokens, PURCHASE_CUES)
    selling_price = _price_after_cue(tokens, SELLING_CUES)
    stated_value = _stated_total(tokens)

    if purchase_price is None and selling_price is None:
        # A single unlabelled price is ambiguous: purchase or selling?
        if any(
            _number_value(token) is not None and _is_currency(tokens, index)
            for index, token in enumerate(tokens)
        ):
            missing.append("price_type")
    if purchase_price is not None and selling_price is not None and purchase_price > selling_price:
        missing.append("price_conflict")

    entities.update(
        {
            "product_id": product.get("id") if product else None,
            "product_name": product_name,
            "new_product": new_product,
            "quantity": converted,
            "unit": product_unit,
            "spoken_unit": spoken_unit,
            "purchase_price": purchase_price,
            "selling_price": selling_price,
            "stock_value": stated_value,
            "amount": purchase_price,
        }
    )
    result.missing = sorted(set(missing))
    result.matched_product = product
    result.confidence = 0.5 if result.missing else 0.9
    return result


def _quantity_anywhere(tokens: list[str]) -> tuple[Optional[float], Optional[str]]:
    for index, token in enumerate(tokens):
        if token not in UNIT_WORDS:
            continue
        unit = UNIT_WORDS[token]
        for offset in (-1, -2, 1):
            neighbour = index + offset
            if 0 <= neighbour < len(tokens):
                value = _number_value(tokens[neighbour])
                if value is not None and not _is_currency(tokens, neighbour):
                    return float(value), unit
    return None, None


# --------------------------------------------------------------------------- #
# Queries and reports
# --------------------------------------------------------------------------- #

def _extract_query(intent: str, raw: str, text: str, tokens: list[str], products: list[dict], customers: list[dict]) -> ParseResult:
    result = ParseResult(intent=intent, confidence=0.9)
    entities = result.entities
    period = _extract_period(text)
    entities["period"] = period
    entities["date"] = _write_date(text).isoformat()

    if intent in ("query_sales", "query_customer_sales", "query_due"):
        customer, customer_name, _guessed, customer_missing = _match_or_guess_customer(
            raw, text, customers, allow_guess=intent == "query_due"
        )
        entities["customer_id"] = customer.get("id") if customer else None
        entities["customer_name"] = customer_name
        entities["customer_known"] = customer is not None
        if intent == "query_customer_sales" and customer is None:
            # A per-customer sales query needs a customer; typo-prone queries ask.
            result.missing.extend(customer_missing or ["customer"])
        # query_due works with no name at all (shop-wide total), a known name, or an
        # unknown spoken name ("no record"), so it never asks for a clarification.
        result.matched_customer = customer

    if intent == "query_expense":
        category = _detect_category(text)
        entities["category"] = category
        entities["all_expenses"] = category is None

    if intent == "query_inventory":
        matches = _product_matches(tokens, products)
        product = matches[0]["product"] if matches else None
        entities["product_id"] = product.get("id") if product else None
        entities["product_name"] = product.get("name") if product else None
        entities["want_value"] = _has(text, ["worth", "value", "किमती", "किंमत", "मूल्य"])

    if intent == "query_profit":
        entities["period"] = period if period != "today" or _has(text, ["today", "आज"]) else "month"

    if intent == "query_top_products":
        entities["period"] = period if period != "today" else "week"

    if intent == "query_pending_customers":
        entities["period"] = "all"

    result.missing = sorted(set(result.missing))
    result.confidence = 0.5 if result.missing else 0.9
    return result


def _extract_report(text: str) -> ParseResult:
    period = _extract_period(text)
    kind = "daily"
    if period in ("week", "last_week"):
        kind = "weekly"
    elif period in ("month", "last_month"):
        kind = "monthly"
    result = ParseResult(intent="report", confidence=0.94)
    result.entities.update(
        {
            "period": period,
            "report_kind": kind,
            "date": _write_date(text).isoformat(),
        }
    )
    return result


# --------------------------------------------------------------------------- #
# Public entry point
# --------------------------------------------------------------------------- #

def parse_command(text: str, products: list[dict], customers: list[dict]) -> ParseResult:
    raw = text
    normalized = normalize(text)
    tokens = tokenize(normalized)

    intent, confidence = detect_intent(normalized, tokens, products, customers)
    result: ParseResult
    if intent == "unknown":
        return ParseResult(intent="unknown", confidence=0.2)
    if intent == "sale":
        result = _extract_sale(raw, normalized, tokens, products, customers)
    elif intent == "repayment":
        result = _extract_repayment(raw, normalized, tokens, customers)
    elif intent == "expense":
        result = _extract_expense(raw, normalized, tokens)
    elif intent == "stock_in":
        result = _extract_stock(raw, normalized, tokens, products)
    elif intent == "report":
        result = _extract_report(normalized)
    else:
        result = _extract_query(intent, raw, normalized, tokens, products, customers)
    result.confidence = min(result.confidence or confidence, 0.97)
    return result
