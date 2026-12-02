"""
tests/test_orders.py - Acceptance test suite for SmartOrder AI.
Tests all 20 synthetic WhatsApp orders (~60 line items) against:
1. Extraction accuracy (product, quantity, unit)
2. Ambiguity / missing unit / unknown product detection (100% flagged, never guessed)
3. Deterministic Python billing accuracy (100%)
4. Approval gate blocking orders with unresolved items
"""
from __future__ import annotations

import json
from pathlib import Path

from billing import calculate_grand_total, can_approve_order
from extractor import extract_order
from matcher import load_catalogue, match_item


def test_all_20_orders():
    catalogue = load_catalogue("data/products.csv")
    orders = json.loads(Path("data/test_orders.json").read_text(encoding="utf-8"))
    assert len(orders) == 20

    total_lines = 0
    exact_lines = 0
    ambiguous_expected = 0
    ambiguous_caught = 0

    for order in orders:
        # Offline regression test by design: this suite must be repeatable and
        # must not make billable API calls. Test OpenAI separately with
        # `python test_openai_live.py`.
        extracted = extract_order(order["message"], use_llm=False)
        matched = [match_item(i.raw_name, i.quantity, i.unit, catalogue) for i in extracted.items]
        expected = order["expected_items"]

        assert len(matched) == len(expected), (
            f"{order['id']}: expected {len(expected)} items, got {len(matched)}"
        )

        for act, exp in zip(matched, expected):
            total_lines += 1
            if exp["status"] in {"missing_unit", "unit_mismatch", "ambiguous", "unknown"}:
                ambiguous_expected += 1
                if act.status == exp["status"] and act.product_id == exp["product_id"]:
                    ambiguous_caught += 1
                    exact_lines += 1
            else:
                if (
                    act.product_id == exp["product_id"]
                    and act.quantity == exp["quantity"]
                    and act.unit == exp["unit"]
                    and act.status == "matched"
                ):
                    exact_lines += 1

        approvable, _ = can_approve_order(matched)
        if order["has_issues"]:
            assert not approvable, f"{order['id']} has issues and must NOT be approvable"
        else:
            assert approvable, f"{order['id']} should be approvable"
            assert calculate_grand_total(matched) == order["expected_total"], (
                f"{order['id']}: total mismatch"
            )

    assert exact_lines >= 54, f"Expected >= 54 exact lines, got {exact_lines}/{total_lines}"
    assert ambiguous_caught == ambiguous_expected, (
        f"Ambiguous cases caught: {ambiguous_caught}/{ambiguous_expected}"
    )
