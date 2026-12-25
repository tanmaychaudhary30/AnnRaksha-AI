from typing import Literal

from pydantic import BaseModel, Field
from tools.weather import WeatherContext
from tools.soil import SoilSample


SupportedCrop = Literal[
    "rice",
    "wheat",
    "tomato",
    "maize",
    "chickpea",
    "rapeseed_mustard",
]


HypothesisCategory = Literal[
    "disease",
    "pest",
    "nutrient_deficiency",
    "fertilizer_stress",
    "water_stress",
    "environmental_stress",
    "other",
]


class Hypothesis(BaseModel):
    cause: str
    category: HypothesisCategory
    supporting_evidence: list[str]
    contradicting_evidence: list[str]


class Observation(BaseModel):
    symptom: str
    source: Literal["farmer_description", "image_derived"]


class PossibleCause(Hypothesis):
    evidence_strength: Literal["weak", "moderate", "strong"]
    unconfirmed: bool


class EvidenceChunk(BaseModel):
    source_id: str
    crop: SupportedCrop
    document_name: str
    source_title: str
    publisher: str
    authors: str
    publication_date: str
    source_url: str
    topics: str
    review_status: str
    license_status: str
    page_start: int
    page_end: int
    text: str
    cleaned: bool
    uncertain: bool


class SpeechTranscript(BaseModel):
    transcript: str


class VisualObservationResult(BaseModel):
    """Visible image observations only; no diagnosis or farmer facts."""
    symptoms: list[str]
    image_quality: str


class InvestigationDraft(BaseModel):
    """Model-generated hypotheses; observations and evidence are backend-owned."""
    crop: SupportedCrop
    possible_causes: list[PossibleCause] = Field(max_length=3)
    missing_information: list[str]
    follow_up_questions: list[str]


class EvidenceAssessment(BaseModel):
    claim_id: str
    verdict: Literal["supported", "insufficient", "contradicted"]


class EvidenceReviewResult(BaseModel):
    assessments: list[EvidenceAssessment]


class AgentStep(BaseModel):
    role: str
    action: str
    outcome: str


class InvestigationReport(BaseModel):
    crop: SupportedCrop
    observations: list[Observation]
    possible_causes: list[PossibleCause] = Field(max_length=3)
    missing_information: list[str]
    follow_up_questions: list[str]
    diagnosis_status: Literal["inconclusive"]
    expert_review_required: bool
    treatment_recommendation: None
    retrieved_evidence: list[EvidenceChunk] = Field(default_factory=list)
    image_quality: str | None = None
    visual_input_fingerprint: str | None = None
    agent_trace: list[AgentStep] = Field(default_factory=list)
    validation_notes: list[str] = Field(default_factory=list)
    weather: WeatherContext = Field(default_factory=WeatherContext)
    soil: SoilSample | None = None
