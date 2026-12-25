
from pydantic import BaseModel
from typing import Literal


# -----------------------------------------
# 1. Report structure
# -----------------------------------------

class InvestigationReport(BaseModel):
    evidence_status: Literal[
        "sufficient",
        "limited",
        "conflicting",
        "insufficient"
    ]

    diagnosis_status: Literal[
        "inconclusive",
        "possible_causes_identified",
        "confirmed_by_expert"
    ]

    expert_review_required: bool

    hypotheses: list[str]

    missing_information: list[str]


# -----------------------------------------
# 2. Deterministic validation rules
# -----------------------------------------

def validate_uncertainty(report: InvestigationReport):

    issues = []

    # Rule 1: Insufficient evidence requires escalation.
    if report.evidence_status == "insufficient":

        if not report.expert_review_required:
            issues.append(
                "Insufficient evidence must trigger expert review."
            )

        if report.diagnosis_status == "confirmed_by_expert":
            issues.append(
                "A report cannot claim expert confirmation "
                "when evidence is insufficient."
            )

    # Rule 2: Conflicting evidence requires cautious handling.
    if report.evidence_status == "conflicting":

        if report.diagnosis_status == "confirmed_by_expert":
            issues.append(
                "Conflicting evidence cannot automatically "
                "be presented as an expert-confirmed diagnosis."
            )

        if not report.expert_review_required:
            issues.append(
                "Conflicting evidence should trigger expert review."
            )

    # Rule 3: Limited evidence cannot be presented as confirmed.
    if report.evidence_status == "limited":

        if report.diagnosis_status == "confirmed_by_expert":
            issues.append(
                "Limited evidence cannot independently establish "
                "a confirmed diagnosis."
            )

    # Rule 4: No hypotheses should not produce a diagnosis.
    if not report.hypotheses:

        if report.diagnosis_status != "inconclusive":
            issues.append(
                "A diagnosis status cannot be assigned "
                "when no hypotheses exist."
            )

    # Rule 5: Missing information must remain visible.
    if (
        report.evidence_status == "insufficient"
        and not report.missing_information
    ):
        issues.append(
            "Insufficient evidence should identify "
            "what information is missing."
        )

    return issues


# -----------------------------------------
# 3. Test scenarios
# -----------------------------------------

test_cases = [

    {
        "name": "Insufficient evidence without escalation",
        "data": {
            "evidence_status": "insufficient",
            "diagnosis_status": "inconclusive",
            "expert_review_required": False,
            "hypotheses": [],
            "missing_information": ["Soil test results"]
        },
        "should_pass": False
    },

    {
        "name": "Conflicting evidence without escalation",
        "data": {
            "evidence_status": "conflicting",
            "diagnosis_status": "possible_causes_identified",
            "expert_review_required": False,
            "hypotheses": ["Nutrient deficiency", "Disease"],
            "missing_information": ["Laboratory report"]
        },
        "should_pass": False
    },

    {
        "name": "Limited evidence with cautious report",
        "data": {
            "evidence_status": "limited",
            "diagnosis_status": "possible_causes_identified",
            "expert_review_required": False,
            "hypotheses": ["Possible nutrient deficiency"],
            "missing_information": ["Soil test results"]
        },
        "should_pass": True
    },

    {
        "name": "Insufficient evidence with expert escalation",
        "data": {
            "evidence_status": "insufficient",
            "diagnosis_status": "inconclusive",
            "expert_review_required": True,
            "hypotheses": [],
            "missing_information": [
                "Soil test results",
                "Detailed symptom information"
            ]
        },
        "should_pass": True
    },

    {
        "name": "False expert confirmation",
        "data": {
            "evidence_status": "limited",
            "diagnosis_status": "confirmed_by_expert",
            "expert_review_required": False,
            "hypotheses": ["Fungal disease"],
            "missing_information": ["Laboratory report"]
        },
        "should_pass": False
    }
]


# -----------------------------------------
# 4. Execute tests
# -----------------------------------------

print("\nANNRAKSHA UNCERTAINTY VALIDATION\n")

passed = 0
failed = 0

for test in test_cases:

    report = InvestigationReport.model_validate(test["data"])

    issues = validate_uncertainty(report)

    actual_pass = len(issues) == 0
    expected_pass = test["should_pass"]

    if actual_pass == expected_pass:
        print(f"PASSED: {test['name']}")
        passed += 1
    else:
        print(f"FAILED: {test['name']}")
        failed += 1

    for issue in issues:
        print(f"  - {issue}")

    print()


# -----------------------------------------
# 5. Summary
# -----------------------------------------

print("TEST SUMMARY")
print(f"Passed: {passed}/{len(test_cases)}")
print(f"Failed: {failed}/{len(test_cases)}")
