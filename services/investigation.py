from dataclasses import dataclass
from datetime import datetime
import sqlite3
import json
from hashlib import sha256
from typing import Any
from uuid import uuid4

from services.case_store import add_case
from services.agents import ObservationAgent, InvestigationAgent, ValidationAgent, SupervisorPolicy, SemanticEvidenceReviewer
from services.crop_catalog import CROP_LABELS
from services.rag import RAGIndex
from tools.category_rules import check_category
from tools.model_client import GemmaClient, GeminiClient
from tools.weather import WeatherClient, WeatherContext, WeatherError, WeatherLocation
from tools.soil import SoilSample
from tools.schemas import (
    AgentStep, EvidenceChunk, InvestigationReport, Observation, SupportedCrop,
    VisualObservationResult,
)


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
    weather_location: WeatherLocation | None = None
    soil: SoilSample | None = None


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
    *,
    visual: VisualObservationResult | None = None,
    weather: WeatherContext | None = None,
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
                + (f"Note section: {item.page_start} (original summary, not a PDF quotation)\n"
                 if item.source_id.startswith("CLOUD-") else f"PDF page: {item.page_start}\n")
                + f"Source URL: {item.source_url or 'Metadata pending'}\n"
                + f"Source title: {item.source_title or 'Metadata pending'}\n"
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

    if visual is None:
        observation_context = "Analyze all submitted images."
    else:
        symptoms = "\n".join(f"- {item}" for item in visual.symptoms) or "None identified."
        observation_context = (
            "No raw images are supplied to this stage. Use only these "
            "unconfirmed visual observations from the Observation Agent:\n"
            f"{symptoms}\nImage quality: {visual.image_quality}"
        )

    if weather is not None and weather.snapshot is not None:
        # Public regional estimates only; do not send the selected town or coordinates
        # to the model. No weather text is put into the agricultural RAG search.
        weather_text = (
            "WEATHER CONTEXT (Open-Meteo, regional model estimates, not field readings):\n"
            + weather.snapshot.model_dump_json()
            + "\nRecent dates are modeled estimates, today and later dates forecasts. "
              "Use only supplied weather values and dates as contextual information, "
              "not proof of a disease or stress. Label any external weather claim WEATHER CONTEXT and never cite it as numbered agricultural evidence."
        )
    else:
        weather_text = ("WEATHER CONTEXT: unavailable or not requested. Do not invent local "
                        "weather values; farmer weather statements remain unverified. Do not label any claim WEATHER CONTEXT as if external data existed.")

    if investigation.soil is not None:
        soil_text = (
            "SOIL CONTEXT (user-entered, unverified by this app; not a regional estimate):\n"
            + investigation.soil.model_dump_json() + "\n"
            + "Deterministic completeness review: " + json.dumps(investigation.soil.review())
            + "\nThe reported ratings are copied from the source, not independently calculated. "
              "Use as contextual clues only. Cite actual reported parameters as SOIL PH, SOIL EC, "
              "SOIL OC, SOIL N, SOIL P, SOIL K, SOIL S, SOIL ZN, SOIL FE, SOIL CU, "
              "SOIL MN, SOIL B or SOIL TEXTURE. Do not cite missing parameters. "
              "For soil-marked hypothesis claims use qualitative interpretations only; "
              "do not restate numerical soil readings in free text. The backend displays "
              "exact reported measurements separately."
        )
    else:
        soil_text = ("SOIL CONTEXT: no structured soil sample supplied. Do not invent soil values or "
                     "ratings or cite a SOIL parameter as if supplied.")

    return f"""
You are the Investigation Agent for AnnRaksha AI.

Analyze one crop-health case using the selected crop and farmer information.
{observation_context}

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

{weather_text}

{soil_text}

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
14. Give one distinct cause per hypothesis. Cite a numbered passage only for
    a claim it actually supports. Use the literal marker EVIDENCE followed by its number even in Hindi. A disease listing is not a symptom description.
15. Contradictions must oppose that specific hypothesis, not another cause.
    Missing information is not contradiction. Prefer concise evidence statements.
16. If weather is supplied, consider plausible environmental or water stress and
    weather-related disease context when relevant. Forecasts cannot explain earlier
    symptoms. Weather alone cannot confirm a cause or irrigation need; do not infer
    soil moisture, leaf wetness, pest presence or farm rainfall from regional values.
17. If soil context is supplied, compare crop symptoms, soil properties, reported
    nutrient ratings and management history with retrieved agricultural passages.
    Do not convert nutrient units or oxide/elemental basis, invent a laboratory
    method, derive universal low/high thresholds, or assume the soil result proves
    a plant nutrient deficiency, toxicity, or disease. Do not give fertilizer doses.
    An unknown or old sample date is uncertainty, not a contradiction. Soil
    context is separate from numbered agricultural evidence.
18. Ask the single highest-priority unanswered follow-up question if needed. Do not repeat a question already asked, even if the answer was unknown. All cases
    remain inconclusive and will be evaluated by the Validation Agent.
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
    """Supervisor: coordinate observation, retrieval, hypothesis and validation."""
    def __init__(
        self,
        *,
        rag_index: RAGIndex,
        model_client: GemmaClient | GeminiClient,
        retrieval_limit: int = 3,
        semantic_review: bool | None = None,
        weather_client: WeatherClient | None = None,
    ) -> None:
        self.rag_index = rag_index
        self.model_client = model_client
        self.retrieval_limit = retrieval_limit
        self.observation_agent = ObservationAgent(model_client)
        self.investigation_agent = InvestigationAgent(model_client)
        self.validation_agent = ValidationAgent()
        enabled = isinstance(model_client, GeminiClient) if semantic_review is None else semantic_review
        self.semantic_reviewer = SemanticEvidenceReviewer(model_client) if enabled else None
        self.policy = SupervisorPolicy()
        self.weather_client = weather_client or WeatherClient()

    def _retrieve_evidence(
        self,
        investigation: InvestigationInput,
        visual: VisualObservationResult,
    ) -> tuple[EvidenceChunk, ...]:
        try:
            visual_text = " ".join(visual.symptoms)
            evidence = self.rag_index.retrieve_case_evidence(
                " ".join((build_retrieval_query(investigation), visual_text)),
                symptom_query=" ".join((
                    investigation.problem_description,
                    investigation.symptom_progression,
                    visual_text,
                )).strip(),
                crop=investigation.crop,
                limit=self.retrieval_limit,
            )
        except (sqlite3.Error, OSError, ValueError) as error:
            raise RetrievalError(
                "Crop-specific evidence retrieval failed."
            ) from error

        # A retriever is a tool, not a trust boundary. Never forward unrelated
        # crop records or uncertain passages even if the tool returns them.
        return tuple(item for item in evidence
                     if item.crop == investigation.crop and not item.uncertain)

    def investigate(
        self,
        investigation: InvestigationInput,
        *,
        prior_report: InvestigationReport | None = None,
    ) -> InvestigationReport:
        if not investigation.problem_description.strip():
            raise InvestigationInputError(
                "Enter a farmer problem description."
            )
        if not investigation.image_bytes:
            raise InvestigationInputError(
                "Upload at least one crop image for the investigation."
            )

        trace = [
            AgentStep(
                role="Supervisor",
                action="Check case input and select investigation path",
                outcome="Crop description and image input present.",
            )
        ]
        # Confirm that the cached visual observations refer to exactly these
        # images, crop and response language. Old reports have no fingerprint.
        digest = sha256()
        for data in (investigation.crop.encode(), investigation.language.encode(),
                     *investigation.image_bytes):
            digest.update(len(data).to_bytes(8, "big"))
            digest.update(data)
        fingerprint = digest.hexdigest()
        reuse = (
            prior_report is not None
            and prior_report.crop == investigation.crop
            and prior_report.image_quality is not None
            and prior_report.visual_input_fingerprint == fingerprint
            and any(step.role == "Observation Agent" for step in prior_report.agent_trace)
        )
        if reuse:
            visual = VisualObservationResult(
                symptoms=[
                    item.symptom for item in prior_report.observations
                    if item.source == "image_derived"
                ],
                image_quality=prior_report.image_quality,
            )
            observation_action = "Reuse observations for unchanged images"
        else:
            visual = self.observation_agent.observe(investigation)
            observation_action = "Inspect crop images with vision model"
        trace.append(AgentStep(
            role="Observation Agent",
            action=observation_action,
            outcome=f"{len(visual.symptoms)} visible observations; "
                    "farmer statements retained separately.",
        ))

        evidence = self._retrieve_evidence(investigation, visual)
        trace.append(AgentStep(
            role="Investigation Agent",
            action="Search crop-specific SQLite evidence using farmer and visual symptoms",
            outcome=f"{len(evidence)} eligible candidate passage(s) retrieved.",
        ))
        # If the combined query yields no eligible passage, try one narrower
        # visual-only query, if visual symptoms exist. No unbounded retries.
        if not evidence and visual.symptoms:
            visual_query = " ".join(item.strip() for item in visual.symptoms if item.strip())
            if visual_query:
                try:
                    candidates = self.rag_index.retrieve_case_evidence(
                        visual_query, symptom_query=visual_query,
                        crop=investigation.crop, limit=self.retrieval_limit,
                    )
                except (sqlite3.Error, OSError, ValueError) as error:
                    raise RetrievalError("Crop-specific evidence retrieval failed.") from error
                evidence = tuple(item for item in candidates
                                 if item.crop == investigation.crop and not item.uncertain)
                trace.append(AgentStep(
                    role="Supervisor",
                    action="Retry retrieval with visible symptoms only",
                    outcome=f"{len(evidence)} eligible candidate passage(s) retrieved.",
                ))
        weather = WeatherContext()
        if investigation.weather_location is not None:
            if prior_report is not None and reuse and prior_report.weather.location == investigation.weather_location:
                weather = prior_report.weather
                weather_action = "Reuse case weather snapshot or recorded unavailability"
            else:
                weather_action = "Fetch regional weather for explicitly selected public town"
                try:
                    snapshot = self.weather_client.fetch(investigation.weather_location)
                    weather = WeatherContext(status="available", location=investigation.weather_location,
                                             snapshot=snapshot)
                except WeatherError:
                    weather = WeatherContext(status="unavailable", location=investigation.weather_location)
            trace.append(AgentStep(
                role="Weather Tool", action=weather_action,
                outcome=("Regional modeled estimates and forecasts attached; not field measurements."
                         if weather.status == "available" else
                         "Weather unavailable; investigation continues without external weather estimates."),
            ))
        if investigation.soil is not None:
            review = investigation.soil.review()
            trace.append(AgentStep(
                role="Soil Tool", action="Validate and summarize manually supplied soil context",
                outcome=f"{len(review['recorded_parameters'])}/12 Soil Health Card parameters reported; "
                        "ratings and units preserved; no laboratory verification or diagnosis.",
            ))
        prompt = build_investigation_prompt(investigation, evidence, visual=visual, weather=weather)
        draft = self.investigation_agent.analyze(prompt)
        trace.append(AgentStep(
            role="Investigation Agent",
            action="Compare plausible causes with supplied observations and context",
            outcome=f"{len(draft.possible_causes)} candidate hypotheses generated."
                    + (f" Model: {self.model_client.model}."
                       if isinstance(getattr(self.model_client, "model", None), str) else ""),
        ))
        report = InvestigationReport(
            crop=draft.crop,
            observations=self.observation_agent.farmer_observations(investigation) + [
                Observation(symptom=symptom, source="image_derived")
                for symptom in visual.symptoms if symptom.strip()
            ],
            possible_causes=draft.possible_causes,
            missing_information=draft.missing_information,
            follow_up_questions=draft.follow_up_questions,
            diagnosis_status="inconclusive",
            expert_review_required=True,
            treatment_recommendation=None,
            retrieved_evidence=list(evidence),
            image_quality=visual.image_quality,
            visual_input_fingerprint=fingerprint,
            weather=weather,
            soil=investigation.soil,
        )
        if not any(item.source == "image_derived" for item in report.observations):
            notice = ("विश्वसनीय दृश्य लक्षण नहीं मिले; अधिक स्पष्ट फोटो की आवश्यकता है।"
                      if investigation.language == "hi" else
                      "No reliable visible symptoms identified; clearer crop photos are needed.")
            report.missing_information.append(notice)
        report = self.validation_agent.validate(report, selected_crop=investigation.crop)
        trace.append(AgentStep(
            role="Validation Agent",
            action="Check crop, categories, uncertainty and numbered evidence references",
            outcome="Ranked unconfirmed hypotheses; expert review required.",
        ))
        if self.semantic_reviewer is not None:
            review_outcome = self.semantic_reviewer.review(report)
        else:
            review_outcome = "Not enabled for this backend; numbered references checked by rules only."
        trace.append(AgentStep(
            role="Validation Agent",
            action="Review numbered supporting source claims",
            outcome=review_outcome,
        ))
        action, outcome = self.policy.choose_next_action(report, investigation=investigation)
        trace.append(AgentStep(role="Supervisor", action=action, outcome=outcome))
        report.agent_trace = trace
        return report


def run_investigation(
    investigation: InvestigationInput,
    *,
    client: GemmaClient | GeminiClient,
    rag_index: RAGIndex | None = None,
    prior_report: InvestigationReport | None = None,
) -> InvestigationReport:
    if rag_index is not None:
        service = InvestigationService(
            rag_index=rag_index,
            model_client=client,
        )
        return service.investigate(investigation, prior_report=prior_report)

    try:
        with RAGIndex() as default_rag_index:
            default_rag_index.rebuild()
            service = InvestigationService(
                rag_index=default_rag_index,
                model_client=client,
            )
            return service.investigate(investigation, prior_report=prior_report)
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
