# AnnRaksha AI (अन्नरक्षा)

**हर फसल की सेहत, अब AI की नज़र में।**

An individual Agentic AI capstone · Agriculture / Precision Agriculture ·
**PS11 — AI-Based Crop Disease, Pest & Nutrient Investigation System**

Developed by **Tanmay Chaudhary**. This is a working, sample-only agricultural
decision-support prototype, not a confirmed crop-diagnosis or treatment service.

[Live application](https://annraksha-ai.streamlit.app/) ·
[Project website](https://tanmaychaudhary30.github.io/AnnRaksha-AI/) ·
[Privacy policy](https://tanmaychaudhary30.github.io/AnnRaksha-AI/privacy.html) ·
[Terms](https://tanmaychaudhary30.github.io/AnnRaksha-AI/terms.html)

**Access:** the live application demonstrated a capped public beta on 27 December
2026. Access is operator-controlled, capacity-limited and may return to approved
accounts only. Intended beta testers are adults in India participating in a
professional capstone demonstration. Use fictional descriptions and non-sensitive
sample material only. Do not upload real private farm information or personal
information to AI input. Contact: annraksha.support@gmail.com.

## 1. Problem and proposed solution

Similar crop symptoms (yellowing, wilting, spots or reduced growth) can indicate
different causes: disease, pests, nutrient deficiencies, irrigation or environmental
stress. Premature identification risks inappropriate interventions and unnecessary
chemical use. Farmers and agricultural advisors need a way to compare evidence,
identify uncertainties and know when further examination is necessary.

AnnRaksha AI gathers images, farmer observations, crop-specific knowledge and
optional weather/soil data. A bounded agentic workflow identifies possible causes,
ranks their qualitative evidence strength, requests additional observations,
validates an unconfirmed report and allows consented human review.

**Target users:** farmers, agricultural advisors, agricultural students and approved
reviewers; initially synthetic-case testers only.

**Objective:** support systematic investigation and better-informed next
observations before intervention. Potential benefits include quicker evidence
organization, less manual information searching, more accessible multilingual
intake and fewer premature conclusions. These are intended benefits, not measured
reductions in crop loss, cost or time.

## 2. What the prototype provides

- Six supported crops: rice, wheat, tomato, maize, chickpea (gram) and rapeseed mustard.
- Farmer profile, crop/field records, dashboard, case history and chronological
  Crop Health Passport.
- Sample crop images and text intake; English/Hindi investigation language;
  optional consented hosted voice transcription and local-device speech playback.
- Crop-filtered agricultural RAG with linked source passages.
- Three specialized agent roles under a Python supervisor; competing disease,
  pest and nutrient hypotheses, qualitative ranking, missing-information prompts,
  at most three successful follow-up rounds and a recorded action trace.
- Optional regional Open-Meteo weather context and manual soil inputs covering
  12 Soil Health Card parameters.
- Conservative structured validation and hosted same-model review of eligible
  numbered supporting claims; no confirmed diagnosis or treatment prescription.
- Persistent PostgreSQL storage in the hosted demo; account isolation and
  consent-controlled assigned reviewer feedback.
- Google sign-in, restricted/capped-beta access, persistent request limits,
  glassmorphism Streamlit interface and public project information site.

## 3. Architecture and agentic workflow

![AnnRaksha AI system architecture](docs/architecture/system.svg)

![Agentic investigation workflow](docs/architecture/workflow.svg)

[Detailed system architecture and code map](docs/system-architecture.md).

| Role | Responsibility |
| --- | --- |
| Python supervisor | Checks input; coordinates stages, one narrower retrieval attempt when eligible, new follow-up selection and finalization route. |
| Observation Agent | Uses multimodal inference to extract visible symptoms and image quality, separate from farmer statements; reuses unchanged-image observations. |
| Investigation Agent | Uses retrieved crop evidence and optional contextual information to compare causes, generate supporting/contradicting evidence and propose missing observations. |
| Validation Agent | Rules for schema, crop, category, references, uncertainty, qualitative ranking; hosted same-model review of eligible numbered supporting claims. |
| Assigned human reviewer | Reviews a consented snapshot and records separate feedback without modifying the original AI report. |

The supervisor is deterministic Python, not an independent LLM. The three
specialized stages use different contracts and prompts, not three separate
foundation models. Local validation uses rules; hosted review uses the same
Gemini model and does not independently establish accuracy. The action trace
documents observable steps, not private chain-of-thought. Pending inputs are
session-bound; completed reports and associated records persist.

## 4. Technology stack

| Component | Implementation |
| --- | --- |
| Language and orchestration | Python 3.11 recommended; custom Python agent architecture |
| Interface | Streamlit, HTML/CSS, glass-style components, browser speech synthesis |
| Hosted model | Google Gemini Developer API, configured `gemini-3.1-flash-lite`; text, images and optional audio |
| Local model | Ollama, configured `gemma4:12b`; requires local resources |
| Structured outputs | Pydantic v2; rule-based category/reference/uncertainty validation |
| RAG | SQLite FTS5 lexical search; local PDF-derived corpus or bundled cloud notes |
| App storage | SQLite locally; Supabase PostgreSQL with psycopg and restricted RLS in cloud |
| Identity and access | Google OIDC via Streamlit authentication; server-side policy, reviewer allowlist and beta assent |
| Optional external context | Open-Meteo geocoding and forecast |
| Soil data | Manually entered Soil Health Card measurements, provenance, units and reported ratings |
| Deployment | Streamlit Community Cloud; GitHub Pages for static public site |
| Version control / tests | Git, GitHub; Python unittest; optional JavaScript speech-player simulation |

No LangGraph/CrewAI, custom-trained vision classifier, vector embeddings, external
lab data integration or independent second-model verifier is claimed. Runtime
requirements are in [requirements.txt](requirements.txt); package versions use
ranges, not a fully pinned environment lockfile.

## 5. Knowledge and integrations

The cloud profile ships 14 source-linked short notes across the six supported
crops. Their publisher, topic, URL and text are recorded in
[`rag/cloud_demo/notes.json`](rag/cloud_demo/notes.json). They include selected
agricultural extension/technical references (e.g. TNAU); the notes are original
summaries of limited coverage, not an expert-reviewed full agronomy corpus.
The local source registry and coverage matrix are in [rag/metadata/](rag/metadata/).
The optional local PDF-derived files and extracted text are intentionally
excluded from Git because redistribution permissions and completeness are not
established. Use the bundled profile for reproducible repository-only retrieval.
The local corpus requires authorized source files plus the expected extracted/
cleaned text; the extraction scripts alone do not reconstruct all reviewed pages.

The supervisor uses multiple tools: model vision/text, SQLite retrieval,
optional public-town weather lookup, and structured manual soil checks.
Weather estimates are regional, not on-farm measurements. Soil input is not
automatically acquired from a laboratory or converted to prescriptions.
[Weather details](docs/weather-intelligence.md) · [Soil details](docs/soil-intelligence.md) ·
[Voice details](docs/voice-assistance.md).

## 6. Run locally (Windows PowerShell)

Clone the deployment branch in a new directory if not already present.
An existing developer should use the cloud worktree, not the older sibling repository.

```powershell
git clone --branch feature/cloud-deployment https://github.com/tanmaychaudhary30/AnnRaksha-AI.git
cd AnnRaksha-AI
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Install and start Ollama separately. Obtain the configured model
(`ollama pull gemma4:12b`) in a system with sufficient RAM/storage and verify
with `ollama list`. Local inference speed depends on available hardware.

For a fresh clone, select the bundled knowledge profile and local database.
Use these process environment variables (the .env.example file is a reference,
not automatically loaded). Local development login is **not secure hosting auth**.

```powershell
$env:ANNRAKSHA_DEV_MODE = "true"
$env:ANNRAKSHA_HOSTED_DEMO = "false"
$env:ANNRAKSHA_ACCESS_MODE = "restricted"
$env:ANNRAKSHA_DB_BACKEND = "sqlite"
$env:ANNRAKSHA_DB_PATH = "data/annraksha.sqlite3"
$env:ANNRAKSHA_MODEL_BACKEND = "ollama"
$env:ANNRAKSHA_RAG_PROFILE = "cloud_demo"
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://localhost:8501. For normal local OAuth instead of development
login, copy `.streamlit/secrets.toml.example` to the ignored
`.streamlit/secrets.toml`, set real credentials privately and set
`ANNRAKSHA_DEV_MODE=false`. Configure the exact local callback
`http://localhost:8501/oauth2callback` on the Google web OAuth client.
Optional timeout and keep-alive settings are in [.env.example](.env.example).
No automatic local-to-cloud model or database fallback is performed.

### Cloud setup

Deploy `app.py` from `feature/cloud-deployment` on Streamlit Community Cloud.
Use [.streamlit/cloud_secrets.toml.example](.streamlit/cloud_secrets.toml.example)
as a **placeholder-only** template. Set hosted Gemini, the bundled RAG profile,
hosted demo true, development mode false and the exact callback
`https://annraksha-ai.streamlit.app/oauth2callback` for this deployed hostname.
Keep private credentials in the server secrets. First establish restricted
access and provision the isolated PostgreSQL role/schema. Apply the additive
review and beta migrations before enabling those features. The existing
deployment has already passed these migrations; do not repeat setup merely to
view the demo.

- [Cloud deployment instructions](docs/cloud-deployment.md)
- [Persistent PostgreSQL setup](docs/persistent-database.md)
- [Expert review setup](docs/expert-review.md)
- [Public beta setup and rollback](docs/public-beta.md)
- [Public website and OAuth branding](docs/public-site.md)

## 7. Typical demonstration workflow

1. Sign in with Google (or explicit local dev login). For beta, accept the
   eligibility and sample-only conditions if applicable.
2. Create a fictional farmer field, select crop and attach a non-sensitive
   sample crop image with a synthetic symptom description.
3. Optionally enter weather location, soil details and management history.
4. Start investigation. Review observations and, if appropriate, supply a
   follow-up response or finalize the current validated report.
5. Explore possible causes, evidence, uncertainty and missing information.
   Listen to the written summary if a compatible device voice is available.
6. Open Case History or Crop Health Passport to view completed records.
7. Optionally preview and consent to sharing the report with an assigned
   approved reviewer. Review feedback is separate from the AI report.

## 8. Testing and live evidence

Run the credential-free scenario suite from the project root:

```powershell
python -B -m unittest discover -s tests -p "test_capstone_scenarios.py" -v
```

Run the full suite in the established environment (local extraction corpus
required for local-corpus tests):

```powershell
python -B -m unittest discover -s tests -p "test_*.py" -v
```

**Last reported full regression:** 226 tests passed in 6.163 s at implementation
commit `752f16c`. The later architecture and final documentation changes do not
change runtime behavior. This is not agricultural accuracy testing.

| Scenario | Automated protocol | Live evidence |
| --- | --- | --- |
| Normal tomato symptoms | Real bundled RAG, simulated model | Hosted synthetic tomato investigation saved on 27 Dec |
| Alternative maize crop | Real bundled RAG, simulated model | Live model scenario not established |
| Missing information | Unanswered/duplicate-question handling | Live follow-up answer loop not fully recorded |
| Invalid input | Missing image blocks tool/model calls | Automated |
| Insufficient evidence/escalation | Weak unconfirmed findings, expert review | Weak tomato hypotheses and separate two-account demo feedback |
| Provider/retrieval failure | Simulated timeout and SQLite failure | Historical local timeout; latest hosted failure not deliberately induced |

[Scenario details and evidence record](docs/test-scenarios.md) ·
[Capstone requirements and PS11 audit](docs/capstone-compliance.md) ·
[Final release handoff](docs/final-validation.md).

Observed live: PostgreSQL smoke and restart/home-first retrieval; separate
consented two-account demonstration review; previously unapproved Gmail
admission, empty initial records, no reviewer workspace, successful saved
sample report and three weak hypotheses on 27 December. Post-sign-out recovery
of the new user's case, reverse account isolation, live quota-denial and rollback
checks were not confirmed in the supplied evidence.

### Screenshots (earlier hosted baseline, not current interface)

![Baseline competing unconfirmed hypotheses](docs/screenshots/cloud-baseline-hypotheses.webp)

![Baseline evidence and uncertainty](docs/screenshots/cloud-baseline-evidence.webp)

The current interface was subsequently redesigned and demonstrated. See
[glass interface](docs/glass-interface.md) and the dated validation record.
No private account details are needed in submission screenshots.

## 9. Responsible AI, limitations and future improvements

- Not agricultural diagnosis, quantified confidence or treatment advice.
  Symptoms and hypotheses require independent professional evaluation.
- Limited RAG coverage, uneven Hindi support and unverified agronomic accuracy;
  similar symptoms can have competing explanations. Same-model semantic review
  checks eligible numbered supporting claims only, not all factual statements.
- Missing observations can be mistaken for absent symptoms; a hypothesis with
  no support can still be retained as weak. These limitations were visible in
  the live sample and require qualified review.
- Eligibility is self-attested; no independent age/geolocation verification,
  anti-bot service, comprehensive penetration testing or load test.
  Free infrastructure can pause, throttle or restart. Quota caps are not
  provider-level token limits or a guarantee of uptime.
- Unpaid Gemini may use submitted content for service improvement and human review.
  Only synthetic non-personal case content, images and audio may be submitted.
  Google account identity is stored as profile metadata; no automatic deletion
  or reliable backup restoration workflow is claimed.
- Expert review is a scoped internal workflow; reviewer qualifications are not
  verified and actual agronomic feedback was not independently validated.
  No external dispatch or notification.
- Prioritize qualified agronomist evaluation, authorized source expansion,
  representative crop scenario validation, multilingual quality tests,
  follow-up/resilience tests, backup and secure deletion operations, and
  monitoring before any wider deployment.

## 10. Repository and license

```text
app.py                  Entry point and protected navigation
views/                  Application screens
components/             Navigation, public links and interface helpers
assets/                 AnnRaksha branding and glass CSS
services/               Agents, auth, investigation, RAG, storage, review, beta
tools/                  Model adapter, schemas, category, soil, weather, audio
rag/                    Bundled notes, metadata, local extraction scripts
database/               PostgreSQL schemas and RLS policies
scripts/                Setup and smoke-check utilities
tests/                  Automated application/scenario checks
docs/                   Architecture, guides, validation and screenshots
public-site/            Static homepage and policy documents
requirements.txt        Runtime dependencies
.env.example            Non-secret configuration reference
```

MIT license for project software ([LICENSE](LICENSE)); external source content,
datasets, provider services and third-party assets retain applicable terms.
Do not commit API keys, databases, ignored credentials, private corpus, real
farmer images or personal account information.
