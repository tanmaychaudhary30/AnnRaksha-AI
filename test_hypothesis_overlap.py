
from pydantic import BaseModel
from itertools import combinations


# -----------------------------------------
# 1. Hypothesis structure
# -----------------------------------------

class Hypothesis(BaseModel):
    cause: str
    category: str
    supporting_evidence: list[str]


# -----------------------------------------
# 2. Initial overlap groups
# -----------------------------------------

OVERLAP_GROUPS = {
    "fertilizer_related_stress": {
        "fertilizer burn",
        "fertilizer toxicity",
        "fertilizer-induced stress"
    },
    "water_stress": {
        "waterlogging",
        "excess water stress",
        "drought stress",
        "underwatering"
    },
    "nitrogen_deficiency": {
        "nitrogen deficiency",
        "nitrogen shortage"
    }
}


# -----------------------------------------
# 3. Normalize cause names
# -----------------------------------------

def normalize(text):
    return " ".join(text.lower().strip().split())


def get_overlap_group(cause):

    normalized_cause = normalize(cause)

    for group_name, causes in OVERLAP_GROUPS.items():

        normalized_causes = {
            normalize(item) for item in causes
        }

        if normalized_cause in normalized_causes:
            return group_name

    return None


# -----------------------------------------
# 4. Detect possible overlap
# -----------------------------------------

def detect_overlaps(hypotheses):

    issues = []

    for first, second in combinations(hypotheses, 2):

        first_group = get_overlap_group(first.cause)
        second_group = get_overlap_group(second.cause)

        if first_group and first_group == second_group:

            issues.append({
                "first_cause": first.cause,
                "second_cause": second.cause,
                "overlap_group": first_group,
                "status": "needs_review",
                "message": (
                    "These hypotheses may represent overlapping "
                    "explanations. Check whether they are genuinely "
                    "independent before ranking them separately."
                )
            })

    return issues


# -----------------------------------------
# 5. Test hypotheses
# -----------------------------------------

test_hypotheses = [
    {
        "cause": "Fertilizer burn",
        "category": "fertilizer_stress",
        "supporting_evidence": ["Fertilizer recently applied"]
    },
    {
        "cause": "Fertilizer toxicity",
        "category": "fertilizer_stress",
        "supporting_evidence": ["Brown leaf margins"]
    },
    {
        "cause": "Nitrogen deficiency",
        "category": "nutrient_deficiency",
        "supporting_evidence": ["Older leaves yellowing"]
    },
    {
        "cause": "Aphid infestation",
        "category": "pest",
        "supporting_evidence": ["Aphids observed"]
    }
]


# -----------------------------------------
# 6. Run overlap detection
# -----------------------------------------

print("\nANNRAKSHA HYPOTHESIS OVERLAP VALIDATION\n")

hypotheses = [
    Hypothesis.model_validate(item)
    for item in test_hypotheses
]

issues = detect_overlaps(hypotheses)

if issues:

    for index, issue in enumerate(issues, start=1):

        print(f"Issue {index}:")
        print(f"First cause: {issue['first_cause']}")
        print(f"Second cause: {issue['second_cause']}")
        print(f"Overlap group: {issue['overlap_group']}")
        print(f"Status: {issue['status']}")
        print(f"Message: {issue['message']}\n")

else:
    print("No overlapping hypotheses detected.")


# -----------------------------------------
# 7. Expected result check
# -----------------------------------------

expected_pair = {
    "first_cause": "Fertilizer burn",
    "second_cause": "Fertilizer toxicity"
}

detected = any(
    issue["first_cause"] == expected_pair["first_cause"]
    and issue["second_cause"] == expected_pair["second_cause"]
    for issue in issues
)

print("EXPECTED OVERLAP CHECK")
print(
    "PASSED: Fertilizer-related overlap detected."
    if detected
    else "FAILED: Expected overlap was not detected."
)

print("\nTOTAL OVERLAPS FLAGGED:", len(issues))
