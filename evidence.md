# SmartOrder AI — Verification & Evidence

## A. Acceptance Targets and Achieved Results

| Measurement | Target | Achieved Result |
|---|---|---|
| Synthetic WhatsApp orders | 20 | 20 tested |
| Exact product/quantity/unit extraction | At least 54 of 60 lines | 58 of 60 (96.67%) |
| Correct totals for clean orders | 18 of 18 | 17 of 18 |
| Ambiguous/unknown cases correctly blocked | 2 of 2 | 2 of 2 |
| Average processing time | Record actual timing | 23.77 seconds per order |

## B. Initial Local Gemma Smoke Test

A manual interactive test was run using `ollama run gemma2:2b` with this Roman Urdu message:

`Ahmed bhai ko 2 carton oil, 5 kg cheeni, 1 packet tapal chai aur 3 dozen anday bhej dein.`

The model returned the customer name `Ahmed bhai` and four item records with quantities and units matching the message.

This was one successful interactive smoke test. It is separate from the full 20-order acceptance test performed through the Python application.

## C. Reproducible Test Results

The following tests were executed locally:

**Offline regression suite:**
- Command: `python -m pytest -v tests/test_orders.py`
- Result: 1 passed, 1 warning.
- The warning came from a third-party plugin and did not cause test failure.

**Local Ollama smoke test:**
- Command: `python test_ollama_live.py`
- Result: Passed.

**Full 20-order Gemma acceptance test:**
- Command: `python run_ollama_acceptance.py`
- Result: Completed successfully and saved to `ollama_acceptance_results.json`.

### Actual Gemma Results

| Metric | Result |
|---|---:|
| Model | gemma2:2b |
| Orders tested | 20 |
| Line items compared | 60 |
| Correct line items | 58 |
| Line accuracy | 96.67% |
| Clean orders with correct bills | 17/18 |
| Issue orders correctly blocked | 2/2 |
| Average processing time | 23.77 seconds |

Manual baseline processing time: approximately 90 seconds per order (estimated).

## D. Existing Tools Reused

- **Ollama + Gemma 2B:** Local AI model inference without a paid API key.
- **Streamlit:** User interface.
- **Pydantic:** Validation of extracted JSON data.
- **RapidFuzz:** Product alias matching against the catalogue.
- **Pandas / OpenPyXL:** Order data processing and CSV/Excel exports.
- **Python:** Deterministic validation, price lookup, billing, and approval rules.

## E. Limitations and Known Issues

- Voice messages are not supported; users paste WhatsApp text.
- Unknown products require manual catalogue mapping.
- Ambiguous products and missing units require human clarification.
- Prices are fictional fixed values in the sample catalogue.
- Cooking Oil is currently priced by bottle. Requests for cartons are flagged until a carton SKU and price are explicitly configured.
- The `roti` test case was not matched to the expected Bread catalogue item, resulting in one incorrect clean order.
- Gemma 2B extraction quality and processing speed may vary depending on order wording and hardware.
- Human approval is required before finalizing an order.

## F. AI Collaboration and Corrections

AI assistance was used during development to help implement and review the application's extraction pipeline, product matching, billing logic, user interface, and testing workflow.

The implementation was reviewed and tested locally. Important verification and correction decisions included:

- Using Pydantic to validate the structure of model-generated JSON.
- Using RapidFuzz to match extracted product wording against approved catalogue products.
- Keeping product IDs and prices under Python control rather than allowing the LLM to select them.
- Using deterministic Python calculations for line totals and grand totals.
- Blocking approval when products are unknown, ambiguous, missing required units, or have unit mismatches.
- Keeping a deterministic offline parser for repeatable regression testing.
- Running strict local-AI acceptance tests with fallback disabled so an Ollama failure cannot be reported as a successful Gemma extraction.
- Reviewing test failures and documenting the `roti` to Bread matching limitation.

The exact original AI coding prompts were not retained as a complete prompt history.

## G. Final Testing Summary

The SmartOrder AI application was tested with 20 synthetic WhatsApp orders using the locally running Gemma 2B model.

The application achieved 96.67% line-item accuracy, produced correct bills for 17 out of 18 clean orders, and correctly blocked both issue orders from approval.

The results demonstrate that the application can extract order information, match products against a catalogue, calculate bills using deterministic Python logic, and require human approval before exporting orders.

Results are based on synthetic test orders. Performance may vary depending on order wording, catalogue contents, and the computer running the local model.