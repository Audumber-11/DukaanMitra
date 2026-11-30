"""Normalisation helpers for Marathi / Hindi / English shopkeeper phrases.

This module is deliberately dependency-free and deterministic so it can be
unit-tested and later replaced by an LLM parser without touching the API.
"""

from __future__ import annotations

import re

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

WORD_NUMBERS = {
    # Marathi / Hindi (Devanagari)
    "एक": 1,
    "दोन": 2,
    "दो": 2,
    "तीन": 3,
    "चार": 4,
    "पाच": 5,
    "पांच": 5,
    "सहा": 6,
    "छह": 6,
    "सात": 7,
    "आठ": 8,
    "नऊ": 9,
    "नौ": 9,
    "दहा": 10,
    "दस": 10,
    "अकरा": 11,
    "बारा": 12,
    "पंधरा": 15,
    "पंद्रह": 15,
    "वीस": 20,
    "बीस": 20,
    "पंचवीस": 25,
    "पच्चीस": 25,
    "तीस": 30,
    "चाळीस": 40,
    "चालीस": 40,
    "पन्नास": 50,
    "पचास": 50,
    "साठ": 60,
    "सत्तर": 70,
    "ऐंशी": 80,
    "अस्सी": 80,
    "नव्वद": 90,
    "नब्बे": 90,
    "शंभर": 100,
    "सौ": 100,
    "दोनशे": 200,
    "दोस्तों": 0,  # placeholder removed below
    "तीनशे": 300,
    "चारशे": 400,
    "पाचशे": 500,
    "पाँच सौ": 500,
    # English
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "hundred": 100,
    "thousand": 1000,
}
WORD_NUMBERS.pop("दोस्तों", None)

MULTIPLIERS = {
    "हजार": 1000,
    "हज़ार": 1000,
    "हजार": 1000,
    "thousand": 1000,
    "लाख": 100000,
    "lakh": 100000,
    "lakhs": 100000,
    "सौ": 100,
    "hundred": 100,
}

CURRENCY_TOKENS = {
    "₹",
    "रु",
    "रुपये",
    "रुपया",
    "रुपयांची",
    "रुपयांचे",
    "रुपयांना",
    "रुपयात",
    "रुपयां",
    "रुपय",
    "rupaye",
    "rupay",
    "rupees",
    "rupee",
    "rs",
    "inr",
    "रुपए",
    "रुपया",
}

UNIT_ALIASES = {
    "kg": ["kg", "kgs", "किलो", "किलोग्रॅम", "किलोग्राम", "kilo", "kilos", "किलोचे"],
    "g": ["g", "gram", "grams", "ग्रॅम", "ग्राम"],
    "litre": ["litre", "liter", "litres", "liters", "लिटर", "लीटर", "ltr"],
    "ml": ["ml", "मिली", "मिलीलीटर"],
    "packet": ["packet", "packets", "पॅकेट", "पैकेट", "pkt", "pkts", "पुडी", "पुड़ी"],
    "bottle": ["bottle", "bottles", "बाटली", "बाटल्या", "बोतल", "बोतलें", "बाटल्या"],
    "box": ["box", "boxes", "बॉक्स", "डब्बा", "डिब्बा", "डबा"],
    "dozen": ["dozen", "डझन", "दर्जन"],
    "pcs": ["piece", "pieces", "pcs", "pc", "नग", "पीस"],
    "bag": ["bag", "bags", "बॅग", "बोरी", "बोऱ्या"],
}

UNIT_WORDS: dict[str, str] = {}
for canonical, aliases in UNIT_ALIASES.items():
    for alias in aliases:
        UNIT_WORDS[alias.lower()] = canonical

STOPWORDS = {
    # Marathi / Hindi
    "आज",
    "आजची",
    "आजचा",
    "काल",
    "कालच",
    "उद्या",
    "दुकान",
    "दुकानाचा",
    "दुकानाचे",
    "माझ्या",
    "माझा",
    "माझी",
    "आणि",
    "ने",
    "नी",
    "ला",
    "ना",
    "को",
    "का",
    "की",
    "के",
    "में",
    "मध्ये",
    "कडून",
    "साठी",
    "झाला",
    "झाली",
    "झाले",
    "हुआ",
    "हुई",
    "हुए",
    "घेतले",
    "घेतला",
    "घेतली",
    "घेतले",
    "दिले",
    "दिली",
    "दिला",
    "दिए",
    "दिया",
    "लिए",
    "लिया",
    "तिने",
    "त्याने",
    "त्यांनी",
    "उसने",
    "उन्होंने",
    "पैसे",
    "पैसा",
    "पैसे दिले",
    "परत",
    "जमा",
    "फेडले",
    "भरले",
    "वसुली",
    "नोंद",
    "करा",
    "कर",
    "करून",
    "टाका",
    "जोडा",
    "जोड",
    "भरा",
    "उधार",
    "उधारी",
    "उधारीचे",
    "उधारीची",
    "कर्ज",
    "रुपये",
    "रुपयांची",
    "रुपयांचे",
    "खर्च",
    "खर्चा",
    "विक्री",
    "विकले",
    "बिक्री",
    "स्टॉक",
    "स्टॉकमध्ये",
    "भंडार",
    "किती",
    "एकूण",
    "बाकी",
    "शिल्लक",
    "आहे",
    "है",
    "हैं",
    "था",
    "थी",
    "रोजी",
    "को",
    # English
    "a",
    "an",
    "the",
    "today",
    "yesterday",
    "tomorrow",
    "record",
    "enter",
    "create",
    "register",
    "log",
    "add",
    "update",
    "sale",
    "sales",
    "sold",
    "sell",
    "expense",
    "expenses",
    "spent",
    "spend",
    "credit",
    "udhaar",
    "udhar",
    "udhari",
    "loan",
    "took",
    "take",
    "taken",
    "gave",
    "give",
    "given",
    "paid",
    "pay",
    "repay",
    "repaid",
    "repayment",
    "returned",
    "settled",
    "towards",
    "for",
    "from",
    "to",
    "on",
    "of",
    "in",
    "at",
    "rupees",
    "rupee",
    "rs",
    "inr",
    "stock",
    "inventory",
    "please",
    "shop",
    "store",
    "and",
    "is",
    "was",
    "were",
    "has",
    "have",
    "had",
    "me",
    "my",
    "his",
    "her",
    "he",
    "she",
    "they",
    "it",
    "this",
    "that",
    "new",
    "customer",
    "product",
    "total",
    "overall",
    "now",
    "current",
    "pending",
    "outstanding",
    "due",
    "balance",
    "how",
    "much",
    "many",
    "what",
    "cash",
    "upi",
    "gpay",
    "phonepe",
    "paytm",
    "online",
    "digital",
    "card",
    "paid",
    "purchase",
    "selling",
    "price",
    "rate",
    "arrived",
    "received",
    "worth",
    "report",
    "summary",
    "week",
    "weekly",
    "month",
    "monthly",
    "rent",
    "electricity",
    "packaging",
    "transport",
    "salary",
    "maintenance",
    "expense",
    "sold",
    "most",
    "best",
    "top",
    "owes",
    "owe",
    "still",
    "took",
    "bought",
    "purchased",
    "she",
    "he",
    "they",
}

MERGE_HEAD = re.compile(r"[\u0900-\u097F]+")


def expand_word_numbers(text: str) -> str:
    """Turn 'दोन हजार' / 'two thousand' / 'पाचशे' into digits."""

    def multiplier_repl(match: re.Match[str]) -> str:
        base_raw, mult_raw = match.group(1), match.group(2)
        base = float(base_raw) if base_raw.replace(".", "", 1).isdigit() else WORD_NUMBERS.get(base_raw, 0)
        mult = MULTIPLIERS.get(mult_raw, 1)
        if not base:
            return match.group(0)
        return str(int(base * mult))

    pattern = re.compile(
        r"([\u0900-\u097F]+|\d+(?:\.\d+)?)\s+(हजार|हज़ार|thousand|lakh|लाख|lakhs)\b",
        re.IGNORECASE,
    )
    text = pattern.sub(multiplier_repl, text)

    for word, value in sorted(WORD_NUMBERS.items(), key=lambda kv: -len(kv[0])):
        if word in MULTIPLIERS:
            continue
        if MERGE_HEAD.match(word):
            pattern_word = re.compile(rf"(?<![\u0900-\u097F]){re.escape(word)}(?![\u0900-\u097F])")
        else:
            pattern_word = re.compile(rf"\b{re.escape(word)}\b", re.IGNORECASE)
        text = pattern_word.sub(str(value), text)
    return text


def normalize(text: str) -> str:
    text = text.translate(DEVANAGARI_DIGITS)
    text = text.replace("₹", " ₹ ")
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 2,500 -> 2500
    text = text.replace("।", " ").replace("?", " ").replace("!", " ")
    text = re.sub(r"[;:()\[\]\"“”']", " ", text)
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)
    text = text.lower()
    text = re.sub(r"\s+", " ", text).strip()
    return expand_word_numbers(text)


def tokenize(text: str) -> list[str]:
    return re.findall(r"₹|\d+(?:\.\d+)?|[a-z]+|[\u0900-\u097F]+", text)


def fmt_number(value: float) -> str:
    """Compact quantity text: 5, 5.5, 0.25"""
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.3f}".rstrip("0").rstrip(".")


def number_token_value(token: str) -> float | None:
    if not re.fullmatch(r"\d+(?:\.\d+)?", token):
        return None
    value = float(token)
    return int(value) if value.is_integer() else value


def number_positions(tokens: list[str]) -> list[tuple[int, float]]:
    out: list[tuple[int, float]] = []
    for index, token in enumerate(tokens):
        value = number_token_value(token)
        if value is not None:
            out.append((index, float(value)))
    return out


def unit_positions(tokens: list[str]) -> list[tuple[int, str]]:
    return [(i, UNIT_WORDS[t]) for i, t in enumerate(tokens) if t in UNIT_WORDS]


def contains_currency(tokens: list[str]) -> bool:
    return any(token in CURRENCY_TOKENS for token in tokens)


def extract_money(tokens: list[str]) -> float | None:
    numbers = number_positions(tokens)
    if not numbers:
        return None
    currency_idx = [i for i, token in enumerate(tokens) if token in CURRENCY_TOKENS]
    if currency_idx:
        best = min(
            numbers,
            key=lambda n: min(abs(n[0] - c) for c in currency_idx),
        )
        distance = min(abs(best[0] - c) for c in currency_idx)
        if distance <= 4:
            return best[1]
    unit_idx = {i for i, _ in unit_positions(tokens)}
    candidates = [n for n in numbers if n[0] not in unit_idx and n[0] - 1 not in unit_idx]
    if candidates:
        return max(candidates, key=lambda n: n[1])[1]
    return max(numbers, key=lambda n: n[1])[1]


def extract_quantity(tokens: list[str]) -> tuple[float | None, str | None]:
    numbers = number_positions(tokens)
    if not numbers:
        return None, None
    units = unit_positions(tokens)
    for unit_index, unit in units:
        nearby = [n for n in numbers if abs(n[0] - unit_index) <= 2]
        if nearby:
            best = min(nearby, key=lambda n: abs(n[0] - unit_index))
            return best[1], unit
    return None, None


def convert_quantity(value: float, from_unit: str | None, to_unit: str | None) -> float | None:
    """Convert kg<->g and litre<->ml; return None for incompatible units."""
    if not from_unit or not to_unit or from_unit == to_unit:
        return value
    conversions = {
        ("kg", "g"): 1000.0,
        ("g", "kg"): 0.001,
        ("litre", "ml"): 1000.0,
        ("ml", "litre"): 0.001,
    }
    factor = conversions.get((from_unit, to_unit))
    if factor is None:
        return None
    return round(value * factor, 3)
