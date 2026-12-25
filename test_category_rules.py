
from pydantic import ValidationError

from tools.category_rules import check_category
from tools.schemas import Hypothesis


# 5. Test cases

test_cases = [
    {
        "cause": "Fertilizer burn",
        "category": "fertilizer_stress",
        "supporting_evidence": ["Fertilizer was recently applied"],
        "contradicting_evidence": []
    },
    {
        "cause": "Nitrogen deficiency",
        "category": "nutrient_deficiency",
        "supporting_evidence": ["Older leaves are yellow"],
        "contradicting_evidence": []
    },
    {
        "cause": "Waterlogging",
        "category": "water_stress",
        "supporting_evidence": ["Poor drainage reported"],
        "contradicting_evidence": []
    },
    {
        "cause": "Viral infection",
        "category": "disease",
        "supporting_evidence": ["Further inspection required"],
        "contradicting_evidence": []
    },
    {
        "cause": "Aphid infestation",
        "category": "pest",
        "supporting_evidence": ["Aphids observed on leaves"],
        "contradicting_evidence": []
    }
]


# 6. Run valid cases

print("\nANNRAKSHA SEMANTIC CATEGORY VALIDATION\n")

passed = 0
failed = 0
review = 0

for index, case in enumerate(test_cases, start=1):
    try:
        hypothesis = Hypothesis.model_validate(case)
        result = check_category(hypothesis)

        print(f"Test {index}: {result['status'].upper()}")
        print(result["message"])

        if result["status"] == "passed":
            passed += 1
        elif result["status"] == "rejected":
            failed += 1
        else:
            review += 1

    except ValidationError as error:
        print(f"Test {index}: SCHEMA ERROR")
        print(error)
        failed += 1

    print()


# 7. Deliberately incorrect but allowed category

wrong_category_case = {
    "cause": "Fertilizer burn",
    "category": "nutrient_deficiency",
    "supporting_evidence": ["Fertilizer was recently applied"],
    "contradicting_evidence": []
}

print("SEMANTIC MISMATCH TEST")

hypothesis = Hypothesis.model_validate(wrong_category_case)
result = check_category(hypothesis)

print(result["status"].upper())
print(result["message"])

if result["status"] == "rejected":
    print("PASSED: Incorrect cause-category pairing was rejected.")
else:
    print("FAILED: Incorrect pairing was not rejected.")


# 8. Summary

print("\nTEST SUMMARY")
print(f"Correct classifications: {passed}/{len(test_cases)}")
print(f"Rejected cases: {failed}")
print(f"Cases requiring review: {review}")
