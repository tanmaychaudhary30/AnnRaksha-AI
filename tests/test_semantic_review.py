"""Bounded source-review tests with simulated structured model responses."""
import json
import unittest

from services.investigation import InvestigationService
from tools.model_client import GeminiClient, ModelTimeoutError, MalformedModelOutputError
from tools.schemas import EvidenceReviewResult, InvestigationReport
from test_investigation import FakeClient, FakeRAGIndex, VALID_REPORT, make_evidence, make_input


class ReviewClient(FakeClient):
    def __init__(self, verdicts, *, error=None):
        draft = InvestigationReport.model_validate(VALID_REPORT)
        cause = draft.possible_causes[0]
        cause.evidence_strength = "strong"
        cause.supporting_evidence = ["EVIDENCE 1: yellowing may occur.", "Farmer reported yellowing."]
        super().__init__(draft)
        self.verdicts = verdicts
        self.review_error = error

    def generate_structured(self, prompt, response_model, **kwargs):
        if response_model is EvidenceReviewResult:
            self.calls.append({"prompt": prompt, "response_model": response_model, **kwargs})
            if self.review_error:
                raise self.review_error
            return EvidenceReviewResult.model_validate({"assessments": [
                {"claim_id": key, "verdict": verdict} for key, verdict in self.verdicts
            ]})
        return super().generate_structured(prompt, response_model, **kwargs)


class HostedReviewClient(ReviewClient, GeminiClient):
    """Exercise production type selection without network or credentials."""


class SemanticReviewTests(unittest.TestCase):
    def run_case(self, client, *, enabled=True, evidence=None):
        service = InvestigationService(
            model_client=client,
            rag_index=FakeRAGIndex([make_evidence()] if evidence is None else evidence),
            semantic_review=enabled,
        )
        report = service.investigate(make_input())
        self.assertTrue(report.expert_review_required)
        self.assertEqual(report.diagnosis_status, "inconclusive")
        self.assertIsNone(report.treatment_recommendation)
        self.assertTrue(all(cause.unconfirmed for cause in report.possible_causes))
        return report

    def test_hosted_default_reviews_numbered_claim_only(self):
        client = HostedReviewClient([("C1-S1", "supported")])
        report = self.run_case(client, enabled=None)
        self.assertEqual(len(client.calls), 3)
        self.assertEqual(report.possible_causes[0].evidence_strength, "moderate")
        last = client.calls[-1]
        self.assertNotIn("images", last)
        payload = json.loads(last["prompt"].split("\n", 1)[1])
        self.assertEqual(len(payload["claims"]), 1)
        self.assertEqual(payload["claims"][0]["passages"][0]["text"], make_evidence().text)
        self.assertNotIn("No laboratory report", last["prompt"])
        self.assertIn("1/1", report.agent_trace[-2].outcome)

    def test_insufficient_claim_removed_and_downgraded(self):
        client = ReviewClient([("C1-S1", "insufficient")])
        report = self.run_case(client)
        cause = report.possible_causes[0]
        self.assertEqual(cause.evidence_strength, "weak")
        self.assertEqual(cause.supporting_evidence, ["Farmer reported yellowing."])
        self.assertTrue(any("insufficient" in note and "EVIDENCE 1" in note
                            for note in report.validation_notes))

    def test_contradicted_source_not_retained_as_support(self):
        client = ReviewClient([("C1-S1", "contradicted")])
        report = self.run_case(client)
        self.assertEqual(report.possible_causes[0].evidence_strength, "weak")
        self.assertNotIn("EVIDENCE 1: yellowing may occur.",
                         report.possible_causes[0].supporting_evidence)

    def test_missing_duplicate_or_unknown_ids_fail_closed(self):
        for verdicts in ([], [("C1-S1", "supported"), ("C1-S1", "supported")],
                         [("C9-S9", "supported")],
                         [("C1-S1", "supported"), ("C9-S9", "supported")]):
            with self.subTest(verdicts=verdicts):
                report = self.run_case(ReviewClient(verdicts))
                self.assertEqual(report.possible_causes[0].evidence_strength, "weak")
                self.assertIn("no review verdicts accepted", report.agent_trace[-2].outcome)

    def test_review_failure_preserves_conservative_report(self):
        for error in (ModelTimeoutError("timeout"), MalformedModelOutputError("bad schema")):
            with self.subTest(error=type(error)):
                client = ReviewClient([], error=error)
                report = self.run_case(client)
                self.assertEqual(len(client.calls), 3)
                self.assertEqual(report.possible_causes[0].evidence_strength, "weak")
                self.assertIn("unavailable", report.agent_trace[-2].outcome)

    def test_local_default_no_extra_request(self):
        client = ReviewClient([])
        report = self.run_case(client, enabled=None)
        self.assertEqual(len(client.calls), 2)
        self.assertIn("Not enabled", report.agent_trace[-2].outcome)

    def test_no_numbered_claims_skips_review(self):
        client = ReviewClient([])
        client.report.possible_causes[0].supporting_evidence = ["Farmer reported yellowing."]
        report = self.run_case(client)
        self.assertEqual(len(client.calls), 2)
        self.assertIn("Skipped", report.agent_trace[-2].outcome)
        self.assertEqual(report.possible_causes[0].evidence_strength, "weak")

    def test_invalid_reference_not_sent(self):
        client = ReviewClient([])
        client.report.possible_causes[0].supporting_evidence = ["EVIDENCE 2: yellowing."]
        report = self.run_case(client)
        self.assertEqual(len(client.calls), 2)
        self.assertEqual(report.possible_causes[0].supporting_evidence, [])
        self.assertIn("invalid references", report.agent_trace[-2].outcome)

    def test_limits_skip_oversized_source_without_truncation(self):
        client = ReviewClient([])
        evidence = make_evidence().model_copy(update={"text": "x" * 25000})
        report = self.run_case(client, evidence=[evidence])
        self.assertEqual(len(client.calls), 2)
        self.assertEqual(report.possible_causes[0].evidence_strength, "weak")
        self.assertIn("review limits", report.agent_trace[-2].outcome)

    def test_limit_at_most_twelve_claims(self):
        client = ReviewClient([(f"C1-S{i}", "supported") for i in range(1, 13)])
        client.report.possible_causes[0].supporting_evidence = [
            f"EVIDENCE 1: claim {i}" for i in range(13)
        ]
        report = self.run_case(client)
        payload = json.loads(client.calls[-1]["prompt"].split("\n", 1)[1])
        self.assertEqual(len(payload["claims"]), 12)
        self.assertEqual(len(report.possible_causes[0].supporting_evidence), 12)
        self.assertEqual(report.possible_causes[0].evidence_strength, "weak")


if __name__ == "__main__":
    unittest.main()
