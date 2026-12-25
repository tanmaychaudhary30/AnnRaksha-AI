
from pydantic import BaseModel
from typing import Literal


# -----------------------------------------
# 1. Data structures
# -----------------------------------------

class Hypothesis(BaseModel):
    cause: str
    supporting_evidence: list[str]
    contradicting_evidence: list[str]


class InvestigationReport(BaseModel):
    observations: list[str]
    missing_information: list[str]
    hypotheses: list[Hypothesis]


# -----------------------------------------
# 2. Evidence validation rules
# -----------------------------------------

def normalize(text: str) -> str:
    return " ".join(text.lower().strip().split())


def validate_evidence(report: InvestigationReport):

    issues = []

    observations = {
        normalize(item)
        for item in report.observations
    }

    missing_information = {
        normalize(item)
        for item in report.missing_information
    }

    for hypothesis in report.hypotheses:

        # Check supporting evidence
        for evidence in hypothesis.supporting_evidence:

            normalized_evidence = normalize(evidence)

            if normalized_evidence in missing_information:
                issues.append({
                    "cause": hypothesis.cause,
                    "issue": "Missing information used as supporting evidence",
                    "evidence": evidence,
                    "severity": "high"
                })

            elif normalized_evidence not in observations:
                issues.append({
                    "cause": hypothesis.cause,
                    "issue": "Supporting evidence not found in observations",
                    "evidence": evidence,
                    "severity": "high"
                })

        # Check contradicting evidence
        for evidence in hypothesis.contradicting_evidence:

            normalized_evidence = normalize(evidence)

            if normalized_evidence in missing_information:
                issues.append({
                    "cause": hypothesis.cause,
                    "issue": "Missing information used as contradicting evidence",
                    "evidence": evidence,
                    "severity": "high"
                })

            elif normalized_evidence not in observations:
                issues.append({
                    "cause": hypothesis.cause,
                    "issue": "Contradicting evidence not found in observations",
                    "evidence": evidence,
                    "severity": "high"
                })

    return issues


# -----------------------------------------
# 3. Test case with deliberately flawed data
# -----------------------------------------

test_report = {
    "observations": [
        "Older leaves are turning yellow",
        "Some leaf margins are brown and dry",
        "Some leaves are curling",
        "Fertilizer was recently applied"
    ],

    "missing_information": [
        "Fertilizer type and quantity",
        "Soil test results",
        "Laboratory disease report",
        "Whether insects are present"
    ],

    "hypotheses": [
        {
            "cause": "Aphid infestation",
            "supporting_evidence": [
                "Some leaves are curling",
                "Aphids were observed on leaves"
            ],
            "contradicting_evidence": []
        },
        {
            "cause": "Nitrogen deficiency",
            "supporting_evidence": [
                "Older leaves are turning yellow"
            ],
            "contradicting_evidence": [
                "Fertilizer was recently applied",
                "Laboratory disease report"
            ]
        }
    ]
}


# -----------------------------------------
# 4. Run validation
# -----------------------------------------

print("\nANNRAKSHA EVIDENCE VALIDATION\n")

report = InvestigationReport.model_validate(test_report)

issues = validate_evidence(report)

if not issues:
    print("PASSED: No evidence issues found.")

else:
    for index, issue in enumerate(issues, start=1):
        print(f"Issue {index}:")
        print(f"Cause: {issue['cause']}")
        print(f"Problem: {issue['issue']}")
        print(f"Evidence: {issue['evidence']}")
        print(f"Severity: {issue['severity']}")
        print()


# -----------------------------------------
# 5. Expected issue checks
# -----------------------------------------

issue_types = [issue["issue"] for issue in issues]

expected_checks = {
    "Unreported aphid observation": (
        "Supporting evidence not found in observations"
    ),
    "Missing lab report used as contradiction": (
        "Missing information used as contradicting evidence"
    )
}

print("\nEXPECTED ISSUE CHECKS\n")

for name, expected_issue in expected_checks.items():

    found = expected_issue in issue_types

    print(
        f"{name}: "
        f"{'PASSED' if found else 'FAILED'}"
    )


print("\nTOTAL ISSUES DETECTED:", len(issues))
