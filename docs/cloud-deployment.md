# Cloud deployment — configuration and release guide

The deployed capstone uses Streamlit Community Cloud, Gemini 3.1 Flash Lite,
bundled SQLite FTS5 notes, Google OIDC and Supabase PostgreSQL. The local default
remains Ollama/Gemma and SQLite. Restricted is the safe default; capped public
beta has been demonstrated with sample data on 27 Dec 2026. See the
[final validation record](final-validation.md) for actual evidence and open gates.
The configuration below describes prerequisites for a new isolated deployment,
not instructions to repeat successful migrations.

## Deployment architecture

- Streamlit Community Cloud for the application, provided dependency installation
  and resource limits are verified. Its free service may sleep.
- Google Gemini Developer API, candidate `gemini-3.1-flash-lite`, for both
  existing model calls; this is **not** the same model as local Gemma 4 12B.
  API access/quotas, JSON schema compatibility and quality must pass live tests.
- Keep SQLite for isolated disposable demo cases by default. Optional hosted
  PostgreSQL is implemented; provision and verify before claiming durability.
- Preserve the SQLite RAG retriever. Select the separate `cloud_demo` profile
  for 14 short original summaries of linked agricultural references across six crops.
  The local corpus remains unchanged and is not uploaded. The demo notes are
  source-linked factual paraphrases, not verbatim source documents; they have
  not been reviewed by an agronomist and cover only selected conditions.
- Secure Google OAuth callback and credentials on the deployed hostname;
  restrict demo access and never enable development login publicly.

The official capstone guidelines permit hosted LLMs and a custom Python
architecture. They require an actual working prototype, test scenarios and an
architecture diagram, not a particular cloud vendor.

## Configuration

Local mode is unchanged. To opt into a hosted **sample-only** demo, set these
in the server environment (or root-level Streamlit secrets, which are exposed
as environment variables by Streamlit):

```toml
ANNRAKSHA_MODEL_BACKEND = "gemini"
ANNRAKSHA_RAG_PROFILE = "cloud_demo"
ANNRAKSHA_GEMINI_MODEL = "gemini-3.1-flash-lite"
ANNRAKSHA_DEV_MODE = "false"
ANNRAKSHA_HOSTED_DEMO = "true"
ANNRAKSHA_DEMO_ALLOWED_EMAILS = "your-approved-google-email@example.com"
ANNRAKSHA_DB_PATH = "/tmp/annraksha-demo.sqlite3"
GEMINI_API_KEY = "replace privately"
```

Use a new disposable demo database, not a copy of the local farmer database.
The hosted-demo flag overrides development login. Restricted mode uses a
server-side list of verified Google email addresses; public beta is a separate
opt-in policy with persistent admission and quotas (see public-beta.md). The template default SQLite database
is not durable on a free ephemeral host; this is intentionally a restricted
capstone demo, not production. Set the Google OAuth secrets in the same
private configuration. See `.streamlit/cloud_secrets.toml.example`.

Never commit real keys. Use a separate credential/project with billing disabled
if zero expenditure is required. Confirm free-tier access before deploying.
No automatic local-to-cloud fallback is implemented. The hosted demo requests
explicit consent before sending sample cases; real personal data must not be
submitted when provider data terms are unsuitable. The free tier can use data
to improve provider products.

## Gates before public sharing

1. Verify current account-specific free model access and quota.
2. Run live tests for text, images, the actual investigation schema and a full
   synthetic investigation with authorized evidence. Verify quality and failure handling.
3. Rebuild and verify the bundled limited cloud note index; review sources and limitations.
4. Confirm host dependencies, OAuth and controlled demo access.
5. Choose persistent storage or explicitly label demo storage as disposable.
6. Test laptop-off availability, follow-ups, case history, privacy and quota failure.
7. Record five realistic capstone scenarios and limitations.

The `cloud_demo` profile uses a fresh in-memory SQLite FTS5 index per investigation;
no PDF page number is asserted for web notes (section 1 identifies the note).
The default local profile still uses the original extracted text files.

Run `python -m scripts.check_cloud_readiness` for a non-network configuration/corpus
check. A passing check is not proof of production readiness; manual gates apply.

Official references:
- https://aistudio.google.com/docs/pricing
- https://aistudio.google.com/docs/models/gemini-3.1-flash-lite
- https://aistudio.google.com/api-reference/generate-content
- https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app

For a narrowly scoped live check, `python -m scripts.smoke_hosted_inference`
uses two requests with generated synthetic data only. It consumes provider
quota and must be run with an explicit hosted backend and private key. It
does not assess agricultural accuracy.

## Streamlit Community Cloud settings

Select repository `tanmaychaudhary30/AnnRaksha-AI`, branch
`feature/cloud-deployment`, entry point `app.py`, and an available
`streamlit.app` subdomain. Prefer Python 3.11 (the locally tested interpreter).
In Advanced settings > Secrets, enter the actual private values using
`.streamlit/cloud_secrets.toml.example` as the template. The Google OAuth
web client's authorized redirect URI must match the deployed URL exactly
with the suffix `/oauth2callback`. The app must not expose a development login
or allow unauthorised accounts. Do not enable billing. A free-hosted application
can sleep or restart; without persistent configuration the SQLite demo database is disposable.

References:
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy
- https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
- https://docs.streamlit.io/develop/tutorials/authentication/google

## Hosted source-claim review

The hosted workflow now makes at most one additional text-only model request
per investigation or follow-up when numbered supporting claims are eligible.
It sends the selected crop, hypothesis labels, cited claim text and their
retrieved passages (no raw images or farmer profile). Claim text can include
sample case context. This consumes provider quota and adds latency; no new
account, API key or paid service is required. The same model checks support;
it is not an independent expert or a diagnostic guarantee. Failed or
incomplete review, invalid references and review-limit overflow remove
affected cited claims from supporting evidence and downgrade affected causes.
The report keeps an audit note and requires expert review. Local Ollama does
not make the additional request by default.

## Optional weather context

Open-Meteo geocoding and forecast calls use its public non-commercial endpoints
for the capstone only. No added secret, credentials or paid subscription.
Use public town/district sample locations; do not search private addresses.
The selected town is not automatically inferred from farmer details. The
weather snapshot is stored with the existing case report; it persists when
PostgreSQL is configured. A failed weather request is explicitly
recorded and case analysis continues. See [weather intelligence](weather-intelligence.md)
for the live test, terms, source attribution and modeled-data limitations.

## Optional soil context

The investigation form accepts manually transcribed, non-sensitive sample soil
values/ratings only. Users choose the provenance and optional sample date.
The 12 Soil Health Card parameters are represented as optional structured
inputs without automatic classification or fertilizer recommendations. Soil
data travel through the existing consent-protected hosted analysis request
and are saved in the case report. No new secret, external soil service or
database migration is required. See [soil intelligence](soil-intelligence.md).

## Persistent case storage

See [persistent database setup](persistent-database.md). PostgreSQL is opt-in;
no existing records are migrated, and configured database failures do not fall
back to SQLite. Live provision, smoke and restart verification are required.

## Expert review

See [expert review setup](expert-review.md). Optional, restricted hosted workflow; apply additive migration before enabling it. No existing secrets are replaced or new external provider connected.

For the demonstrated PostgreSQL deployment and outstanding checks, see [final validation](final-validation.md).
