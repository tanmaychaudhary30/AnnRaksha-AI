from tools.schemas import InvestigationReport


def get_demo_report() -> InvestigationReport:
    return InvestigationReport.model_validate({
        "crop": "tomato",
        "observations": [
            {
                "symptom": "Demo: a farmer-described symptom placeholder",
                "source": "farmer_description",
            },
            {
                "symptom": "Demo: an image-derived observation placeholder",
                "source": "image_derived",
            },
        ],
        "possible_causes": [
            {
                "cause": "Example hypothesis",
                "category": "other",
                "supporting_evidence": [
                    "Demo placeholder — replace with retrieved evidence"
                ],
                "contradicting_evidence": [
                    "Demo placeholder — replace with conflicting evidence"
                ],
                "evidence_strength": "weak",
                "unconfirmed": True,
            }
        ],
        "missing_information": [
            "Demo placeholder — real missing information is not available"
        ],
        "follow_up_questions": [
            "Demo placeholder — replace with a real follow-up question"
        ],
        "diagnosis_status": "inconclusive",
        "expert_review_required": True,
        "treatment_recommendation": None,
    })


def get_demo_recent_cases() -> list[dict[str, str]]:
    return [
        {
            "case_id": "DEMO-001",
            "crop": "Tomato",
            "status": "Demo report preview",
            "updated": "Illustrative only",
        },
        {
            "case_id": "DEMO-002",
            "crop": "Rice",
            "status": "Demo report preview",
            "updated": "Illustrative only",
        },
    ]
