# Independent cloud deployment — feasibility branch

The existing local MVP remains the default (Ollama/Gemma 4 12B).
This branch adds an opt-in Google-hosted Gemini client, not a live deployment.
No provider account, API key, corpus upload or paid plan is provisioned here.

## Candidate architecture

- Streamlit Community Cloud for the application, provided dependency installation
  and resource limits are verified. Its free service may sleep.
- Google Gemini Developer API, candidate `gemini-3.1-flash-lite`, for both
  existing model calls; this is **not** the same model as local Gemma 4 12B.
  API access/quotas, JSON schema compatibility and quality must pass live tests.
- Keep SQLite for isolated disposable demo cases initially. Do not promise
  durable case storage until a persistent volume or hosted database is integrated.
- Preserve the SQLite RAG retriever; the extracted files must be supplied
  privately by an authorized owner, with permission for cloud processing.
  All source-license statuses in the current tracked registry are unverified.
  The existing code requires these extracted files to rebuild the index.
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
ANNRAKSHA_GEMINI_MODEL = "gemini-3.1-flash-lite"
ANNRAKSHA_DEV_MODE = "false"
GEMINI_API_KEY = "replace privately"
```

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
3. Provision a permission-cleared RAG corpus and rebuild the index.
4. Confirm host dependencies, OAuth and controlled demo access.
5. Choose persistent storage or explicitly label demo storage as disposable.
6. Test laptop-off availability, follow-ups, case history, privacy and quota failure.
7. Record five realistic capstone scenarios and limitations.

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
