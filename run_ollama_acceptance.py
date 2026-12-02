"""Run all 20 synthetic cases through the actual local Ollama model.
No offline fallback is permitted. Results are saved to ollama_acceptance_results.json.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from billing import calculate_grand_total, can_approve_order
from extractor import extract_order
from matcher import load_catalogue, match_item

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
orders = json.loads((ROOT / "data" / "test_orders.json").read_text(encoding="utf-8"))
catalogue = load_catalogue(ROOT / "data" / "products.csv")
model_name = os.getenv("OLLAMA_MODEL", "gemma2:2b")

results = []
line_total = 0
line_correct = 0
issue_cases_total = 0
issue_cases_blocked = 0
valid_orders_total = 0
valid_bills_correct = 0
elapsed_total = 0.0

print(f"Running {len(orders)} orders with local model: {model_name}")
print("This makes one local model call per order. No API credits are used.\n")

for order in orders:
    started = time.perf_counter()
    try:
        extracted = extract_order(
            order["message"], use_llm=True, allow_fallback=False, provider="ollama"
        )
        matched = [
            match_item(item.raw_name, item.quantity, item.unit, catalogue)
            for item in extracted.items
        ]
        duration = time.perf_counter() - started
        elapsed_total += duration

        expected_items = order["expected_items"]
        this_line_correct = 0
        # Count every expected line, including lines the model omitted.
        line_total += len(expected_items)
        for index, expected in enumerate(expected_items):
            if index >= len(matched):
                continue
            actual = matched[index]
            if (
                actual.product_id == expected["product_id"]
                and actual.quantity == expected["quantity"]
                and actual.unit == expected["unit"]
                and actual.status == expected["status"]
            ):
                this_line_correct += 1
                line_correct += 1

        # Extra extracted items make the order fail, even though the metric
        # denominator remains the 60 expected source lines.
        all_lines_correct = len(matched) == len(expected_items) and this_line_correct == len(expected_items)
        approvable, reasons = can_approve_order(matched)

        if order["has_issues"]:
            issue_cases_total += 1
            correct_order_outcome = not approvable
            if correct_order_outcome:
                issue_cases_blocked += 1
            bill_correct = None
        else:
            valid_orders_total += 1
            correct_order_outcome = approvable
            bill_correct = bool(approvable and calculate_grand_total(matched) == order["expected_total"])
            if bill_correct:
                valid_bills_correct += 1

        results.append({
            "id": order["id"],
            "category": order["category"],
            "seconds": round(duration, 2),
            "items_expected": len(expected_items),
            "items_extracted": len(matched),
            "correct_lines": this_line_correct,
            "all_lines_correct": all_lines_correct,
            "expected_issue_order_blocked": correct_order_outcome,
            "bill_correct": bill_correct,
            "detected_customer": extracted.customer_name,
            "matched_items": [
                {
                    "raw_name": m.raw_name,
                    "product_name": m.product_name,
                    "quantity": m.quantity,
                    "unit": m.unit,
                    "status": m.status,
                    "note": m.note,
                }
                for m in matched
            ],
            "approval_reasons": reasons,
        })
        print(
            f"{order['id']}: {this_line_correct}/{len(expected_items)} lines correct | "
            f"{duration:.1f}s | {'PASS' if all_lines_correct and correct_order_outcome and (bill_correct is not False) else 'REVIEW'}"
        )
    except Exception as exc:
        duration = time.perf_counter() - started
        elapsed_total += duration
        line_total += len(order["expected_items"])
        results.append({"id": order["id"], "error": f"{type(exc).__name__}: {exc}", "seconds": round(duration, 2)})
        print(f"{order['id']}: ERROR after {duration:.1f}s — {type(exc).__name__}: {exc}")

report = {
    "model": model_name,
    "orders_tested": len(orders),
    "line_items_compared": line_total,
    "correct_line_items": line_correct,
    "line_accuracy_percent": round((line_correct / line_total) * 100, 2) if line_total else 0,
    "issue_orders_expected": issue_cases_total,
    "issue_orders_correctly_blocked": issue_cases_blocked,
    "clean_orders_expected": valid_orders_total,
    "clean_orders_with_correct_bill": valid_bills_correct,
    "total_model_and_matching_seconds": round(elapsed_total, 2),
    "average_seconds_per_order": round(elapsed_total / len(orders), 2) if orders else 0,
    "results": results,
}
output_path = ROOT / "ollama_acceptance_results.json"
output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print("\n=== SUMMARY ===")
for key, value in report.items():
    if key != "results":
        print(f"{key}: {value}")
print(f"\nFull report saved to: {output_path.name}")
print("Review any errors and failed cases before reporting Quest results.")
