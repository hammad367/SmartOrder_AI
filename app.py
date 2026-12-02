"""
app.py - Streamlit interface for SmartOrder AI.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import streamlit as st

from billing import (
    build_order_dataframe,
    calculate_grand_total,
    can_approve_order,
    export_to_excel_bytes,
    generate_whatsapp_confirmation,
)
from extractor import extract_order
from matcher import MatchedItem, _evaluate_unit, load_catalogue, match_item

st.set_page_config(page_title="SmartOrder AI", page_icon="🛒", layout="wide")

catalogue = load_catalogue("data/products.csv")
product_names = [p.product_name for p in catalogue]
product_by_name = {p.product_name: p for p in catalogue}

st.title("🛒 SmartOrder AI")
st.caption("Convert messy Roman Urdu & English WhatsApp orders into verified sales orders using local Gemma AI.")

with st.sidebar:
    st.header("Settings & Samples")
    use_llm = st.checkbox("Use Local AI (Ollama + Gemma 2B)", value=True)
    test_orders_path = Path("data/test_orders.json")
    sample_orders = json.loads(test_orders_path.read_text(encoding="utf-8")) if test_orders_path.exists() else []
    sample_labels = ["-- Select a sample order --"] + [f"{o['id']} ({o['category']}): {o['customer']}" for o in sample_orders]
    selected_sample = st.selectbox("Load Sample WhatsApp Order", sample_labels)

    if selected_sample != "-- Select a sample order --":
        idx = sample_labels.index(selected_sample) - 1
        sample = sample_orders[idx]
        if st.button("Load into Editor"):
            st.session_state["customer_input"] = sample["customer"]
            st.session_state["message_input"] = sample["message"]
            st.session_state.pop("matched_items", None)
            st.session_state["approved"] = False

    st.divider()
    st.subheader("Product Catalogue (30 items)")
    st.dataframe(
        [{"ID": p.product_id, "Product": p.product_name, "Unit": p.selling_unit, "Price (PKR)": int(p.price)} for p in catalogue],
        height=300,
        use_container_width=True,
    )

col1, col2 = st.columns([1, 2])
with col1:
    customer_name = st.text_input(
        "Customer / Retailer Name *",
        key="customer_input",
        placeholder="e.g., Ahmed Bhai",
    )
with col2:
    raw_message = st.text_area(
        "Paste WhatsApp Order Message *",
        key="message_input",
        height=100,
        placeholder="e.g., Ahmed bhai ko 2 carton oil, 5 kilo cheeni, aik packet tapal aur 3 dozen anday dena.",
    )

if st.button("🔍 Extract & Match Order", type="primary"):
    if not raw_message.strip():
        st.warning("Please paste a WhatsApp order message first.")
    else:
        try:
            if use_llm:
                # Strict mode: if the API is unavailable, show the error instead of
                # silently pretending the offline parser was an AI result.
                extracted = extract_order(raw_message, use_llm=True, allow_fallback=False, provider="ollama")
                model_name = os.getenv("OLLAMA_MODEL", "gemma2:2b")
                st.success(f"Extraction completed using local Ollama model ({model_name}). No OpenAI API call was made.")
                if extracted.customer_name:
                    st.info(f"AI detected customer name: {extracted.customer_name}. Confirm or correct the Customer field above before approval.")
            else:
                extracted = extract_order(raw_message, use_llm=False)
                st.info("Extraction completed using the deterministic offline parser. No AI model request was made.")

            matched = [match_item(item.raw_name, item.quantity, item.unit, catalogue) for item in extracted.items]
            st.session_state["matched_items"] = matched
            st.session_state["approved"] = False
            st.session_state["extract_id"] = st.session_state.get("extract_id", 0) + 1
        except Exception as exc:
            st.session_state.pop("matched_items", None)
            st.session_state["approved"] = False
            st.error(f"Could not extract the order: {exc}")

if "matched_items" in st.session_state:
    items: list[MatchedItem] = st.session_state["matched_items"]
    st.divider()
    st.subheader("Order Review & Verification")

    approvable, reasons = can_approve_order(items)
    if not approvable:
        st.error("⚠️ **Needs attention** — resolve all flagged items before approving:")
        for r in reasons:
            st.markdown(f"- {r}")
    else:
        st.success("✅ All items matched and verified. Ready for approval.")

    st.markdown("**Edit extracted items below if needed:**")
    extract_id = st.session_state.get("extract_id", 0)
    updated_items: list[MatchedItem] = []
    for i, item in enumerate(items):
        c1, c2, c3, c4, c5 = st.columns([2.5, 1.2, 1.3, 1.5, 2.5])
        with c1:
            default_idx = product_names.index(item.product_name) + 1 if item.product_name in product_by_name else 0
            chosen_prod = st.selectbox(
                f"Product #{i+1} (raw: '{item.raw_name}')",
                ["-- Unresolved --"] + product_names,
                index=default_idx,
                key=f"prod_{extract_id}_{i}",
            )
        with c2:
            qty = st.number_input("Qty", min_value=0.1, value=float(item.quantity), step=1.0, key=f"qty_{extract_id}_{i}")
        with c3:
            unit_options = ["", "bottle", "pack", "kg", "bag", "carton", "tub", "dozen", "loaf", "bar", "tube", "jar"]
            unit_idx = unit_options.index(item.unit) if item.unit in unit_options else 0
            unit = st.selectbox("Unit", unit_options, index=unit_idx, key=f"unit_{extract_id}_{i}")
        with c4:
            if chosen_prod != "-- Unresolved --":
                prod_obj = product_by_name[chosen_prod]
                re_eval = _evaluate_unit(item.raw_name, qty, unit, prod_obj, item.confidence, is_fuzzy=False)
            else:
                re_eval = item
            st.metric("Subtotal (PKR)", f"{int(re_eval.unit_price * qty):,}" if re_eval.status == "matched" and re_eval.unit_price else "—")
        with c5:
            badge = "✅ Matched" if re_eval.status == "matched" else f"⚠️ {re_eval.status}"
            st.text_input("Status", value=f"{badge} | {re_eval.note}", disabled=True, key=f"status_{extract_id}_{i}")
        updated_items.append(re_eval)

    st.session_state["matched_items"] = updated_items
    approvable, reasons = can_approve_order(updated_items)
    grand_total = calculate_grand_total(updated_items)
    st.metric("Grand Total (PKR)", f"Rs. {int(grand_total):,}")

    if st.button("✅ Approve & Finalize Order", disabled=not approvable or not customer_name.strip()):
        st.session_state["approved"] = True

    if not customer_name.strip():
        st.info("Enter a Customer / Retailer Name above to enable approval.")

    if st.session_state.get("approved") and approvable and customer_name.strip():
        st.divider()
        st.subheader("Approved Sales Order & Export")
        df = build_order_dataframe(updated_items)
        st.dataframe(df, use_container_width=True)

        dl1, dl2 = st.columns(2)
        with dl1:
            st.download_button(
                "📥 Download CSV",
                data=df.to_csv(index=False).encode("utf-8"),
                file_name=f"order_{customer_name.strip().replace(' ', '_')}.csv",
                mime="text/csv",
            )
        with dl2:
            excel_bytes = export_to_excel_bytes(customer_name.strip(), updated_items)
            st.download_button(
                "📊 Download Excel (.xlsx)",
                data=excel_bytes,
                file_name=f"order_{customer_name.strip().replace(' ', '_')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )

        st.subheader("📱 WhatsApp Confirmation Message")
        wa_text = generate_whatsapp_confirmation(customer_name.strip(), updated_items)
        st.code(wa_text, language="text")
