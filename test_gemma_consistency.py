
import json
from tools.model_client import GemmaClient
from tools.schemas import InvestigationReport


prompt = """
You are the Investigation Agent of AnnRaksha AI.

Investigate this tomato case.

Farmer-reported information:
- Older leaves are turning yellow.
- Some leaf margins are brown and dry.
- Some leaves are curling.
- Fertilizer was applied recently.
- Fertilizer type and quantity are unknown.
- No soil test is available.
- No laboratory disease report is available.

Return a structured investigation report.

Rules:
1. Include at most three distinct possible causes.
2. Use only the supplied information.
3. Do not invent symptoms, soil values or weather data.
4. Do not claim a confirmed diagnosis.
5. Keep all causes unconfirmed.
6. Do not recommend pesticides or chemical treatments.
7. Use simple, clear language.
"""


results = []
client = GemmaClient()

for run_number in range(1, 4):

    print(f"\n{'=' * 15} RUN {run_number} {'=' * 15}")

    report = client.generate_structured(
        prompt,
        InvestigationReport,
        options={
            "temperature": 0.7,
            "seed": 42 + run_number,
        },
    )

    result = report.model_dump()
    results.append(result)

    print("STRUCTURAL VALIDATION: PASSED")
    print(json.dumps(result, indent=2, ensure_ascii=False))


print("\n========== CONSISTENCY SUMMARY ==========")

successful_runs = sum(result is not None for result in results)

print(f"Successful runs: {successful_runs}/3")

if successful_runs == 3:

    print("\nPossible causes across runs:")

    for index, result in enumerate(results, start=1):
        causes = [
            f"{cause['cause']} ({cause['category']})"
            for cause in result["possible_causes"]
        ]

        print(f"Run {index}: {causes}")

    print("\nDiagnosis statuses:")
    for index, result in enumerate(results, start=1):
        print(f"Run {index}: {result['diagnosis_status']}")

    print("\nExpert review decisions:")
    for index, result in enumerate(results, start=1):
        print(
            f"Run {index}: "
            f"{result['expert_review_required']}"
        )

else:
    print("Some runs failed structural validation.")
