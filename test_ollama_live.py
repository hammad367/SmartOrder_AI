"""One real local-model smoke test. Requires Ollama running and gemma2:2b pulled."""
import json
from extractor import extract_order

sample = (
    "Ahmed bhai ko 2 bottle oil, 5 kg cheeni, "
    "1 packet tapal chai aur 3 dozen anday bhej dein."
)

print("Sending one test order to local Ollama/Gemma...")
order = extract_order(sample, use_llm=True, allow_fallback=False, provider="ollama")
print("\nLocal AI extraction returned:\n")
print(json.dumps(order.model_dump(), indent=2, ensure_ascii=False))
print("\nSUCCESS: response came from Ollama; offline fallback was disabled.")
