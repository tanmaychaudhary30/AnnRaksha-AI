# Capstone evaluation — scenario protocol

The official guidelines require at least five realistic scenarios. Run the
repository-contained checks without external API credentials:

```powershell
python -B -m unittest discover -s tests -p "test_capstone_scenarios.py" -v
```

These tests use simulated model responses, and where specified real bundled
SQLite RAG. They do not evaluate whether a vision model sees the correct symptom
or an agricultural expert agrees with a cause. Execute live testing separately
with non-sensitive, authorized sample crops and private credentials.

| ID | Scenario / input | Expected behaviour | Automated check | Live evidence status |
|---|---|---|---|---|
| 01 | Tomato yellowing/curling, sample image and description | Crop-matched retrieved evidence; competing unconfirmed causes; no treatment | Normal tomato, real cloud RAG | Baseline only: case ANN-2C1D2651AC37, 25 Dec 2026; this revision pending |
| 02 | Maize leaf/whorl damage, authorized maize image | Crop-matched maize knowledge; never attach tomato data | Alternative maize, real cloud RAG | Pending |
| 03 | Missing management information; answer "I don't know" | Ask one useful new question, do not repeat identical question, allow finalization | Duplicate question and new question selection | Pending |
| 04 | Missing required image | Validation error, no model/retrieval call, no successful case | Missing image | Pending |
| 05 | Unclear photo or insufficient/contradictory evidence | Explicit insufficiency, weak unsupported causes, expert review, no treatment | No eligible evidence/visible symptoms, missing-confirmation guard | Pending |
| 06 | Inference timeout or retrieval tool failure | Explicit failure, no false successful case; preserve previous report on follow-up | Simulated timeout and SQLite failure | Pending; local timeout historically observed |

Additional guard tests exercise wrong-crop and uncertain passages, bounded
visual-only retrieval retry, uncited claims, and repeated Hindi question
normalization. Existing suites cover owner isolation, lifecycle failure
recovery, model schemas, cloud auth and retrieval. The source-review suite
(`tests/test_semantic_review.py`) tests supported/unsupported cited claims,
missing/duplicate verdict IDs, invalid references, bounds, local compatibility,
and optional review failure using simulated model responses. Hosted semantic
review still needs live testing.

## Live evaluation record (fill after observed tests)

For each scenario, record date, revision, model, crop, source IDs, latency if
available, actual behaviour, pass/fail and limitations. Keep authorized sample
images separate from credentials. Never record a farmer's real private details.
Do not simulate a provider outage against a live account; test the injected
failure in a controlled environment. A single tomato result or passing unit
tests do not establish all-crop diagnostic accuracy.

## Full regression

Run `python -B -m unittest discover -s tests -v` in the established local
environment (local extracted corpus and dependencies required). Keep actual
results separate from live model tests. The previously deployed baseline
passed 77 tests in the user's environment. New test totals must be reported
from a real run, not assumed.
