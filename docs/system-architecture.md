# AnnRaksha AI — System architecture

**PS11 — AI-Based Crop Disease, Pest & Nutrient Investigation System**
Agriculture / Precision Agriculture · individual Agentic AI capstone
Implementation reference: `752f16c` on `feature/cloud-deployment`; deployment observations 26–27 December 2026.

AnnRaksha AI gathers observations and agricultural evidence, compares unconfirmed
causes, identifies missing information and enables a consent-controlled human review.
It is a sample-only decision-support prototype, not a diagnostic or treatment service.

## 1. Deployment and system boundaries

![Hosted system architecture](architecture/system.svg)

The live application is a Streamlit application with a trusted Python server,
not a separate React frontend or microservice fleet. The public GitHub Pages
website provides policies and a link to the application, but does not process
investigations. Google OpenID Connect supplies identity; application policy
determines who may access the system. The private database role is scoped by
the authenticated actor, with forced row-level security (RLS) where applicable.

| Layer | Implemented component | Responsibility |
| --- | --- | --- |
| Public information | `public-site/`, GitHub Pages | Public homepage, privacy policy, terms |
| Presentation | `app.py`, `views/`, `components/`, `assets/glass.css` | Streamlit routing, responsive glass UI, inputs, reports, navigation |
| Authentication | `services/auth.py` | Google OIDC in hosted deployment; subject-based identity, verified email |
| Authorization | `services/public_beta.py`, `services/review_access.py` | Restricted allowlist or consented capped beta; separate reviewer allowlist |
| Control | `services/investigation.py`, `services/agents.py` | Bounded Python supervisor; three specialized roles |
| Model adapter | `tools/model_client.py`, `services/beta_model_guard.py` | Hosted Gemini vision, text and optional audio; local Ollama/Gemma; guard external beta attempts |
| Retrieval | `services/rag.py`, `rag/` | SQLite FTS5 keyword retrieval; crop-filtered numbered passages |
| Context tools | `tools/weather.py`, `tools/soil.py`, `services/voice.py` | Optional regional weather, manual soil measurements, optional consented EN/HI voice input |
| Validation | `tools/schemas.py`, `tools/category_rules.py`, Validation Agent | Structured schemas, category checks, evidence rules and conservative ranking |
| State and persistence | `services/database.py`, `services/postgres.py`, `services/case_store.py`, `database/` | Session-scoped pending case, persisted completed records and request ledgers |
| Human oversight | `services/expert_reviews.py`, `views/expert_review.py` | Consent, assigned reviewer queue, feedback and withdrawal |
| Verification | `tests/`, `scripts/` | Automated workflows, migration and live database smoke checks |

## 2. Agentic execution and feedback loop

![Agentic investigation workflow](architecture/workflow.svg)

| Role | Inputs | Action | Outputs |
| --- | --- | --- | --- |
| Supervisor (Python policy) | Intake, prior pending report | Checks input, orchestrates stages, triggers bounded retrieval retry, selects unanswered follow-up | Action trace, next question or report for finalization |
| Observation Agent | Crop, selected language, images | Calls multimodal model, extracts visible observations and image quality; caches for the same crop, language and photo fingerprint | Image-derived observations, kept separate from farmer statements |
| Investigation Agent | Farmer statements, visual observations, passages, optional context | Retrieves crop evidence via orchestrator; makes separate text-only inference over structured context | Competing causes, supporting / contradicting evidence, questions, missing information |
| Validation Agent | Draft report and attached evidence | Checks schema, crop and category, numbered references and uncertainty; ranks qualitative strength; optional hosted same-model supporting-claim review | Conservative unconfirmed report, validation notes and evidence trace |

The three roles are distinct stages with different responsibilities and contracts,
not three independent foundation models. The supervisor is deterministic Python;
follow-up is bounded to three successful rounds by the UI. When retrieval finds
no eligible passages and there are usable visual symptoms, it makes one narrower
visual-only search. If evidence is still absent, the investigation may proceed
with explicit limitations. The user may finalize rather than answer. An
unsuccessful model/schema request is not represented as a successful new report.

Hosted semantic review uses the **same configured model**, only for eligible
numbered supporting claims. It is a bounded consistency check against retrieved
text, not independent agronomic or factual verification. Contradictions and
uncited claims are not semantically reviewed. A failed review downgrades relevant
claims conservatively; strong labels are capped at moderate. The report always
remains inconclusive; evidence strength is qualitative, not a probability.

## 3. Inputs, knowledge, context and outputs

- **Intake:** selected crop/field, at least one sample image, symptom description;
  optional progression, affected parts, irrigation, fertilizer and other context.
  EN/HI investigation language; optional hosted voice transcription with explicit
  consent; device-installed speech synthesis for listening to the report.
- **Knowledge:** cloud profile contains 14 bundled source-linked notes across
  rice, wheat, tomato, maize, chickpea and rapeseed mustard. The local profile can
  use the separately prepared PDF-derived corpus. SQLite FTS5 is lexical retrieval,
  not vector embeddings or a live web search. Source coverage is uneven and not
  independently expert-reviewed.
- **Weather:** Open-Meteo public-town geocoding and regional estimates/forecasts;
  optional, not plot measurements. Weather absence is recorded and investigation
  can continue.
- **Soil:** manually reported 12 Soil Health Card parameters with units,
  provenance and optional reported ratings; deterministic data checks, not a live
  laboratory integration or automatic deficiency certification.
- **Outputs:** separate observed and reported symptoms, ranked competing causes,
  supporting/contradicting evidence, missing information, retrieved sources and
  action trace. Trace describes observable actions/outcomes, not private model
  reasoning. No confirmed diagnosis or treatment prescription.

## 4. Deployment profiles

| Component | Hosted capstone (demonstrated) | Local development |
| --- | --- | --- |
| User interface | Streamlit Community Cloud | Streamlit on local machine |
| Identity | Google OIDC, restricted or capped beta | Explicit development mode or configured Google auth |
| LLM | Google-hosted Gemini 3.1 Flash Lite (observed deployment) | Ollama `gemma4:12b` (configured default) |
| Retrieval index | SQLite FTS5, bundled cloud notes | SQLite FTS5, local PDF-derived corpus where prepared |
| Operational storage | Supabase PostgreSQL | SQLite |
| Evidence validation | Rules plus same-model cited supporting-claim review | Rules only by default |
| Expert handoff | Optional PostgreSQL workflow with approved accounts | Not offered as a local SQLite review service |
| Voice | Optional consented Gemini transcription; device speech playback | Device playback; hosted transcription requires hosted configuration |

## 5. State, security and human oversight

1. The entrypoint registers routes before authentication and initializes the
   database context before running protected views. Account switches clear old
   form/session values; an unavailable configured database fails explicitly.
2. In beta, admission requires verified Google identity and explicit self-attested
   adult/India/sample-only eligibility before profile creation. Age and location
   are not independently verified. Restricted mode retains the approved allowlist.
3. The trusted server assigns the authenticated actor context to the restricted
   PostgreSQL role. RLS isolates case, field and profile records. The separate
   review service enforces assignment, consent and reviewer eligibility.
4. In beta, Gemini and Open-Meteo attempts reserve a persistent quota entry and
   active lease before sending external requests, count failures, and fail closed
   on policy/storage errors. Observed test configuration: 10 admissions, 6 calls
   per user per rolling day, 12 global per rolling day, 4 global per rolling minute,
   and 30 total. Limits can be changed privately by the operator; these are app
   caps, not provider guarantees. Optional voice and town lookup consume the
   same ledger. The database is not directly exposed to browser users.
5. In-progress input is held in Streamlit session state and can be lost on restart.
   Finalized cases, images, sources and review records persist in PostgreSQL.
   Case History and Crop Health Passport display stored records, not automatic
   cross-case model memory.
6. Requesting review copies a previewed consented snapshot to a separate scoped
   record (photos optional). The assigned reviewer may begin and submit separate
   immutable feedback; the farmer can withdraw a pending/active request. Original
   AI report remains unchanged. No external notification, appointment, professional
   credential verification or guaranteed response.

Use only non-sensitive synthetic sample material. Do not submit identity details
or real confidential farm information to the unpaid model provider. Keep all
credentials in ignored local secrets or deployment secrets. Reviewer assignment
is administrator-controlled, and server credential compromise is outside the
protection afforded by actor-context RLS. No comprehensive penetration/load test,
automatic deletion workflow or backup restoration guarantee is claimed.

## 6. Evidence and boundaries of verification

- User-reported full regression at `752f16c`: 226 automated tests passed; this
  includes simulated scenarios and is not 226 live agricultural accuracy trials.
- Live PostgreSQL persistence and restricted RLS smoke, expert-review migration
  and two-account human demo were observed on 26 December.
- On 27 December a previously unapproved Gmail account entered public beta,
  accepted conditions, saw empty field/history counters and no reviewer workspace,
  created a sample tomato investigation and finalized it. The report displayed
  visually extracted observations and three weak, explicitly unconfirmed causes
  across disease, pest and nutrient categories. No independent accuracy review.
- New-account report recovery after sign-out, reverse isolation, rollback-to-
  restricted and live quota-denial tests have not been confirmed in the supplied
  evidence. Full live weather/soil/voice checks and professional expert validation
  also remain open. Do not interpret successful screenshots as a production release
  or comprehensive security certification.

## 7. Editable diagram sources

The rendered SVGs are documentation assets, not runtime dependencies. Edit the
Graphviz source in `docs/architecture/` and regenerate with Graphviz if needed:

```sh
dot -Tsvg docs/architecture/system.dot -o docs/architecture/system.svg
dot -Tsvg docs/architecture/workflow.dot -o docs/architecture/workflow.svg
```

For further operational detail see [cloud deployment](cloud-deployment.md),
[public beta](public-beta.md), [expert review](expert-review.md), and
[scenario tests](test-scenarios.md).
