# Capstone alignment — PS11

Project: AnnRaksha AI (अन्नरक्षा), Agriculture / Precision Agriculture.
Reference: supplied *Agentic AI Capstone Project Guidelines* (sections 4, 6–8,
11), *ProblemStatements-Capstone Project-AgenticAI* (PS11), and the project
master handoff. These documents specify a functional individual MVP,
three specialized roles, two tools, multi-step execution, relevant RAG/state,
validation, human oversight where required, and at least five realistic
test scenarios. Custom Python workflows are permitted.

## Requirement / evidence map

| Requirement | Implementation | Verification / limitation |
|---|---|---|
| LLM | `tools/model_client.py` Gemma or Gemini | Both used in baseline investigations; new revision not live-tested |
| Three specialized roles | `services/agents.py` observation, investigation, validation | Separate vision/text calls plus bounded hosted same-model review; local validation uses rules |
| Supervisor/autonomy | `services/investigation.py`, `SupervisorPolicy` | Bounded conditional retrieval retry, question selection and review route; not open-ended planning |
| Two tools | Multimodal inference, `services/rag.py` case retrieval and optional `tools/weather.py` regional context and `tools/soil.py` structured soil review | Actual baseline invocation; scenario tests simulate model and run bundled RAG |
| RAG / operational data | Local PDF-derived corpus and cloud note profile | Cloud 14 notes, six crops; no expert verification or semantic search guarantee |
| Memory/state | `services/database.py`, `views/new_investigation.py` | Case state, history and unchanged-image reuse; cloud PostgreSQL live smoke and deployed case retrieval passed; cold deep-link verification pending |
| UI | Streamlit pages | Baseline dashboard and tomato report observed |
| Validation | `tools/schemas.py`, category rules and ValidationAgent | Schema, crop, unconfirmed status, citation range, conservative ranking; hosted same-model claim review, not independent verification |
| Human oversight | Expert-review flag, no treatment authorization, farmer-controlled finalization | Explicit not-reviewed warning; consented role-scoped review request and human feedback workflow implemented; two-account live demo verified; qualified agricultural review pending |
| Explainability | Report and persisted action trace | Evidence, observations, inputs and limitations; no private reasoning |
| Five realistic scenarios | [Scenario checklist](test-scenarios.md), `tests/test_capstone_scenarios.py` | Six repeatable simulated workflow scenarios plus guard tests; real model scenario suite incomplete |
| Repository / documentation | README, requirements, env example, Mermaid flow, cloud guide | Source and setup tracked; credentials and private corpus excluded |
| Working prototype | Expert review baseline `115896f`, 26 Dec 2026 | Hosted sample tomato reports, persistent retrieval and two-account demonstration review observed; re-test new revision before rollout |

## Actual workflow

See the Mermaid architecture in [README](../README.md#agentic-investigation-workflow).
The supervisor checks inputs, obtains or reuses image observations, invokes
crop-specific retrieval, and performs at most one narrower search when needed.
The Investigation Agent receives structured observations and eligible retrieved
sources (not the original images). The Validation Agent applies rules, validates
numbered references and ranks causes conservatively. Hosted inference also
checks numbered supporting claims against their cited text in a separate,
bounded model request; unsupported or unreviewed claims are removed from support
and retained in validation notes. The supervisor chooses one
new proposed follow-up or returns the incomplete report for human review. The UI
limits successful follow-up rounds to three and permits the farmer to finalize.
The system saves the report, photos, references and action trace; it can optionally share a consented snapshot with an approved human reviewer; no external agronomist routing, treatment prescription or confirmed diagnosis.

## PS11 capability gaps (tracked separately from software compliance)

Soil and nutrient measurements: optional structured inputs covering the 12 Soil Health Card parameters, original units, source, date and reported ratings. Deterministic completeness and marker checks; no verified laboratory access, automatic deficiency thresholds or regional proxy substitution. Live deployment verification pending. Regional weather: optional Open-Meteo public-town lookup, modeled recent and forecast context persisted separately; simulated tests passed and live provider smoke passed on 25 Dec 2026; deployed case verification remains pending. No on-farm measurements or weather alerts. Expert handoff: optional internal review queue with consent, persisted human feedback and withdrawal; migration, enrollment, live smoke and two-account demonstration passed on 26 Dec 2026; qualifications and scientific feedback not independently verified. The hosted same-model review is not independent semantic verification, and
it does not check contradictions or uncited statements. Local inference keeps
its rule-only validation. Persistent cloud storage via optional PostgreSQL is implemented; live PostgreSQL smoke and deployed home-first case retrieval after restart passed; direct cold-start route verification pending. English/Hindi voice input (hosted only) and local-device voice playback have been implemented for investigation intake and results; live verification remains pending. Do not claim unimplemented or unverified capabilities.

## Baseline screenshots

The following sample-only user-supplied images show the **previous** deployed
baseline, not results of the current changes.

![Unconfirmed competing causes](screenshots/cloud-baseline-hypotheses.webp)

![Uncertainty, follow-up and retrieved source](screenshots/cloud-baseline-evidence.webp)

The earlier missing-confirmation contradiction is visible in the first image;
the new guard addresses explicit phrases but requires live retesting.

## 27 December release hardening

Public beta access is optional and disabled by default. See [public beta](public-beta.md) for prerequisites and limitations. New release is not yet live-verified. No prior validation result establishes agricultural accuracy.
