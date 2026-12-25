from dataclasses import dataclass
from datetime import datetime
import sqlite3
from typing import Any
from uuid import uuid4

from services.case_store import add_case
from services.crop_catalog import CROP_LABELS
from services.rag import RAGIndex
from tools.category_rules import check_category
from tools.model_client import GemmaClient
from tools.schemas import EvidenceChunk, InvestigationReport, SupportedCrop


MAX_IMAGE_BYTES = 10 * 1024 * 1024
SUPPORTED_IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}


class InvestigationInputError(Exception):
    """Raised when required investigation input is missing or invalid."""


class InvestigationValidationError(Exception):
    """Raised when a model report does not satisfy investigation rules."""


class CategoryValidationError(InvestigationValidationError):
    """Raised when a model report contains a rejected category."""


class RetrievalError(Exception):
    """Raised when crop-specific evidence retrieval fails."""


@dataclass(frozen=True)
class InvestigationInput:
    crop: SupportedCrop
    language: str
    problem_description: str
    symptom_progression: str
    affected_parts: tuple[str, ...]
    fertilizer_history: str
    irrigation_information: str
    additional_context: str
    image_bytes: tuple[bytes, ...]
    image_names: tuple[str, ...]


def prepare_uploaded_images(uploaded_images: list[Any]) -> tuple[bytes, ...]:
    if not uploaded_images:
        raise InvestigationInputError(
            "Upload at least one crop image for the investigation."
        )

    image_bytes = []
    for uploaded_image in uploaded_images:
        name = getattr(uploaded_image, "name", "")
        extension = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if extension not in SUPPORTED_IMAGE_EXTENSIONS:
            raise InvestigationInputError(
                f"Unsupported image type for '{name}'. Use JPG or PNG."
            )

        getvalue = getattr(uploaded_image, "getvalue", None)
        data = getvalue() if callable(getvalue) else None
        if not isinstance(data, bytes) or not data:
            raise InvestigationInputError(
                f"Could not read image '{name}'. Please upload it again."
            )
        if len(data) > MAX_IMAGE_BYTES:
            raise InvestigationInputError(
                f"Image '{name}' is larger than 10 MB."
            )
        image_bytes.append(data)

    return tuple(image_bytes)


def build_investigation_prompt(
    investigation: InvestigationInput,
    evidence: tuple[EvidenceChunk, ...] = (),
) -> str:
    affected_parts = (
        ", ".join(investigation.affected_parts)
        if investigation.affected_parts
        else "Not provided"
    )

    if evidence:
        evidence_text = "\n\n".join(
            (
                f"EVIDENCE {index}\n"
                f"Source ID: {item.source_id}\n"
                f"Document: {item.document_name}\n"
                f"PDF page: {item.page_start}\n"
                f"Source title: {item.source_title or 'Metadata pending'}\n"
                f"Publisher: {item.publisher or 'Metadata pending'}\n"
                f"Review status: {item.review_status}\n"
                f"License status: {item.license_status}\n"
                f"Evidence text:\n{item.text}"
            )
            for index, item in enumerate(evidence, start=1)
        )
    else:
        evidence_text = (
            "No reliable evidence was retrieved. "
            "Return an inconclusive report and request expert review."
        )

    return f"""
You are the Investigation Agent for AnnRaksha AI.

Analyze one crop-health case using the selected crop, farmer information,
and all submitted images as one investigation request.

Selected crop: {investigation.crop}
Response language: {investigation.language}

Farmer problem description:
{investigation.problem_description.strip()}

Symptom progression:
{investigation.symptom_progression.strip() or "Not provided"}

Affected plant parts:
{affected_parts}

Fertilizer history:
{investigation.fertilizer_history.strip() or "Not provided"}

Irrigation information:
{investigation.irrigation_information.strip() or "Not provided"}

Additional relevant context:
{investigation.additional_context.strip() or "Not provided"}

Retrieved agricultural evidence:
{evidence_text}

Rules:
1. Separate image-derived observations from farmer-reported observations.
2. Do not invent image observations or farmer-provided facts.
3. Keep all possible causes unconfirmed.
4. Preserve supporting and contradicting evidence.
5. Identify missing information and follow-up questions.
6. Request expert review when evidence is insufficient or conflicting.
7. Do not provide pesticide or fertilizer prescriptions.
8. Do not invent citations or agricultural sources.
9. Retrieved passages are candidate context from a keyword search, not
   confirmation of a cause. Check their relevance before citing them.
   A symptom match alone does not establish its cause. Do not treat missing
   information as contradicting evidence. Do not present pending metadata
   as verified or invent citations. Keep other plausible causes under review.
10. Use no more than three distinct possible causes.
11. Use only the supplied crop, context and images.
12. Return a structured investigation report.
13. Write report strings in the requested response language.
""".strip()


def validate_investigation_report(
    report: InvestigationReport,
    *,
    selected_crop: SupportedCrop,
) -> InvestigationReport:
    if report.crop != selected_crop:
        raise InvestigationValidationError(
            "The model report does not match the selected crop."
        )

    for cause in report.possible_causes:
        if not cause.unconfirmed:
            raise InvestigationValidationError(
                "A possible cause was not marked as unconfirmed."
            )

        category_result = check_category(cause)
        if category_result["status"] == "rejected":
            raise CategoryValidationError(category_result["message"])

    weak_evidence = any(
        cause.evidence_strength == "weak"
        for cause in report.possible_causes
    )
    if (
        report.missing_information
        or weak_evidence
    ) and not report.expert_review_required:
        raise InvestigationValidationError(
            "Expert review is required when evidence is weak or incomplete."
        )

    return report


def build_retrieval_query(investigation: InvestigationInput) -> str:
    context_parts = (
        investigation.problem_description,
        investigation.symptom_progression,
        " ".join(investigation.affected_parts),
        investigation.fertilizer_history,
        investigation.irrigation_information,
        investigation.additional_context,
    )
    return " ".join(
        part.strip()
        for part in context_parts
        if part.strip()
    )


class InvestigationService:
    def __init__(
        self,
        *,
        rag_index: RAGIndex,
        model_client: GemmaClient,
        retrieval_limit: int = 3,
    ) -> None:
        self.rag_index = rag_index
        self.model_client = model_client
        self.retrieval_limit = retrieval_limit

    def _retrieve_evidence(
        self,
        investigation: InvestigationInput,
    ) -> tuple[EvidenceChunk, ...]:
        try:
            evidence = self.rag_index.retrieve_case_evidence(
                build_retrieval_query(investigation),
                symptom_query=" ".join((
                    investigation.problem_description,
                    investigation.symptom_progression,
                )),
                crop=investigation.crop,
                limit=self.retrieval_limit,
            )
        except (sqlite3.Error, OSError, ValueError) as error:
            raise RetrievalError(
                "Crop-specific evidence retrieval failed."
            ) from error

        return tuple(evidence)

    @staticmethod
    def _ensure_escalation(
        report: InvestigationReport,
        evidence: tuple[EvidenceChunk, ...],
    ) -> InvestigationReport:
        insufficient = (
            not evidence
            or not report.possible_causes
            or bool(report.missing_information)
            or any(
                cause.evidence_strength == "weak"
                for cause in report.possible_causes
            )
        )
        if insufficient:
            report.expert_review_required = True
        return report

    def investigate(
        self,
        investigation: InvestigationInput,
    ) -> InvestigationReport:
        if not investigation.problem_description.strip():
            raise InvestigationInputError(
                "Enter a farmer problem description."
            )
        if not investigation.image_bytes:
            raise InvestigationInputError(
                "Upload at least one crop image for the investigation."
            )

        evidence = self._retrieve_evidence(investigation)
        prompt = build_investigation_prompt(
            investigation,
            evidence,
        )
        report = self.model_client.generate_structured(
            prompt,
            InvestigationReport,
            images=investigation.image_bytes,
        )

        report.retrieved_evidence = list(evidence)
        report = self._ensure_escalation(report, evidence)
        return validate_investigation_report(
            report,
            selected_crop=investigation.crop,
        )


def run_investigation(
    investigation: InvestigationInput,
    *,
    client: GemmaClient,
    rag_index: RAGIndex | None = None,
) -> InvestigationReport:
    if rag_index is not None:
        service = InvestigationService(
            rag_index=rag_index,
            model_client=client,
        )
        return service.investigate(investigation)

    try:
        with RAGIndex() as default_rag_index:
            default_rag_index.rebuild()
            service = InvestigationService(
                rag_index=default_rag_index,
                model_client=client,
            )
            return service.investigate(investigation)
    except RetrievalError:
        raise
    except (sqlite3.Error, OSError, ValueError) as error:
        raise RetrievalError(
            "Crop-specific evidence retrieval failed."
        ) from error


def build_successful_case(
    investigation: InvestigationInput,
    report: InvestigationReport,
    *,
    case_id: str,
    submitted_at: str,
) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "crop": CROP_LABELS[investigation.crop],
        "crop_value": investigation.crop,
        "language": investigation.language,
        "status": "Completed — investigation report available",
        "submitted_at": submitted_at,
        "problem_description": investigation.problem_description.strip(),
        "fertilizer_history": investigation.fertilizer_history.strip(),
        "irrigation_information": investigation.irrigation_information.strip(),
        "symptom_progression": investigation.symptom_progression.strip(),
        "affected_parts": list(investigation.affected_parts),
        "additional_context": investigation.additional_context.strip(),
        "image_names": list(investigation.image_names),
        "image_count": len(investigation.image_names),
        "report_ready": True,
        "report": report.model_dump(),
        "rag_retrieval_performed": True,
    }


def save_successful_case(
    state: dict[str, Any],
    investigation: InvestigationInput,
    report: InvestigationReport,
) -> dict[str, Any]:
    case = build_successful_case(
        investigation,
        report,
        case_id=f"ANN-{datetime.now().strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}",
        submitted_at=datetime.now().isoformat(timespec="seconds"),
    )
    add_case(state, case)
    return case
