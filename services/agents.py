"""Specialized crop investigation roles; one shared configured model, no new dependencies."""

import re
from typing import TYPE_CHECKING

from tools.category_rules import check_category
from tools.model_client import GemmaClient, GeminiClient
from tools.schemas import (
    InvestigationDraft,
    InvestigationReport,
    Observation,
    VisualObservationResult,
)

if TYPE_CHECKING:
    from services.investigation import InvestigationInput


class ObservationAgent:
    """Use the vision tool only for visible observations, not diagnosis."""
    def __init__(self, client: GemmaClient | GeminiClient) -> None:
        self.client = client

    def observe(self, investigation: "InvestigationInput") -> VisualObservationResult:
        prompt = (
            f"Selected crop: {investigation.crop}. "
            f"Response language: {investigation.language}. "
            "Inspect all supplied crop images. Return concise, directly visible "
            "symptoms and an image-quality assessment. If a symptom cannot be "
            "seen, do not invent it. Do not infer duration, farmer management, "
            "disease, pest identity, or diagnosis. An empty list is acceptable "
            "if no reliable visible symptom can be identified."
        )
        return self.client.generate_structured(
            prompt, VisualObservationResult, images=investigation.image_bytes,
        )

    @staticmethod
    def farmer_observations(investigation: "InvestigationInput") -> list[Observation]:
        # Preserve literal farmer inputs rather than ask a model to reconstruct them.
        texts = [
            investigation.problem_description,
            investigation.symptom_progression,
        ]
        texts.extend(
            line.partition(":")[2]
            for line in investigation.additional_context.splitlines()
            if line.startswith("Follow-up answer:")
        )
        return [
            Observation(symptom=value, source="farmer_description")
            for value in dict.fromkeys(text.strip() for text in texts)
            if value and value.lower() != "i don't know"
        ]


class InvestigationAgent:
    """Compare competing hypotheses using observed symptoms and retrieved context."""
    def __init__(self, client: GemmaClient | GeminiClient) -> None:
        self.client = client

    def analyze(self, prompt: str) -> InvestigationDraft:
        # No repeated photo encoding. Farmer and visual observations are already
        # supplied in the prompt and are not generated again in this schema.
        return self.client.generate_structured(prompt, InvestigationDraft)


class ValidationAgent:
    """Apply explicit checks and conservative ranking, not semantic proof."""
    _STRENGTH = {"strong": 0, "moderate": 1, "weak": 2}

    def validate(
        self, report: InvestigationReport, *, selected_crop: str,
    ) -> InvestigationReport:
        from services.investigation import validate_investigation_report

        # Preserve the existing safety/crop/category rejection behavior.
        report = validate_investigation_report(report, selected_crop=selected_crop)
        notes = []
        evidence_count = len(report.retrieved_evidence)

        if not evidence_count:
            notes.append("No agricultural passage was retrieved; hypotheses are weak.")
        for cause in report.possible_causes:
            category = check_category(cause)
            if category["status"] == "needs_review":
                notes.append(f"{cause.cause}: category needs expert review.")
            if re.search(r"\bor\b", cause.cause, re.I):
                notes.append(f"{cause.cause}: may combine distinct alternatives.")
                cause.evidence_strength = "weak"
            refs = [
                int(number)
                for item in cause.supporting_evidence + cause.contradicting_evidence
                for number in re.findall(r"\bevidence\s+(\d+)\b", item, re.I)
            ]
            if any(number < 1 or number > evidence_count for number in refs):
                notes.append(f"{cause.cause}: invalid numbered evidence reference.")
                cause.evidence_strength = "weak"
            if not evidence_count:
                cause.evidence_strength = "weak"

        report.possible_causes.sort(key=lambda cause: self._STRENGTH[cause.evidence_strength])
        report.expert_review_required = True
        report.validation_notes = notes + [
            "Evidence references and basic rule checks do not establish semantic "
            "support or a diagnosis. Ranked strengths are qualitative, not probabilities."
        ]
        return report
