# Capstone evaluation — scenario protocol and results

Section 8 requests at least five realistic scenarios. The repository contains
six primary scenario groups and additional guard tests. Model responses are
simulated; scenarios 01 and 02 use actual bundled SQLite FTS5 retrieval, not
live model accuracy. Running the full suite requires the established local
extracted corpus for local RAG tests. No external credentials are required by
the scenario-only suite.

```powershell
python -B -m unittest discover -s tests -p "test_capstone_scenarios.py" -v
```

| ID | Scenario / input | Expected behavior | Automated check in test_capstone_scenarios.py | Live evidence status |
| --- | --- | --- | --- | --- |
| 01 | Normal tomato yellowing/curling | Crop-matched evidence; competing unconfirmed causes; no treatment | test_01_normal_tomato_case_real_rag | Hosted tomato case saved, 27 Dec; actual output shows three weak hypotheses |
| 02 | Alternative maize whorl damage | Maize notes only; no tomato evidence | test_02_alternative_maize_case_real_rag | Live model case not verified |
| 03 | Missing context; answer "I don't know" | Avoid repeated question; select new unanswered observation | test_03_missing_information_and_repeat_question | Finalization with remaining gaps observed; live follow-up answers not confirmed |
| 04 | No required image | Validation error, no model/retrieval call | test_04_invalid_input_no_model_or_retrieval | Automated only |
| 05 | Inconclusive/insufficient evidence | Weak unconfirmed causes, gaps, expert review | test_05_uncertain_no_evidence_or_visible_symptoms | Live weak tomato hypotheses plus separate consented human review demo |
| 06 | Timeout or retrieval failure | Explicit failure, no false successful case | test_06_api_and_tool_failure | Simulated; earlier local timeout observed, no deliberate hosted outage |

Additional checks: bounded visual-only fallback, exclusion of wrong-crop and
uncertain passages, uncited strength downgrading, Hindi duplicate-question
normalization. Other suites exercise schema constraints, persistence, auth,
RLS service logic, review lifecycle, quotas, weather, soil, voice, navigation
and hosted semantic-review behavior with simulated responses.

## Full regression record

User-reported runs (not rerun for documentation-only edits):

| Revision / phase | Test count | Reported result |
| --- | ---: | --- |
| Cold-start navigation `851cac6` | 175 | OK, 7.234 s |
| Public beta `0465d12` | 218 | OK, 9.415 s |
| Initial liquid glass `cc1fc40` | 224 | OK, 6.377 s |
| Final frontend polish `752f16c` | 226 | OK, 6.163 s |

```powershell
python -B -m unittest discover -s tests -p "test_*.py" -v
```

## Live normal case — beta acceptance (27 Dec)

- Model displayed: Gemini 3.1 Flash Lite (hosted); implementation `752f16c`.
- Synthetic tomato case: yellowing older leaves, mild afternoon wilting, scattered
  patches, no visible insects reported, moist soil, unknown exact fertilizer dose.
- New Google account accepted beta conditions; zero initial fields/cases and no
  reviewer workspace observed. A fictional field and completed report were saved.
- Report displayed separate farmer and image-derived observations, retrieval
  notice and three ranked, explicitly unconfirmed weak hypotheses: magnesium
  deficiency, bacterial wilt, whitefly infestation.
- Finalize preserved uncertainty and missing-information/expert-review requirements.
- Category checks passed for those causes; **not** proof of diagnosis. Whitefly
  had no listed supporting evidence; some unreported bacterial wilt signs were
  characterized as contradiction. Missing information must not be treated as
  confirmed absence.
- No ground-truth label or qualified agronomist verification was supplied.
  Latency, exact retrieved source IDs, voice output, follow-up answers and
  new account re-login recovery were not recorded in supplied screenshots.

## Other live checks

26 Dec: restricted PostgreSQL smoke passed (reconnect, report/photo persistence,
duplicate save, RLS read/write); home-first case history retrieved after restart.
Cold-start deep-link fix implemented and automated; direct deep-link regression
in live deployment not confirmed.

26 Dec: expert-review smoke passed consent, isolation, review completion,
withdrawal, reconnect and original AI report unchanged. Two-account browser
demonstration showed Pending and Reviewed with separate synthetic participant
feedback. No actual qualified expert conclusion or notification occurred.

27 Dec: public beta additive migration and restricted quota test passed, test
writes rolled back. Gmail admission and initial account isolation demonstrated.
Live provider call-denial persistence and restricted-mode rollback not confirmed.

Weather provider smoke reported passed 25 Dec (regional modeled data only);
integrated weather/soil cases, live microphone/transcription/device playback,
broader live crop cases and independent expert assessment remain open.

For a future live scenario, record date, revision, model, crop, source IDs,
latency if measured, actual output, expected vs actual, limitations, and
independently verified labels where available. Never commit real personal data
or provider credentials. Do not deliberately exhaust provider quota or induce a
live outage. See [final validation](final-validation.md).
