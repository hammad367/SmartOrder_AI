# SmartOrder AI — Local Gemma Edition

AI-powered WhatsApp order processing for a fictional wholesale grocery distributor in Pakistan. This version uses **Ollama + Gemma 2B locally**. It does not use the OpenAI API, require an API key, or make billable cloud-model calls.

## What it does

1. Paste a WhatsApp order written in English, Roman Urdu, or mixed language.
2. Gemma extracts the customer name, product wording, quantity, and explicitly stated unit.
3. RapidFuzz matches product names against the 30-item CSV catalogue.
4. Python validates units and calculates all prices and totals.
5. The user reviews and approves the order before exporting CSV/Excel and a WhatsApp confirmation.
6. Unknown products, ambiguous terms, missing units, and unit mismatches block approval.

## Requirements

- Windows, macOS, or Linux
- Ollama installed and running
- `gemma2:2b` downloaded locally
- Python 3.10 or newer recommended

## Windows setup

Open PowerShell in this project folder.

```powershell
ollama --version
ollama pull gemma2:2b
```

Install project dependencies using the Python executable installed on your machine:

```powershell
python -m pip install -r requirements.txt
```

If `python` is not recognized on your Windows computer, use the full executable path, for example:

```powershell
& "C:\Users\M.HAMMAD\AppData\Local\Python\bin\python.exe" -m pip install -r requirements.txt
```

Optional local model configuration:

```powershell
Copy-Item .env.example .env
```

The default model is `gemma2:2b`. No API key is needed.

## Test the actual local AI connection

Make sure Ollama is running, then execute:

```powershell
python test_ollama_live.py
```

This makes one local inference request and sets `allow_fallback=False`. If Ollama is unavailable or the model fails, the script reports an error rather than pretending the offline parser succeeded.

## Run the application

```powershell
python -m streamlit run app.py
```

Keep **Use Local AI (Ollama + Gemma 2B)** selected in the sidebar. Unchecking it deliberately selects the deterministic offline parser, which is labelled separately.

## Run the test suites

Deterministic offline regression tests (no LLM request):

```powershell
python -m pytest -v tests/test_orders.py
```

Run all 20 synthetic orders through the actual local Gemma model:

```powershell
python run_ollama_acceptance.py
```

The full AI acceptance run makes one local inference request per order and writes `ollama_acceptance_results.json`. It compares extracted product, quantity, unit, catalogue match status, approval blocking, and bill totals against the expected test data. Review the report before entering results in `evidence.md`. Model outputs are not guaranteed to meet the targets.

## Important catalogue example

The sample catalogue currently sells **Cooking Oil by bottle**, with a fictional price of PKR 520 per bottle. A message saying **2 cartons of oil** will therefore be flagged as a unit mismatch. Do not change that to a bottle or multiply prices automatically. To support cartons, add the real carton SKU and its confirmed price to `data/products.csv` (or define a reviewed carton-to-bottle conversion).

## Project structure

```text
app.py                       Streamlit UI
extractor.py                 Ollama/Gemma extraction + explicit offline fallback
matcher.py                   Product alias matching and unit validation
billing.py                   Deterministic prices, totals and approval gate
data/products.csv            Fictional 30-product catalogue
data/test_orders.json        20 synthetic test orders
 test_ollama_live.py          One local AI smoke test
run_ollama_acceptance.py     Run all 20 cases through Gemma and save a report
tests/test_orders.py         Repeatable offline parser regression tests
intent.md                    Customer, problem, scope and target metrics
directive.md                 AI-tool instructions and verification process
evidence.md                  Results and limitations (update with actual runs)
```

## Security

- No API key is required.
- Keep `.env` local; do not upload it.
- Do not commit generated customer data. The included test data is synthetic.
- The app requires human review and approval before a sales order is finalized.

## Testing Results

The application was tested using 20 synthetic WhatsApp orders with the local Gemma 2B model.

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

Results are based on synthetic test orders. Model performance may vary depending on order wording and catalogue contents.