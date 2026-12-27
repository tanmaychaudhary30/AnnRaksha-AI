# Capstone compliance audit — AnnRaksha AI (PS11)

Audit date: 27 December 2026. Implementation baseline: `752f16c`, architecture
commit `6c62214`. Sources: supplied *Agentic AI Capstone Project Guidelines*
(sections 3–9, 11–13) and *ProblemStatements-Capstone Project-AgenticAI* (11).
This is a project self-assessment based on source and reported test evidence,
not institutional approval or independent certification.

## Section 7 — minimum feature requirements

| Requirement | Implementation and evidence | Assessment |
| --- | --- | --- |
| At least 1 LLM | Gemini hosted; local Ollama/Gemma option; live hosted reports | Implemented; hosted demonstrated |
| 3 specialized agent roles | Observation, Investigation, Validation with distinct contracts in `services/agents.py` | Implemented |
| At least 2 tools | Actual model and SQLite retrieval; optional Open-Meteo, soil/data functions | Implemented |
| At least 1 knowledge / operational source | Bundled 14 linked notes; profiles/fields/reports; local source registry | Implemented; agricultural coverage limited |
| RAG where relevant | SQLite FTS5 with crop/uncertainty filtering; source passage attachment | Implemented; live UI reported retrieval |
| Memory/state | Pending session and same-image reuse; persistent cases/history/passport | Implemented; reconnect and older case recovery observed |
| Multi-step workflow | Conditional retrieval retry, context, analysis, validation, question or finalize | Implemented; full live follow-up answer loop not recorded |
| UI | Streamlit app with nine role-dependent views and glass interface | Demonstrated |
| Validation | Pydantic; category, crop, reference, uncertainty and qualitative strength rules; hosted cited-support check | Implemented; not independent accuracy proof |
| Human-in-the-loop where high impact | No treatment authority; required expert review indicator; consented review assignment and separate feedback | Live demonstration; actual qualifications not independently verified |
| Min. 5 test scenarios | Six realistic scenario groups plus guard tests in `tests/test_capstone_scenarios.py`; regression passed as reported | Scenario suite meets count; all-live coverage not established |
| Architecture diagram | [System and workflow diagrams](system-architecture.md), SVG + editable DOT | Included |
| GitHub repository | Deployment branch `feature/cloud-deployment`; commits and app demonstrated | Included; verify evaluator access |
| README | [README](../README.md) covers requested headings, setup, tests and limitations | Included |

Custom Python is explicitly allowed by Section 3. No mandated framework,
model provider, vector database or public authentication is specified.

## PS11 expected capabilities

| Official capability | Implemented path | Verification / remaining gap |
| --- | --- | --- |
| Analyze crop descriptions and images | Observation Agent + structured intake | Live tomato symptom output displayed; no independently labeled visual evaluation |
| Retrieve disease and pest information | Crop-specific SQLite FTS5 notes with source links | Live report indicated retrieval; tests check correct crop/source filtering |
| Analyze soil and nutrient data | 12 manually supplied parameter fields, provenance, unit/rating checks and context | Implemented and automated; no live lab integration or full deployed soil case confirmed |
| Evaluate weather conditions | Optional Open-Meteo public-town modeled recent/forecast context | Provider smoke reported passed; integrated deployed weather case pending |
| Generate multiple hypotheses | Investigation Agent produces separate causes and evidence | Live beta report showed magnesium deficiency, bacterial wilt and whitefly hypotheses |
| Rank possible causes | Qualitative strength and conservative ordering | Live three weak unconfirmed alternatives ordered; no probability calibration |
| Recommend additional observations | Missing information and unanswered follow-up selection; max three successful rounds | UI offered finalize with remaining gaps; full live answers not recorded |
| Escalate uncertain cases to agricultural experts | Required expert-review flag; consented internal assigned reviewer queue | Live two-account demonstration and RLS smoke passed; no verified agricultural professional or external dispatch |

The PS11 suggested six role names are not mandatory individual services. Disease,
pest and nutrient comparison is consolidated in the Investigation Agent;
environmental/soil tools provide context and human escalation is a separate
permissioned workflow. This covers the functionality without fabricating agents.

## Sections 4 and 9 — meaningful agent behavior and industry fit

- **Bounded autonomy:** input/state-driven selection, model-generated hypotheses,
  crop-filtered retrieval, one conditional narrower visual-only retrieval attempt,
  validation and unanswered-question selection. User controls follow-up and final
  saving. Not a self-directed planner or unattended farming intervention system.
- **Industry decision:** help determine what evidence is missing before choosing
  next observations, testing or qualified review; not determine chemical treatment.
- **Explainability:** qualitative strength labels, source passages, supporting and
  contradicting evidence, validation notes and action trace. No hidden reasoning
  exposure. All findings remain unconfirmed.
- **Impact:** intended improvement to evidence organization, accessibility and
  decision quality; no measured benefit/accuracy claimed. Available indicators
  include counts of hypotheses, retrieved passages, workflow steps, test outcomes
  and case status. No crop-loss, time-savings or field accuracy benchmark.

## Section 8 — deliverables

| Deliverable | Repository evidence |
| --- | --- |
| Source code | `app.py`, `views/`, `services/`, `tools/`, `database/`, `scripts/` |
| GitHub | Deployment branch (do not submit an older unrelated main branch) |
| README / requirements / env template | [README](../README.md), [requirements](../requirements.txt), [.env.example](../.env.example) |
| Setup instructions | Local bundled-profile setup and cloud guide |
| Screenshots | [Baseline hypotheses](screenshots/cloud-baseline-hypotheses.webp) and [baseline evidence](screenshots/cloud-baseline-evidence.webp); current screenshots supplied separately by developer if required |
| Architecture | [Rendered diagrams](system-architecture.md) |
| Working application | [Hosted capstone](https://annraksha-ai.streamlit.app/) (operator controls access) |
| Test cases | [Scenario protocol](test-scenarios.md) and automated checks |
| Release and known limits | [Final validation](final-validation.md) |

## Section 11 — Responsible AI

| Area | Controls | Remaining limits |
| --- | --- | --- |
| Privacy / consent | Sample-only warnings; Google identity and report storage disclosed; explicit voice / review consent | Identity stored; provider may use free-tier content; manual deletion request handling, not automatic |
| Security | Verified Google identity for hosted use, app policy, reviewer allowlist, scoped restricted DB role and RLS; secrets ignored | No penetration test, independent age/geolocation verification, comprehensive abuse controls or tested restore |
| Bias / coverage | Six crop support label and uneven evidence warning; no categorical accuracy | No representative regional/demographic or multilingual evaluation |
| Hallucination | Crop filtering, reference checks, conservative labels, same-model review on numbered supporting claims | Other claims and contradictions not fully semantically checked; missing-not-reported issue visible |
| Human oversight | No autonomous diagnosis/prescription; human report separately stored | Not verified qualified expert review; voluntary internal assignment, no external booking |
| Reliability | Error handling, bounded retries/follow-ups, idempotent save, quota ledger; no silent DB fallback | Free provider availability and quota, unfinished sessions lost, no SLA, live quota-denial unverified |

## Assessment and exclusions

The source implements the minimum software features and all eight PS11
capabilities at prototype scope. The user reported 226 automated tests passing
on the last implementation revision; six scenarios do not establish a validated
agricultural model. The current release supports a working capstone demo, not
unrestricted production readiness. Actual instructor review, submission access,
five independent live agronomic scenarios, verified expert feedback, complete
security/load/backup testing and full live weather/soil/voice validation remain
distinct from satisfying prototype feature requirements.

The four-day/16-hour plan defines expected deliverables, not verified time logs.
No hours claimed or reconstructed. Healthcare-specific Section 10 does not apply
to this agriculture project. Recommended repository structure can be customized.
