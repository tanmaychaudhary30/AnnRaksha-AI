
# AnnRaksha AI — Copilot Instructions

## 1. Project identity

AnnRaksha (अन्नरक्षा) is an AI-powered agricultural investigation and decision-support platform.

Tagline: हर फसल की सेहत, अब AI की नज़र में।

The system helps farmers investigate crop-health problems using:
- Crop photographs
- Farmer descriptions
- Agricultural knowledge retrieval
- Vision and language models
- Evidence-based hypothesis generation
- Uncertainty validation
- Agricultural expert escalation

This is a decision-support system, NOT an autonomous agricultural diagnosis or pesticide prescription system.

## 2. Project constraints

- Deadline: 48-hour working MVP.
- Backend: FastAPI.
- Frontend: Streamlit.
- Language: Python 3.11.
- Local model integration: Ollama.
- Retrieval: local RAG.
- Database: SQLite if time permits.
- Preserve existing model and validation work.
- Prioritize a working end-to-end demonstration over extra features.

Do not introduce fine-tuning, complex infrastructure, or unnecessary dependencies.

## 3. Supported crops

The intended crop coverage is:
- Rice
- Wheat
- Tomato
- Maize
- Chickpea (Gram/Bengal Gram)
- Rapeseed and Mustard

Evidence coverage is uneven. Never imply that all crops have equally strong diagnostic coverage.

## 4. Existing work is protected

Before implementing anything:
1. Inspect the existing repository.
2. Read existing tests and RAG scripts.
3. Identify reusable code.
4. Identify empty, incomplete, and working files.
5. Do not replace existing logic without explaining why.

Never delete existing tests or agricultural source documents.

The following files are READ-ONLY unless the project owner explicitly approves changes:
- rag/metadata/source_registry.csv
- rag/metadata/crop_coverage_matrix.csv
- rag/documents/**
- rag/extracted/**

Do not overwrite, regenerate, or silently modify these files.

The source registry currently contains 10 unique records. Eight records have incomplete metadata and must remain marked as pending. Do not invent missing titles, publishers, authors, dates, URLs, or verification status.

## 5. Investigation architecture

Use a modular architecture with these responsibilities:

### Supervisor Agent
- Coordinates the investigation.
- Tracks case state.
- Invokes the appropriate agents and tools.
- Ensures the final report is complete.

### Observation Agent
- Examines uploaded crop photographs.
- Extracts visible symptoms only.
- Processes farmer descriptions separately.
- Distinguishes direct observations from interpretations.

### Investigation Agent
- Retrieves relevant agricultural evidence.
- Generates multiple plausible hypotheses.
- Compares symptoms with retrieved evidence.
- Considers weather and environmental context when available.

### Validation Agent
- Checks evidence quality and relevance.
- Detects unsupported or overlapping hypotheses.
- Identifies conflicting evidence.
- Evaluates uncertainty.
- Requests expert review when necessary.

Do not implement agents as decorative classes. Each agent must perform a meaningful responsibility.

## 6. Diagnostic safety and evidence rules

Allowed categories:
- nutrient_deficiency
- fertilizer_stress
- disease
- pest
- water_stress
- environmental_stress
- other

Each hypothesis must include:
- Possible cause
- Category
- Supporting observations
- Relevant farmer information
- Retrieved supporting evidence
- Source title
- Publisher
- Source URL
- Page number when available
- Explanation of uncertainty

Rules:
- Never claim a definitive diagnosis from insufficient evidence.
- Never fabricate observations, sources, or citations.
- Never fabricate retrieved evidence.
- Do not issue authoritative pesticide dosage or chemical treatment recommendations.
- Distinguish evidence from model-generated interpretation.
- Flag insufficient, conflicting, or low-quality evidence.
- Escalate uncertain cases to agricultural experts.

## 7. RAG requirements

- Reuse existing PDFs, extracted text, and extraction scripts.
- Preserve source traceability.
- Associate evidence with document IDs.
- Track crop, publisher, source title, URL, and page number when available.
- Do not treat OCR output as automatically accurate.
- Do not treat pending metadata as verified sources.
- Do not invent citations.
- Keep retrieval results separate from model-generated hypotheses.

## 8. Engineering requirements

- Use Pydantic schemas for structured data.
- Handle missing inputs and malformed model responses.
- Handle Ollama connection failures and timeouts.
- Keep API routes, services, agents, and tools modular.
- Use environment variables for configurable settings.
- Avoid hardcoded secrets and machine-specific paths.
- Keep dependencies minimal.
- Preserve Windows and Python 3.11 compatibility.

## 9. Testing requirements

Existing tests must be inspected and preserved:
- test_category_rules.py
- test_evidence_validation.py
- test_gemma_consistency.py
- test_gemma_json.py
- test_gemma_tools.py
- test_gemma_tool_failure.py
- test_gemma_vision.py
- test_hypothesis_overlap.py
- test_semantic_validation.py
- test_uncertainty_validation.py

Reuse and integrate their existing logic.

Do not claim a test passed unless it was actually executed successfully.

Add tests for new modules and critical integration paths.

## 10. Copilot workflow

Before changing files:
- Explain the intended changes.
- Identify files affected.
- Identify risks and dependencies.
- Ask for approval before major architecture changes.

After implementation:
- List modified and created files.
- Explain important design decisions.
- Run relevant tests.
- Report actual test results.
- Identify incomplete features and limitations.

Do not make large unrelated changes.

Work incrementally, one milestone at a time.

The project owner makes all final architecture and scope decisions.
