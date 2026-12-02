"""
matcher.py - Product catalogue matching and uncertainty detection using RapidFuzz.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from rapidfuzz import fuzz


@dataclass
class CatalogueProduct:
    product_id: str
    product_name: str
    aliases: List[str]
    selling_unit: str
    price: float


@dataclass
class MatchedItem:
    raw_name: str
    quantity: float
    unit: str
    product_id: Optional[str]
    product_name: Optional[str]
    expected_unit: Optional[str]
    unit_price: Optional[float]
    status: str  # "matched" | "needs_review" | "missing_unit" | "unit_mismatch" | "ambiguous" | "unknown"
    confidence: float
    note: str


def load_catalogue(csv_path: str | Path = "data/products.csv") -> List[CatalogueProduct]:
    products: List[CatalogueProduct] = []
    with open(csv_path, mode="r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            aliases = [a.strip().lower() for a in str(row["aliases"]).split(",") if a.strip()]
            aliases.append(str(row["product_name"]).strip().lower())
            products.append(
                CatalogueProduct(
                    product_id=str(row["product_id"]).strip(),
                    product_name=str(row["product_name"]).strip(),
                    aliases=list(dict.fromkeys(aliases)),
                    selling_unit=str(row["selling_unit"]).strip().lower(),
                    price=float(row["price"]),
                )
            )
    return products


def match_item(
    raw_name: str,
    quantity: float,
    unit: str,
    catalogue: List[CatalogueProduct],
) -> MatchedItem:
    query = raw_name.strip().lower()
    norm_unit = unit.strip().lower()

    # 1. Exact alias or product name match
    exact_matches = [p for p in catalogue if query in p.aliases]
    if len(exact_matches) == 1:
        p = exact_matches[0]
        return _evaluate_unit(raw_name, quantity, norm_unit, p, confidence=100.0, is_fuzzy=False)
    if len(exact_matches) > 1:
        return MatchedItem(
            raw_name=raw_name,
            quantity=quantity,
            unit=norm_unit,
            product_id=None,
            product_name=None,
            expected_unit=None,
            unit_price=None,
            status="ambiguous",
            confidence=100.0,
            note=f"Matches multiple products: {', '.join(m.product_name for m in exact_matches)}",
        )

    # 2. Check if single-word query is a generic category word matching multiple products (e.g. "dal", "mirch")
    if " " not in query:
        substring_matches = [
            p for p in catalogue
            if any(query == token for alias in p.aliases for token in alias.split())
        ]
        if len(substring_matches) > 1:
            return MatchedItem(
                raw_name=raw_name,
                quantity=quantity,
                unit=norm_unit,
                product_id=None,
                product_name=None,
                expected_unit=None,
                unit_price=None,
                status="ambiguous",
                confidence=75.0,
                note=f"Ambiguous term '{raw_name}'. Candidates: {', '.join(m.product_name for m in substring_matches[:4])}",
            )

    # 3. Fuzzy matching against all aliases
    scored: List[tuple[CatalogueProduct, float]] = []
    for p in catalogue:
        best_alias_score = max(
            0.5 * fuzz.WRatio(query, alias) + 0.5 * fuzz.ratio(query, alias)
            for alias in p.aliases
        )
        scored.append((p, best_alias_score))

    scored.sort(key=lambda x: x[1], reverse=True)
    top_prod, top_score = scored[0]
    second_score = scored[1][1] if len(scored) > 1 else 0.0

    # Strong fuzzy match (>= 72) and clearly ahead of second best, or >= 80
    if top_score >= 72 and (top_score - second_score >= 5 or top_score >= 82):
        return _evaluate_unit(raw_name, quantity, norm_unit, top_prod, confidence=round(top_score, 1), is_fuzzy=True)

    # Ambiguous fuzzy match (close tie between top 2)
    if top_score >= 65 and (top_score - second_score < 5):
        return MatchedItem(
            raw_name=raw_name,
            quantity=quantity,
            unit=norm_unit,
            product_id=None,
            product_name=None,
            expected_unit=None,
            unit_price=None,
            status="ambiguous",
            confidence=round(top_score, 1),
            note=f"Ambiguous match: '{top_prod.product_name}' vs '{scored[1][0].product_name}'",
        )

    # Unknown product
    return MatchedItem(
        raw_name=raw_name,
        quantity=quantity,
        unit=norm_unit,
        product_id=None,
        product_name=None,
        expected_unit=None,
        unit_price=None,
        status="unknown",
        confidence=round(top_score, 1),
        note=f"Unknown product '{raw_name}'. Please select from catalogue.",
    )


SAFE_DEFAULT_UNIT_PRODUCTS = {"P15", "P25"}  # Bread (loaf), Colgate Toothpaste (tube)


def _evaluate_unit(
    raw_name: str,
    quantity: float,
    norm_unit: str,
    product: CatalogueProduct,
    confidence: float,
    is_fuzzy: bool,
) -> MatchedItem:
    if not norm_unit:
        if product.product_id in SAFE_DEFAULT_UNIT_PRODUCTS:
            return MatchedItem(
                raw_name=raw_name,
                quantity=quantity,
                unit=product.selling_unit,
                product_id=product.product_id,
                product_name=product.product_name,
                expected_unit=product.selling_unit,
                unit_price=product.price,
                status="matched",
                confidence=confidence,
                note=f"Matched (inferred countable unit '{product.selling_unit}')",
            )
        return MatchedItem(
            raw_name=raw_name,
            quantity=quantity,
            unit="",
            product_id=product.product_id,
            product_name=product.product_name,
            expected_unit=product.selling_unit,
            unit_price=product.price,
            status="missing_unit",
            confidence=confidence,
            note=f"Unit missing for {product.product_name} (expected: {product.selling_unit}).",
        )
    if norm_unit != product.selling_unit:
        return MatchedItem(
            raw_name=raw_name,
            quantity=quantity,
            unit=norm_unit,
            product_id=product.product_id,
            product_name=product.product_name,
            expected_unit=product.selling_unit,
            unit_price=product.price,
            status="unit_mismatch",
            confidence=confidence,
            note=f"Unit '{norm_unit}' does not match catalogue unit '{product.selling_unit}'.",
        )
    return MatchedItem(
        raw_name=raw_name,
        quantity=quantity,
        unit=norm_unit,
        product_id=product.product_id,
        product_name=product.product_name,
        expected_unit=product.selling_unit,
        unit_price=product.price,
        status="matched",
        confidence=confidence,
        note="Matched via fuzzy alias" if is_fuzzy else "Exact alias match",
    )
