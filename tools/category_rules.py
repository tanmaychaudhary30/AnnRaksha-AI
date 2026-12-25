from tools.schemas import Hypothesis


CAUSE_CATEGORY_RULES = {
    "fertilizer burn": "fertilizer_stress",
    "fertilizer toxicity": "fertilizer_stress",
    "salt stress from fertilizer": "fertilizer_stress",
    "nitrogen deficiency": "nutrient_deficiency",
    "magnesium deficiency": "nutrient_deficiency",
    "potassium deficiency": "nutrient_deficiency",
    "waterlogging": "water_stress",
    "drought stress": "water_stress",
    "viral infection": "disease",
    "fungal infection": "disease",
    "bacterial infection": "disease",
    "aphid infestation": "pest",
    "fall armyworm infestation": "pest",
}


def check_category(hypothesis: Hypothesis):
    cause = hypothesis.cause.strip().lower()
    expected_category = CAUSE_CATEGORY_RULES.get(cause)

    if expected_category is None:
        return {
            "status": "needs_review",
            "message": "No exact taxonomy rule exists for this cause.",
        }

    if hypothesis.category != expected_category:
        return {
            "status": "rejected",
            "message": (
                f"Category mismatch: '{cause}' should be "
                f"'{expected_category}', not '{hypothesis.category}'."
            ),
        }

    return {
        "status": "passed",
        "message": "Cause and category match.",
    }
