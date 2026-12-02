"""
billing.py - Deterministic Python billing engine, approval gate, and export helpers.
AI never calculates prices or totals; all financial math happens here.
"""
from __future__ import annotations

from io import BytesIO
from typing import Any, Dict, List

import openpyxl

from matcher import MatchedItem


BLOCKING_STATUSES = {"missing_unit", "unit_mismatch", "ambiguous", "unknown"}


def calculate_line_total(quantity: float, unit_price: float | None) -> float:
    if unit_price is None or quantity <= 0:
        return 0.0
    return round(float(quantity) * float(unit_price), 2)


def can_approve_order(items: List[MatchedItem]) -> tuple[bool, List[str]]:
    """Return (True, []) only if every item is resolved and there is at least one item."""
    if not items:
        return False, ["Order has no items."]
    reasons: List[str] = []
    for idx, item in enumerate(items, start=1):
        if item.status in BLOCKING_STATUSES or item.product_id is None or item.unit_price is None:
            reasons.append(f"Line {idx} ({item.raw_name}): {item.note}")
    return len(reasons) == 0, reasons


def build_order_rows(items: List[MatchedItem]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for item in items:
        line_total = calculate_line_total(item.quantity, item.unit_price) if item.status == "matched" else 0.0
        rows.append(
            {
                "Product ID": item.product_id or "",
                "Product Name": item.product_name or item.raw_name,
                "Quantity": item.quantity,
                "Unit": item.unit,
                "Unit Price (PKR)": item.unit_price if item.unit_price is not None else 0.0,
                "Subtotal (PKR)": line_total,
                "Status": item.status,
                "Note": item.note,
            }
        )
    return rows


def build_order_dataframe(items: List[MatchedItem]):
    import pandas as pd
    return pd.DataFrame(build_order_rows(items))


def calculate_grand_total(items: List[MatchedItem]) -> float:
    return round(
        sum(calculate_line_total(i.quantity, i.unit_price) for i in items if i.status == "matched"),
        2,
    )


def export_to_excel_bytes(customer_name: str, items: List[MatchedItem]) -> bytes:
    rows = build_order_rows(items)
    grand_total = calculate_grand_total(items)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sales Order"
    headers = ["Product ID", "Product Name", "Quantity", "Unit", "Unit Price (PKR)", "Subtotal (PKR)", "Status", "Note"]
    ws.append(headers)
    for r in rows:
        ws.append([r[h] for h in headers])
    ws.append(["", f"GRAND TOTAL ({customer_name})", "", "", "", grand_total, "APPROVED", ""])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def generate_whatsapp_confirmation(customer_name: str, items: List[MatchedItem]) -> str:
    grand_total = calculate_grand_total(items)
    lines = [
        f"*Order Confirmed — {customer_name}*",
        "--------------------------------",
    ]
    for item in items:
        line_total = calculate_line_total(item.quantity, item.unit_price)
        qty_str = int(item.quantity) if float(item.quantity).is_integer() else item.quantity
        lines.append(
            f"• {item.product_name}: {qty_str} {item.unit} × Rs. {int(item.unit_price or 0):,} = Rs. {int(line_total):,}"
        )
    lines.append("--------------------------------")
    lines.append(f"*Total Bill: Rs. {int(grand_total):,}*")
    lines.append("Thank you for your order!")
    return "\n".join(lines)
