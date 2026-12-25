
from ollama import chat
from pydantic import BaseModel, Field
from typing import Literal


# -----------------------------------------
# 1. Validation output schema
# -----------------------------------------

class ValidationIssue(BaseModel):
    issue: str
    issue_type: Literal[
        "wrong_category",
        "unsupported_evidence",
        "combined_hypotheses",
        "incorrect_contradiction",
        "other"
    ]
    severity: Literal["low", "medium", "high"]
    explanation: str
    suggested_correction: str


class ValidationResult(BaseModel):
    issues: list[ValidationIssue]
    overall_status: Literal[
        "passed",
        "passed_with_warnings",
        "rejected"
    ]
    summary: str


# -----------------------------------------
# 2. Deliberately flawed investigation
# -----------------------------------------

flawed_report = {
    "crop": "tomato",
    "observations": [
        "Older leaves are turning yellow",
        "Some leaf margins are brown and dry",
        "Some leaves are curling",
        "Fertilizer was recently applied"
    ],
    "hypotheses": [
        {
            "cause": "Fertilizer burn",
            "category": "nutrient_deficiency",
            "supporting_evidence": [
                "Fertilizer was recently applied"
            ],
            "contradicting_evidence": []
        },
        {
            "cause": "Viral infection or pest activity",
            "category": "disease",
            "supporting_evidence": [
                "Some leaves are curling"
            ],
            "contradicting_evidence": []
        },
        {
            "cause": "Nitrogen deficiency",
            "category": "nutrient_deficiency",
            "supporting_evidence": [
                "Older leaves are turning yellow"
            ],
            "contradicting_evidence": [
                "Fertilizer was recently applied"
            ]
        }
    ],
    "missing_information": [
        "Fertilizer type and quantity",
        "Soil test results",
        "Laboratory disease report"
    ]
}


# -----------------------------------------
# 3. Validation Agent prompt
# -----------------------------------------

prompt = f"""
You are the Semantic Validation Agent for AnnRaksha AI.

Your job is to audit an agricultural investigation report.
Do not assume that the report is correct.

Check for:

1. Incorrect hypothesis categories.
   Example: fertilizer burn is not automatically a nutrient deficiency.
   Fertilizer toxicity/stress should be distinguished from nutrient deficiency.

2. Combined hypotheses.
   Disease and pest activity are different possible causes.
   They should not be grouped into one hypothesis.

3. Unsupported evidence.
   Leaf curling alone does not prove pest activity or viral infection.
   Identify when evidence is insufficient.

4. Incorrect contradictions.
   Recent fertilizer application does not automatically contradict
   nitrogen deficiency. The fertilizer composition and quantity are unknown.

5. Missing information incorrectly treated as contradictory evidence.
   An unavailable laboratory report is missing information, not evidence
   against a hypothesis.

Important rules:
- Only report genuine problems.
- Do not invent observations or evidence.
- Do not diagnose the plant.
- Do not silently rewrite the original report.
- Explain each issue and suggest a correction.
- If an issue is debatable, explain the uncertainty.
- Do not mark a report as rejected merely because a hypothesis is unconfirmed.

Return a structured validation result.

REPORT TO VALIDATE:
{flawed_report}
"""


# -----------------------------------------
# 4. Run Gemma
# -----------------------------------------

print("\\nRunning semantic validation...")

response = chat(
    model="gemma4:12b",
    messages=[
        {
            "role": "user",
            "content": prompt
        }
    ],
    format=ValidationResult.model_json_schema(),
    options={
        "temperature": 0
    }
)

# -----------------------------------------
# 5. Validate returned JSON
# -----------------------------------------

try:
    result = ValidationResult.model_validate_json(
        response.message.content
    )

    print("\\nSTRUCTURAL VALIDATION: PASSED")
    print("\\nSEMANTIC VALIDATION REPORT:")
    print(result.model_dump_json(indent=2))

except Exception as error:
    print("\\nSTRUCTURAL VALIDATION: FAILED")
    print(error)
    print("\\nRAW MODEL RESPONSE:")
    print(response.message.content)
