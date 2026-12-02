# SmartOrder AI — AI Tool Directives and Verification Process

## Implementation instructions

1. Keep scope limited to pasted WhatsApp text orders for one fictional wholesale grocery distributor.
2. Use the locally running Ollama model (`gemma2:2b`) to extract customer name, raw product wording, quantity, and explicitly stated unit from English, Roman Urdu, and mixed-language messages.
3. Do not guess missing units, brands, customer names, product IDs, prices, or unknown products. Preserve uncertain product wording for the catalogue matcher and human reviewer.
4. Request JSON output from Ollama and validate it with the Pydantic `ExtractedOrder` model.
5. Match extracted product names against the local CSV catalogue using RapidFuzz. Do not ask the LLM to select product IDs or set prices.
6. Validate units against each product's catalogue selling unit. A mismatch must be flagged; do not convert units unless the catalogue explicitly defines a conversion.
7. Use deterministic Python for all price lookup, line totals, grand totals, and approval rules.
8. Require human review and approval before export.
9. Keep a deterministic offline parser for repeatable regression tests, but label its results separately from local LLM results.
10. In strict local-AI test mode, set `allow_fallback=False` so an Ollama failure cannot be disguised as a successful AI extraction.
11. No OpenAI API key, paid cloud API, or confidential customer data is needed for this local version.

## Where AI output is checked or corrected

- Pydantic validates the JSON structure and positive numeric quantities.
- RapidFuzz matches raw product wording against approved product aliases.
- The matcher checks the requested unit against the catalogue's selling unit.
- Python calculates all prices and totals; model-generated totals are ignored.
- Ambiguous, unknown, missing-unit, and unit-mismatch cases are blocked from approval.
- Run the 20 synthetic cases through `run_ollama_acceptance.py` and review the saved report. Do not claim a target was met unless the run completed and the result file supports the claim.

## Reproduction commands

- Local model smoke test: `python test_ollama_live.py`.
- 20-case actual Gemma test: `python run_ollama_acceptance.py`.
- Deterministic offline regression test: `python -m pytest -v tests/test_orders.py`.

## AI collaboration record

Before submission, update this section with the actual prompts given to the AI coding assistant, the files it changed, and specific corrections made after reviewing its suggestions. Do not describe suggested prompts as prompts actually used if they were not used.
