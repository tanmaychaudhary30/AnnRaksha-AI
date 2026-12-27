# AnnRaksha-AI

**AnnRaksha AI (अन्नरक्षा)** — हर फसल की सेहत, अब AI की नज़र में।

An individual Agentic AI capstone prototype in Agriculture / Precision Agriculture
for **PS11 — AI-Based Crop Disease, Pest & Nutrient Investigation System**.
Farmers and agricultural advisors need to distinguish competing causes of
similar crop symptoms before intervention; a picture alone is insufficient.
The objective is to gather observations and agricultural evidence, compare
unconfirmed hypotheses, identify missing information and require expert review.
The platform supports rice, wheat, maize, chickpea, tomato and rapeseed mustard.
It is decision support, not a diagnostic or treatment authority.

The local mode uses Python, Streamlit, SQLite, Pydantic and Ollama/Gemma 4 12B.
The optional cloud demo uses Streamlit Community Cloud and Google's hosted Gemini
Flash-Lite through the same investigation contracts. SQLite FTS5 retrieves
crop-specific agricultural materials, using the local PDF-derived corpus or
14 source-linked cloud demo notes. The cloud notes are limited and not
expert-reviewed.

- [System architecture and agentic workflow diagrams](docs/system-architecture.md)
- [Capstone compliance](docs/capstone-compliance.md)
- [Scenario tests and manual evaluation checklist](docs/test-scenarios.md)
- [Cloud deployment and configuration](docs/cloud-deployment.md)
- [Cloud baseline evidence](docs/screenshots/cloud-baseline-evidence.webp)

## Demonstration baseline

[Open AnnRaksha AI](https://annraksha-ai.streamlit.app/) (restricted access by default).
The deployed expert-review baseline at commit `115896f` was demonstrated on
26 December 2026: Google authentication, persistent PostgreSQL case history,
consented farmer-to-reviewer handoff and separate human demonstration feedback.
This is not independent agricultural validation. Unfinished investigations
remain session-bound. An opt-in, sample-only public beta policy is prepared
in the current revision, but must remain off until migration, OAuth and security
checks pass. See [public beta release procedure](docs/public-beta.md).

## Local development

```powershell
cd C:\Users\chaud\AnnRaksha\AnnRaksha-AI
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ANNRAKSHA_DEV_MODE = "true"
$env:ANNRAKSHA_DB_PATH = "data/annraksha.sqlite3"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open `http://localhost:8501`.

Development mode is explicitly labelled in the application and is not
production authentication.

## Google OAuth

Create a Google OAuth 2.0 web client with this authorized redirect URI:

```text
http://localhost:8501/oauth2callback
```

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`, then
replace the placeholder values. Set `ANNRAKSHA_DEV_MODE=false` before using
OAuth.

## Ollama and Gemma

The application uses `gemma4:12b` through Ollama. Start Ollama and ensure the
model is available:

```powershell
ollama serve
ollama list
```

If Ollama or Gemma is unavailable, the investigation page displays an explicit
error and keeps the farmer's input on screen.

For local demonstrations the model client defaults to a 300-second HTTP timeout
and requests a 10-minute model keep-alive. This is timeout tolerance, not faster
generation or a guarantee of completion. Keeping the model loaded can consume
memory between requests. Set the following in PowerShell before starting Streamlit
to override the defaults (the application reads process environment variables,
not the .env.example file):

```powershell
$env:ANNRAKSHA_MODEL_TIMEOUT_SECONDS = "300"
$env:ANNRAKSHA_MODEL_KEEP_ALIVE = "10m"
```

Read timeouts are distinguished from connection failures. Model response timings
and token counts, when available, are logged in the Streamlit terminal; prompts,
photos and farmer data are not logged by this instrumentation. No automatic
retry is performed.

## Tests

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_*.py" -v
.\.venv\Scripts\python.exe -B test_category_rules.py
.\.venv\Scripts\python.exe -B test_evidence_validation.py
.\.venv\Scripts\python.exe -B test_hypothesis_overlap.py
.\.venv\Scripts\python.exe -B test_uncertainty_validation.py
```

## Agentic investigation workflow

The application uses one configured model (local Gemma or hosted Gemini) through separate specialized roles.
A Python supervisor coordinates the workflow rather than running independent
models concurrently.

```mermaid
flowchart TD
    A[Farmer input and photos] --> B[Supervisor]
    B --> C[Observation Agent: vision model]
    C --> R[Crop-specific SQLite RAG]
    R --> Q{Eligible passages found?}
    Q -->|Yes| W[Optional weather and soil context]
    W --> D[Investigation Agent: text model]
    Q -->|No, visible symptoms available| S[Supervisor: one narrower retrieval attempt]
    S --> W
    Q -->|No visual evidence| W
    D --> E[Validation Agent: rules and hosted source review]
    E --> F{More information needed?}
    F -->|Yes, up to 3 answers| G[Farmer follow-up or finalize]
    G -->|Answer| B
    G -->|Finalize| H[Unconfirmed report and persistent case history]
    F -->|No| H
    H --> P[SQLite locally or PostgreSQL in cloud]
    P --> J[Optional consented review request]
    J --> K[Approved reviewer: separate feedback]
```

- Observation Agent separates visually extracted symptoms from literal farmer
  descriptions. Its results are reused for the same pending case's unchanged photos.
- Investigation Agent searches the existing crop-specific knowledge base using
  farmer and visual symptoms and generates competing hypotheses in a separate
  model call. Source passages are attached by the backend.
- Validation Agent checks crop consistency, categories, evidence reference
  ranges and uncertainty, ranks qualitative evidence strength and flags issues.
  It moves explicit missing-confirmation phrases out of contradiction, requires
  traceable numbered supporting references for moderate strength, and caps strong
  labels at moderate. Hosted Gemini also reviews numbered supporting claims in
  one bounded text-only request using the same model. Unsupported, invalid or
  unreviewed cited claims are removed from supporting evidence, recorded in the
  action/validation record, and affected hypotheses are downgraded to weak.
  This is not independent evidence verification or diagnostic accuracy testing;
  contradictions and uncited statements are not semantically reviewed.
- Supervisor controls the stages; the existing UI enforces the three-round follow-up limit.
  It selects an unanswered proposed question or finalizes for review, and
  tries one narrower visual-only search on empty eligible retrieval. The saved
  report includes an inspectable action trace, not hidden reasoning.

The prototype supports consented internal reviewer assignment and separate human feedback; it does not book external agricultural consultations or verify professional qualifications. It does not prescribe treatment, confirm disease,
or fetch plot-level laboratory soil data; optional [regional weather](docs/weather-intelligence.md) and [structured soil context](docs/soil-intelligence.md) are incorporated when supplied. Current RAG coverage and multilingual search
are limited. The initial investigation uses two sequential local model requests;
follow-up answers reuse visual observations and require one analysis request.
Hosted inference adds at most one source-review request per investigation or
follow-up (only if eligible cited claims exist). This consumes additional quota
and may add latency. A review failure produces a conservative unconfirmed
report rather than requiring another request.

## Optional hosted inference (feasibility)

Local Ollama remains the default. An opt-in Google-hosted model client is
available for sample-only demonstrations; it requires separate credentials and
account-specific live verification. See [cloud deployment prerequisites](docs/cloud-deployment.md).
The deployed baseline uses restricted Google access and persistent PostgreSQL. Public beta is optional; the new revision requires regression, quota migration, OAuth and live scenario verification before opening access.

## Limitations and future work

Prioritize live verification of regional weather and structured soil/nutrient context for
PS11, additional storage resilience evaluation, live expert review by a qualified participant, improved multilingual
search. English/Hindi voice assistance is available in the investigation workflow; see [voice assistance](docs/voice-assistance.md) for device/provider limits and consent requirements. The optional weather API provides regional model estimates, not field-level observations. Soil input supports the 12 Soil Health Card parameters with source provenance, original units and user-reported ratings; no external plot-level soil API is called. No pesticide/fertilizer prescription, confirmed diagnosis, or verified
expert consultation is produced. Data.gov.in market-price features are outside
the immediate PS11 scope. Free-tier inference and hosting availability can vary;
use synthetic or non-sensitive sample data only in the hosted demo.

## Expert review

Optional hosted, consent-controlled human review workflow: [expert review setup](docs/expert-review.md). Original AI findings remain inconclusive. Reviewer enrollment remains administrator-controlled. Deployed two-account demonstration passed on 26 December; professional qualifications and agricultural findings were not independently verified.
