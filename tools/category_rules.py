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
    "fall armyworm": "pest",
    "whitefly": "pest",
    "whitefly infestation": "pest",
    "whitefly (bemisia tabaci) infestation": "pest",
    "mustard aphid": "pest",
    "mustard aphid infestation": "pest",
    "pod borer": "pest",
    "gram pod borer": "pest",
    "chickpea pod borer": "pest",
    "bacterial wilt": "disease",
    "fusarium wilt": "disease",
    "early blight": "disease",
    "late blight": "disease",
    "rice blast": "disease",
    "rice brown spot": "disease",
    "brown spot": "disease",
    "stripe rust": "disease",
    "yellow rust": "disease",
    "white rust": "disease",
    "nutrient deficiency": "nutrient_deficiency",
    "water stress": "water_stress",
    "irrigation stress": "water_stress",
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
