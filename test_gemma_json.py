
import json

from tools.model_client import GemmaClient
from tools.schemas import InvestigationReport


prompt = """
Analyze this tomato crop-health case.

Farmer reports:
- Older leaves turning yellow.
- Some leaf margins are brown and dry.
- Some leaves are curling.
- Fertilizer was applied recently.
- Fertilizer type and quantity are unknown.
- No soil test is available.
- No laboratory disease report is available.

Return a structured investigation report.

Do not invent evidence.
Do not confirm any diagnosis.
Use no more than three distinct possible causes.
Keep all hypotheses unconfirmed.
Do not recommend chemical treatments.
"""


print("Sending request to Gemma 4 12B...")

report = GemmaClient().generate_structured(
    prompt,
    InvestigationReport,
)

print("\nRAW MODEL OUTPUT:\n")
print(report.model_dump_json(indent=4, ensure_ascii=False))

print("\nVALIDATING JSON AND PYDANTIC SCHEMA...\n")

print("SUCCESS: Valid JSON")
print("SUCCESS: Pydantic schema validation passed")

print("\nVALIDATED REPORT:\n")
print(json.dumps(
    report.model_dump(),
    indent=4,
    ensure_ascii=False,
))
