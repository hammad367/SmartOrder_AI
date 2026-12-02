"""
extractor.py - Ollama/Gemma-backed order extraction with an explicit offline fallback.

When use_llm=True and allow_fallback=False, this module MUST either return an
order extracted by the local Ollama model or raise an error. It never silently
switches to the deterministic parser in strict/local-AI verification mode.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

# Load optional local model configuration from this project's .env file.
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")


class ExtractedItem(BaseModel):
    raw_name: str = Field(..., description="Product name as written in the message")
    quantity: float = Field(..., gt=0, description="Numeric quantity explicitly stated")
    unit: str = Field(default="", description="Normalized ordering unit, or empty when not specified")

    @field_validator("unit", mode="before")
    @classmethod
    def _coerce_none_unit(cls, value: object) -> object:
        """Treat JSON null from local models as an unspecified (empty) unit."""
        return "" if value is None else value


class ExtractedOrder(BaseModel):
    customer_name: Optional[str] = Field(default=None, description="Customer name only if explicitly stated")
    items: List[ExtractedItem] = Field(default_factory=list)


UNIT_MAP = {
    "carton": "carton", "cartons": "carton", "ctn": "carton", "ctns": "carton",
    "kg": "kg", "kilo": "kg", "kilos": "kg", "kilogram": "kg", "kilograms": "kg",
    "g": "g", "gram": "g", "grams": "g",
    "l": "litre", "liter": "litre", "liters": "litre", "litre": "litre", "litres": "litre",
    "ml": "ml",
    "pack": "pack", "packs": "pack", "packet": "pack", "packets": "pack", "pkt": "pack", "pkts": "pack", "pk": "pack",
    "dozen": "dozen", "dozens": "dozen", "dzn": "dozen", "dz": "dozen", "darjan": "dozen",
    "bag": "bag", "bags": "bag", "bg": "bag", "bori": "bag",
    "bottle": "bottle", "bottles": "bottle", "btl": "bottle", "bott": "bottle",
    "tub": "tub", "tubs": "tub", "loaf": "loaf", "loaves": "loaf",
    "bar": "bar", "bars": "bar", "tube": "tube", "tubes": "tube",
    "jar": "jar", "jars": "jar", "box": "box", "boxes": "box", "bx": "box",
    "crate": "crate", "crates": "crate", "crt": "crate", "bundle": "bundle", "bundles": "bundle", "bdl": "bundle",
}

# These are package/counting units. If one appears in the extracted product
# phrase (e.g. "milk carton") it takes precedence over a content-size unit
# the small model may have extracted (e.g. "litre").
PACKAGE_UNITS = {
    "carton", "pack", "dozen", "bag", "bottle", "tub", "loaf", "bar",
    "tube", "jar", "box", "crate", "bundle",
}

# Content-size units should not replace a clearly stated package/counting unit.
MEASURE_UNITS = {"kg", "g", "litre", "ml"}

ROMAN_NUMBERS = {
    "aik": 1, "ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3,
    "char": 4, "four": 4, "paanch": 5, "panch": 5, "five": 5,
    "che": 6, "chhe": 6, "six": 6, "saat": 7, "seven": 7,
    "aath": 8, "eight": 8, "nau": 9, "nine": 9, "das": 10, "ten": 10,
}

KNOWN_UNITS_PATTERN = "|".join(sorted(UNIT_MAP.keys(), key=len, reverse=True))
NUM_WORDS_PATTERN = "|".join(sorted(ROMAN_NUMBERS.keys(), key=len, reverse=True))
QTY_PATTERN = rf"(?:\d+(?:\.\d+)?|{NUM_WORDS_PATTERN})"


def _normalize_unit(raw_unit: str) -> str:
    value = raw_unit.strip().lower()
    return UNIT_MAP.get(value, value)


def _parse_quantity(token: str) -> float:
    low = token.strip().lower()
    if low in ROMAN_NUMBERS:
        return float(ROMAN_NUMBERS[low])
    return float(low)


def _package_unit_in_name(raw_name: str) -> str:
    """Return an explicitly written package unit contained in a product phrase."""
    words = re.findall(r"[a-z]+", raw_name.lower())
    for word in words:
        normalized = _normalize_unit(word)
        if normalized in PACKAGE_UNITS:
            return normalized
    return ""


def _recover_explicit_unit_from_message(message: str, item: ExtractedItem) -> str:
    """Recover an abbreviated unit only when it is explicit beside this item.

    Example: source text "1 pk sooper" + extracted raw_name "sooper" -> "pack".
    This deliberately does not infer units from the product catalogue.
    """
    raw_name = item.raw_name.strip()
    if not raw_name:
        return ""

    # Match the model's product phrase as a whole, allowing flexible whitespace.
    name_pattern = r"\s+".join(re.escape(part) for part in raw_name.split())
    unit_pattern = "|".join(
        re.escape(alias) for alias in sorted(UNIT_MAP.keys(), key=len, reverse=True)
    )
    quantity_text = format(item.quantity, "g")
    pattern = re.compile(
        rf"(?<!\w){re.escape(quantity_text)}\s*(?P<unit>{unit_pattern})\s+(?:of\s+)?{name_pattern}(?!\w)",
        flags=re.IGNORECASE,
    )
    match = pattern.search(message)
    if match:
        return _normalize_unit(match.group("unit"))
    return ""


def _fallback_extract(message: str) -> ExtractedOrder:
    """Deterministic parser used only when offline mode is selected or fallback is allowed."""
    cleaned = re.sub(r"\s+", " ", message)
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"\b(one-litre|one-kilo|1-litre|1-kilo)\b", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(rf"(\d+(?:\.\d+)?)({KNOWN_UNITS_PATTERN})\b", r"\1 \2", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(
        r"\b(aur|and|of|please|plz|send|deliver|bhej|bhejo|bhejwa|bhejna|dein|dena|do|kar|chahiye|urgent|aaj|ke|liye|salam|bro|ko|order|for|to|need|needs)\b",
        " , ", cleaned, flags=re.IGNORECASE,
    )
    token_regex = re.compile(
        rf"\b(?P<qty>{QTY_PATTERN})\s+(?:(?P<unit>{KNOWN_UNITS_PATTERN})\b\s*)?(?:,\s*)?(?P<name>[a-zA-Z][a-zA-Z\s&'-]*?)(?=\s*(?:,|\.|;|\n|$|\b(?:{QTY_PATTERN})\b))",
        re.IGNORECASE,
    )
    items: List[ExtractedItem] = []
    for match in token_regex.finditer(cleaned):
        qty = _parse_quantity(match.group("qty"))
        raw_unit = match.group("unit") or ""
        unit = _normalize_unit(raw_unit) if raw_unit else ""
        name = re.sub(r"\s+", " ", match.group("name")).strip(" ,.-")
        if name:
            if not unit:
                last_word = name.split()[-1].lower()
                if last_word in UNIT_MAP:
                    unit = _normalize_unit(last_word)
            items.append(ExtractedItem(raw_name=name, quantity=qty, unit=unit))
    return ExtractedOrder(customer_name=None, items=items)


SYSTEM_PROMPT = """
You extract wholesale grocery orders from Pakistani WhatsApp messages.
Messages may be in English, Roman Urdu, abbreviations, spelling variations, or mixed language.
Return ONLY a JSON object with keys customer_name and items.
customer_name must be a string only when a name is explicitly present; otherwise null.
Each item must contain raw_name, quantity, and unit.
Convert clear number words such as aik=1, do=2, teen=3, char=4, paanch=5 into numbers.
Keep raw_name close to the wording in the message. Do not invent or choose a brand.

UNIT RULES:
- Extract the ORDERING/PACKAGE unit, not the product's content size.
- "3 one-litre milk cartons" means quantity=3, unit="carton". "one-litre" describes the size, not the ordering unit.
- "2 one-kilo yogurt tubs" means quantity=2, unit="tub". "one-kilo" describes the size, not the ordering unit.
- "2 bread loaves" means quantity=2, unit="loaf".
- "2 kg sugar" means quantity=2, unit="kg" because kg is the actual ordering unit here.
- Understand explicit abbreviations: pk/pkt/packet/packets=pack; btl/bott/bottle/bottles=bottle;
  dz/dzn/dozen=dozen; ctn/carton/cartons=carton; bg/bag/bags=bag.
- Example: "1 pk sooper" => raw_name="sooper", quantity=1, unit="pack".
- Example: "1 btl oil" => raw_name="oil", quantity=1, unit="bottle".
- Example: "2kg masor dal" => raw_name="masor dal", quantity=2, unit="kg".
- If a unit is not stated, use an empty string. Never guess a missing unit from a product.
- If a product phrase is ambiguous (for example, "chai" without a brand), preserve the generic phrase; do not select a brand.
- Do not calculate prices or totals. Do not add products that were not ordered.
- If there are no order items, return an empty items array.
""".strip()


def _extract_with_ollama(message: str) -> ExtractedOrder:
    """Call the locally running Ollama server and validate its JSON response."""
    try:
        from ollama import chat
    except ImportError as exc:
        raise RuntimeError("Ollama Python package is missing. Install it with: python -m pip install ollama") from exc

    model = os.getenv("OLLAMA_MODEL", "gemma2:2b").strip() or "gemma2:2b"
    response = chat(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Extract this order exactly. Pay special attention to explicit abbreviations and package units:\n{message}"},
        ],
        format="json",
        options={"temperature": 0},
        stream=False,
    )
    raw_json = response.message.content
    if not raw_json:
        raise ValueError("Ollama returned an empty response.")
    parsed = ExtractedOrder.model_validate_json(raw_json)

    for item in parsed.items:
        if item.unit:
            item.unit = _normalize_unit(item.unit)

        # Correction 1: if the model extracted a content-size unit but its own
        # product phrase explicitly includes the ordering package (e.g. "milk carton"),
        # prefer that package unit.
        package_unit = _package_unit_in_name(item.raw_name)
        if package_unit and item.unit in MEASURE_UNITS:
            item.unit = package_unit

        # Correction 2: if the model omitted an explicitly written abbreviated
        # unit beside the product (e.g. "1 pk sooper"), recover that exact unit.
        if not item.unit:
            recovered = _recover_explicit_unit_from_message(message, item)
            if recovered:
                item.unit = recovered

    return parsed


def extract_order(
    message: str,
    use_llm: bool = True,
    *,
    allow_fallback: bool = True,
    provider: str = "ollama",
) -> ExtractedOrder:
    """Extract an order using local Ollama or the deterministic offline parser.

    - use_llm=False: always use the deterministic parser; no model call is made.
    - use_llm=True, provider='ollama': call the local Ollama model.
    - allow_fallback=False: raise on Ollama failure instead of hiding it with fallback.
    """
    if not message.strip():
        raise ValueError("Order message is empty.")
    if not use_llm:
        return _fallback_extract(message)
    if provider.lower() != "ollama":
        raise ValueError("Unsupported provider. This version uses provider='ollama' or use_llm=False.")

    try:
        return _extract_with_ollama(message)
    except Exception as exc:
        if allow_fallback:
            return _fallback_extract(message)
        raise RuntimeError(
            f"Ollama local extraction failed ({type(exc).__name__}): {exc}. "
            "Check that Ollama is running and the selected model is installed."
        ) from exc
