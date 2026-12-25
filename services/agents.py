"""Specialized crop investigation roles; one shared configured model, no new dependencies."""

import re
import unicodedata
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
                cause.evidence_strength = "weak"
            if re.search(r"\bor\b", cause.cause, re.I):
                notes.append(f"{cause.cause}: may combine distinct alternatives.")
                cause.evidence_strength = "weak"

            # Move explicit lack-of-information statements out of contradiction.
            # This is intentionally a conservative phrase guard, not semantic analysis.
            retained = []
            for item in cause.contradicting_evidence:
                if re.search(
                    r"\b(?:not confirmed|not provided|not available|not assessed|"
                    r"not checked|not measured|unknown|no information|no data|"
                    r"no evidence provided)\b", item, re.I,
                ):
                    report.missing_information.append(item)
                    notes.append(f"{cause.cause}: missing confirmation is not a contradiction.")
                else:
                    retained.append(item)
            cause.contradicting_evidence = retained

            def refs_in(items):
                return [
                    int(number)
                    for item in items
                    for number in re.findall(r"\bevidence\s+(\d+)\b", item, re.I)
                ]

            support_refs = refs_in(cause.supporting_evidence)
            refs = support_refs + refs_in(cause.contradicting_evidence)
            if any(number < 1 or number > evidence_count for number in refs):
                notes.append(f"{cause.cause}: invalid numbered evidence reference.")
                cause.evidence_strength = "weak"
            if not any(1 <= number <= evidence_count for number in support_refs):
                notes.append(f"{cause.cause}: no traceable numbered source in supporting evidence.")
                cause.evidence_strength = "weak"
            elif cause.evidence_strength == "strong":
                # A valid reference is not proof that it supports the claim.
                cause.evidence_strength = "moderate"
                notes.append(f"{cause.cause}: strong evidence requires independent review.")
        report.missing_information = list(dict.fromkeys(report.missing_information))
        report.possible_causes.sort(key=lambda cause: self._STRENGTH[cause.evidence_strength])
        report.expert_review_required = True
        report.validation_notes = notes + [
            "Evidence references and basic rule checks do not establish semantic "
            "support or a diagnosis. Ranked strengths are qualitative, not probabilities."
        ]
        return report


def _question_key(question: str) -> str:
    """Normalize punctuation and whitespace without discarding Hindi vowel marks."""
    return " ".join(
        "".join(" " if unicodedata.category(char).startswith("P") else char
                for char in unicodedata.normalize("NFKC", question).casefold()).split()
    )


class SupervisorPolicy:
    """Bounded, inspectable decisions based on evidence, observation and case history."""

    def choose_next_action(
        self, report: InvestigationReport, *,
        investigation: "InvestigationInput",
    ) -> tuple[str, str]:
        previous = {
            _question_key(line.partition(":")[2])
            for line in investigation.additional_context.splitlines()
            if line.startswith("Follow-up question:")
        }
        candidates = list(report.follow_up_questions)
        report.follow_up_questions = []
        for question in candidates:
            key = _question_key(question)
            if key and key not in previous:
                report.follow_up_questions = [question.strip()]
                break
        if not report.missing_information:
            report.follow_up_questions = []
        if report.follow_up_questions:
            return "Request additional information", "One unanswered model-selected question."
        if previous and candidates:
            return "Finalize for expert review", "No new useful question; avoid repeating prior requests."
        return "Finalize for expert review", "No further question available; preserve uncertainty."
