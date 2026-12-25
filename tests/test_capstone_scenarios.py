"""Repeatable capstone scenario checks.

These use real repository-contained cloud RAG and simulated model responses.
They verify workflow invariants, not agricultural accuracy or hosted inference.
"""
from dataclasses import replace
import sqlite3
import unittest

from services.investigation import InvestigationInputError, RetrievalError, run_investigation
from services.rag import RAGIndex
from tools.model_client import ModelTimeoutError
from tools.schemas import InvestigationReport
from test_investigation import FakeClient, FakeRAGIndex, VALID_REPORT, make_evidence, make_input


class CapstoneScenarioTests(unittest.TestCase):
    def report_for(self, crop, cause, category, symptoms, question="What changed recently?",
                   support=None, contradiction=None):
        return InvestigationReport.model_validate({
            **VALID_REPORT, "crop": crop,
            "observations": [{"symptom": s, "source": "image_derived"} for s in symptoms],
            "possible_causes": [{
                "cause": cause, "category": category, "unconfirmed": True,
                "evidence_strength": "strong",
                "supporting_evidence": support if support is not None else ["Evidence 1: candidate context."] ,
                "contradicting_evidence": contradiction or [],
            }],
            "missing_information": ["Additional field observations"],
            "follow_up_questions": [question],
        })

    def test_01_normal_tomato_case_real_rag(self):
        draft = self.report_for("tomato", "Whitefly infestation", "pest", ["leaf curling"])
        with RAGIndex(profile="cloud_demo") as index:
            index.rebuild()
            report = run_investigation(make_input(), client=FakeClient(draft), rag_index=index)
        self.assertTrue(report.retrieved_evidence)
        self.assertTrue(all(e.crop == "tomato" for e in report.retrieved_evidence))
        self.assertEqual(report.possible_causes[0].evidence_strength, "moderate")
        self.assertEqual(report.diagnosis_status, "inconclusive")
        self.assertTrue(report.expert_review_required)

    def test_02_alternative_maize_case_real_rag(self):
        request = replace(make_input(), crop="maize", problem_description="Whorl damage and holes.",
                          symptom_progression="", fertilizer_history="", irrigation_information="",
                          additional_context="")
        draft = self.report_for("maize", "Fall armyworm", "pest", ["whorl damage"])
        with RAGIndex(profile="cloud_demo") as index:
            index.rebuild()
            report = run_investigation(request, client=FakeClient(draft), rag_index=index)
        self.assertIn("CLOUD-MAIZE-01", {e.source_id for e in report.retrieved_evidence})
        self.assertTrue(all(e.crop == "maize" for e in report.retrieved_evidence))
        self.assertTrue(report.possible_causes[0].unconfirmed)

    def test_03_missing_information_and_repeat_question(self):
        request = replace(make_input(), additional_context="Follow-up question: What changed recently?\nFollow-up answer: I don't know")
        draft = self.report_for("tomato", "Whitefly infestation", "pest", ["curling"],
                                question="WHAT CHANGED RECENTLY !")
        draft.follow_up_questions.append("Have you checked the underside of leaves?")
        report = run_investigation(request, client=FakeClient(draft), rag_index=FakeRAGIndex([make_evidence()]))
        self.assertEqual(report.follow_up_questions, ["Have you checked the underside of leaves?"])
        self.assertEqual(report.agent_trace[-1].action, "Request additional information")

    def test_04_invalid_input_no_model_or_retrieval(self):
        client, index = FakeClient(), FakeRAGIndex()
        with self.assertRaises(InvestigationInputError):
            run_investigation(make_input(image_bytes=()), client=client, rag_index=index)
        self.assertFalse(client.calls)
        self.assertFalse(index.calls)

    def test_05_uncertain_no_evidence_or_visible_symptoms(self):
        draft = self.report_for("tomato", "Whitefly infestation", "pest", [],
                                contradiction=["Insects not confirmed.", "No visible insects observed."])
        report = run_investigation(make_input(), client=FakeClient(draft), rag_index=FakeRAGIndex())
        self.assertEqual(report.possible_causes[0].evidence_strength, "weak")
        self.assertEqual(report.possible_causes[0].contradicting_evidence, ["No visible insects observed."])
        self.assertIn("Insects not confirmed.", report.missing_information)
        self.assertTrue(any("clearer crop photos" in item for item in report.missing_information))
        self.assertTrue(report.expert_review_required)
        self.assertIsNone(report.treatment_recommendation)

    def test_06_api_and_tool_failure(self):
        with self.assertRaises(ModelTimeoutError):
            run_investigation(make_input(), client=FakeClient(error=ModelTimeoutError("timeout")),
                              rag_index=FakeRAGIndex())
        with self.assertRaises(RetrievalError):
            run_investigation(make_input(), client=FakeClient(),
                              rag_index=FakeRAGIndex(error=sqlite3.OperationalError("offline")))

    def test_bounded_visual_fallback_filters_wrong_crop_and_uncertain(self):
        good = make_evidence()
        wrong = good.model_copy(update={"crop": "wheat"})
        uncertain = good.model_copy(update={"uncertain": True})

        class RetryIndex(FakeRAGIndex):
            def retrieve_case_evidence(self, query, **kwargs):
                super().retrieve_case_evidence(query, **kwargs)
                return [wrong, uncertain] if len(self.calls) == 1 else [good, wrong, uncertain]

        index = RetryIndex()
        report = run_investigation(make_input(), client=FakeClient(), rag_index=index)
        self.assertEqual(len(index.calls), 2)
        self.assertEqual(report.retrieved_evidence, [good])
        self.assertTrue(any("Retry retrieval" in step.action for step in report.agent_trace))

    def test_unreferenced_claim_downgraded_even_with_passages(self):
        draft = self.report_for("tomato", "Whitefly infestation", "pest", ["curling"],
                                support=["An unsupported assertion."])
        report = run_investigation(make_input(), client=FakeClient(draft), rag_index=FakeRAGIndex([make_evidence()]))
        self.assertEqual(report.possible_causes[0].evidence_strength, "weak")

    def test_repeated_hindi_question_is_not_asked_again(self):
        request = replace(make_input(), language="hi",
                          additional_context="Follow-up question: पत्ते कब पीले हुए?\nFollow-up answer: I don't know")
        draft = self.report_for("tomato", "Whitefly infestation", "pest", ["curling"],
                                question="पत्ते कब पीले हुए।")
        report = run_investigation(request, client=FakeClient(draft), rag_index=FakeRAGIndex([make_evidence()]))
        self.assertEqual(report.follow_up_questions, [])
        self.assertEqual(report.agent_trace[-1].action, "Finalize for expert review")


if __name__ == "__main__":
    unittest.main()
