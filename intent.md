# SmartOrder AI — Project Intent

## Problem Statement
A small wholesale grocery distributor in Pakistan receives daily orders from retailers via informal WhatsApp text messages written in English, Roman Urdu, or a mix of both. Manually reading each message, identifying products, quantities, and units, looking up prices, calculating totals, and entering them into a ledger/spreadsheet is slow and error-prone.

## Solution
SmartOrder AI converts raw WhatsApp order text into a verified, structured sales order with catalogue-matched prices, deterministic Python-calculated totals, Excel/CSV export, and a ready-to-send WhatsApp confirmation message. Crucially, the system **never blindly trusts AI**: it flags unknown, ambiguous, or unit-mismatched items and requires human review before an order can be approved.

## Numerical Acceptance Criteria
| Measurement | Baseline / Reference | Target |
|---|---|---|
| Manual processing time | ~180 sec/order (initial estimate) | ≤ 45 sec/order |
| Time reduction | 100% baseline | ≥ 70% |
| Correct line extraction | Manual entry | ≥ 54/60 exact (≥ 90%) |
| Ambiguous cases identified | Manual checking | 100% |
| Correct price calculation | Manual calculation | 100% |
| Orders producing reviewable output | 20 | 20 / 20 |
