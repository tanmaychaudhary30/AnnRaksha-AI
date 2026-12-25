import unittest
import sqlite3
from types import SimpleNamespace

from services.investigation import (
    CategoryValidationError,
    InvestigationInput,
    InvestigationInputError,
    InvestigationService,
    MAX_IMAGE_BYTES,
    RetrievalError,
    build_investigation_prompt,
    prepare_uploaded_images,
    run_investigation,
    save_successful_case,
)
from tools.model_client import (
    MalformedModelOutputError,
    ModelConnectionError,
)
from tools.schemas import EvidenceChunk, InvestigationReport


VALID_REPORT = {
    "crop": "tomato",
    "observations": [
        {
            "symptom": "Older leaves turning yellow",
            "source": "farmer_description",
        },
        {
            "symptom": "Brown leaf margins",
            "source": "image_derived",
        },
    ],
    "possible_causes": [
        {
            "cause": "Nitrogen deficiency",
            "category": "nutrient_deficiency",
            "supporting_evidence": ["Older leaves turning yellow"],
            "contradicting_evidence": ["Fertilizer was applied recently"],
            "evidence_strength": "weak",
            "unconfirmed": True,
        }
    ],
    "missing_information": ["Soil test results"],
    "follow_up_questions": ["What fertilizer was applied?"],
    "diagnosis_status": "inconclusive",
    "expert_review_required": True,
    "treatment_recommendation": None,
}


def make_input(
    *,
    image_bytes: tuple[bytes, ...] = (b"first", b"second"),
) -> InvestigationInput:
    return InvestigationInput(
        crop="tomato",
        language="en",
        problem_description="Older leaves are turning yellow.",
        symptom_progression="Symptoms started this week.",
        affected_parts=("Leaves", "Stem"),
        fertilizer_history="Fertilizer applied recently.",
        irrigation_information="Watered every two days.",
        additional_context="No laboratory report is available.",
        image_bytes=image_bytes,
        image_names=("leaf-1.jpg", "leaf-2.png"),
    )


class FakeClient:
    def __init__(self, report=None, error=None):
        self.report = report or InvestigationReport.model_validate(VALID_REPORT)
        self.error = error
        self.calls = []

    def generate_structured(self, prompt, response_model, **kwargs):
        self.calls.append({
            "prompt": prompt,
            "response_model": response_model,
            **kwargs,
        })
        if self.error:
            raise self.error
        return self.report


class FakeRAGIndex:
    def __init__(self, evidence=None, error=None):
        self.evidence = evidence or []
        self.error = error
        self.calls = []

    def retrieve_case_evidence(self, query, *, symptom_query, crop, limit):
        self.calls.append({
            "query": query,
            "crop": crop,
            "symptom_query": symptom_query,
            "limit": limit,
        })
        if self.error:
            raise self.error
        return self.evidence


def make_evidence() -> EvidenceChunk:
    return EvidenceChunk(
        source_id="TOMATO-001",
        crop="tomato",
        document_name="tomato_ipm_icar.pdf",
        source_title="Tomato IPM source",
        publisher="ICAR-NCIPM",
        authors="Raghavendra K.V.",
        publication_date="February 2023",
        source_url="https://ncipm.icar.gov.in",
        topics="Tomato pests",
        review_status="inspected",
        license_status="unverified",
        page_start=1,
        page_end=1,
        text="Whitefly can cause leaf curling.",
        cleaned=False,
        uncertain=False,
    )


class InvestigationServiceTests(unittest.TestCase):
    def test_form_request_construction_forwards_all_context_and_images(self):
        investigation = make_input()
        client = FakeClient()
        rag_index = FakeRAGIndex(evidence=[make_evidence()])

        report = run_investigation(
            investigation,
            client=client,
            rag_index=rag_index,
        )

        self.assertEqual(report.crop, "tomato")
        self.assertEqual(len(client.calls), 1)
        call = client.calls[0]
        self.assertIs(call["response_model"], InvestigationReport)
        self.assertEqual(call["images"], investigation.image_bytes)
        self.assertEqual(rag_index.calls[0]["crop"], "tomato")
        self.assertEqual(rag_index.calls[0]["limit"], 3)
        self.assertEqual(
            rag_index.calls[0]["symptom_query"],
            "Older leaves are turning yellow. Symptoms started this week.",
        )
        self.assertEqual(report.retrieved_evidence, [make_evidence()])
        for expected in (
            "tomato",
            investigation.problem_description,
            investigation.symptom_progression,
            "Leaves",
            investigation.fertilizer_history,
            investigation.irrigation_information,
            investigation.additional_context,
            "Retrieved agricultural evidence",
        ):
            self.assertIn(expected, call["prompt"])

    def test_no_uploaded_images_is_rejected(self):
        with self.assertRaises(InvestigationInputError):
            run_investigation(
                make_input(image_bytes=()),
                client=FakeClient(),
                rag_index=FakeRAGIndex(),
            )

    def test_category_validation_failure_is_rejected(self):
        invalid_report = InvestigationReport.model_validate({
            **VALID_REPORT,
            "possible_causes": [{
                **VALID_REPORT["possible_causes"][0],
                "cause": "Fertilizer burn",
                "category": "nutrient_deficiency",
            }],
        })

        with self.assertRaises(CategoryValidationError):
            run_investigation(
                make_input(),
                client=FakeClient(report=invalid_report),
                rag_index=FakeRAGIndex(evidence=[make_evidence()]),
            )

    def test_successful_case_creation_preserves_report_and_inputs(self):
        investigation = make_input()
        report = InvestigationReport.model_validate(VALID_REPORT)
        state = {}

        case = save_successful_case(state, investigation, report)

        self.assertEqual(len(state["annraksha_cases"]), 1)
        self.assertTrue(case["report_ready"])
        self.assertEqual(case["report"], report.model_dump())
        self.assertEqual(case["problem_description"], "Older leaves are turning yellow.")
        self.assertTrue(case["rag_retrieval_performed"])

    def test_failed_investigation_does_not_create_successful_case(self):
        state = {}
        client = FakeClient(error=ModelConnectionError("offline"))

        with self.assertRaises(ModelConnectionError):
            run_investigation(
                make_input(),
                client=client,
                rag_index=FakeRAGIndex(evidence=[make_evidence()]),
            )

        self.assertNotIn("annraksha_cases", state)

    def test_prepare_uploaded_images_forwards_multiple_files(self):
        uploaded = [
            SimpleNamespace(name="leaf-1.jpg", getvalue=lambda: b"first"),
            SimpleNamespace(name="leaf-2.png", getvalue=lambda: b"second"),
        ]

        self.assertEqual(
            prepare_uploaded_images(uploaded),
            (b"first", b"second"),
        )

    def test_prepare_uploaded_images_rejects_unsupported_file(self):
        uploaded = [
            SimpleNamespace(name="leaf.gif", getvalue=lambda: b"gif"),
        ]

        with self.assertRaises(InvestigationInputError):
            prepare_uploaded_images(uploaded)

    def test_prepare_uploaded_images_rejects_oversized_file(self):
        uploaded = [
            SimpleNamespace(
                name="leaf.jpg",
                getvalue=lambda: b"x" * (MAX_IMAGE_BYTES + 1),
            ),
        ]

        with self.assertRaises(InvestigationInputError):
            prepare_uploaded_images(uploaded)

    def test_build_prompt_includes_retrieved_evidence_provenance(self):
        prompt = build_investigation_prompt(
            make_input(),
            (make_evidence(),),
        )

        self.assertIn("Source ID: TOMATO-001", prompt)
        self.assertIn("Document: tomato_ipm_icar.pdf", prompt)
        self.assertIn("PDF page: 1", prompt)

    def test_insufficient_evidence_forces_expert_escalation(self):
        service = InvestigationService(
            rag_index=FakeRAGIndex(evidence=[]),
            model_client=FakeClient(),
        )

        report = service.investigate(make_input())

        self.assertTrue(report.expert_review_required)
        self.assertEqual(report.diagnosis_status, "inconclusive")
        self.assertEqual(report.retrieved_evidence, [])

    def test_invalid_model_output_is_explicit(self):
        client = FakeClient(
            error=MalformedModelOutputError("invalid JSON")
        )
        service = InvestigationService(
            rag_index=FakeRAGIndex(evidence=[make_evidence()]),
            model_client=client,
        )

        with self.assertRaises(MalformedModelOutputError):
            service.investigate(make_input())

    def test_retrieval_failure_is_explicit(self):
        service = InvestigationService(
            rag_index=FakeRAGIndex(
                error=sqlite3.OperationalError("database unavailable")
            ),
            model_client=FakeClient(),
        )

        with self.assertRaises(RetrievalError):
            service.investigate(make_input())


if __name__ == "__main__":
    unittest.main()
