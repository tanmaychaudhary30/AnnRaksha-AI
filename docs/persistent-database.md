# Persistent case storage (optional Supabase PostgreSQL)

The local default remains SQLite, including the SQLite FTS5 retrieval index.
Only farmer profiles, field records, completed cases, report JSON (including
retrieved evidence, weather, soil and answer context) and sample crop photos
move to PostgreSQL. Crop Health Passport uses the same persisted case history.
In-flight follow-up forms still live in Streamlit session state and are not
durable. Raw voice recordings are not saved.

## Prerequisites and limits

Use a new dedicated **Free** Supabase project, not a production project.
Free projects have a 500 MB database and can pause after low activity; this
is persistent sample storage, not a promise of perpetual uptime or backups.
Do not enable paid billing. Use only approved Google accounts and synthetic
or non-sensitive sample fields and images. OAuth identifiers, email, display
name and picture URL are stored as account metadata. Avoid real phone numbers,
precise field addresses and other personal information. Hosted inference
consent and the existing sample-only restrictions still apply.

- Pricing: https://supabase.com/pricing
- Session pooler and verified TLS: https://supabase.com/docs/guides/database/psql
- Project pausing: https://supabase.com/docs/guides/platform/free-project-pausing

## One-time setup on your laptop

1. Create a new free project in https://supabase.com/dashboard, choose a nearby
   available region, and privately store its database password. No Supabase
   Auth, API keys or service-role JWT are required; Google OAuth stays in place.
2. In the project's **Connect** panel choose **Session pooler** (IPv4, port
   5432). Copy the exact pooler host, not the direct host or a guessed cluster.
   Copy the project reference (the suffix of `postgres.PROJECT_REF`).
3. Download the project's server root certificate from database settings.
   Use the PEM certificate file (text starting with BEGIN CERTIFICATE).
4. From the cloud worktree's activated Python environment run:

   ```powershell
   python -m pip install -r requirements.txt
   python -B -m scripts.setup_postgres
   python -B -m scripts.smoke_postgres --confirm-sample-write
   ```

   The setup program asks for the host, project reference, certificate path
   and admin database password through a hidden prompt. It creates a private
   `annraksha` schema and a separate login role, verifies the restricted
   connection and writes the application credentials into the ignored file
   `.streamlit/postgres-secrets.toml`. It doesn't save the admin password.
   Do not run it against a shared or production database. Do not repeat setup
   after success; it would rotate the dedicated role password. The smoke writes
   two synthetic profiles and one tiny case, checks reconnect, binary and JSON
   retrieval, idempotent saves and cross-farmer read/write refusal. These
   synthetic rows remain stored but are not sign-in accounts.

5. In Streamlit Community Cloud, open the existing app's **Settings → Secrets**.
   Preserve all existing inference, allowlist and OAuth secrets.
   Privately copy the generated five root-level keys into Secrets **above
   [auth]**. Replace any existing `ANNRAKSHA_DB_BACKEND` entry instead of
   duplicating it. Leave the existing SQLite path unused. Save/reboot.

   ```toml
   ANNRAKSHA_DB_BACKEND = "postgres"
   ANNRAKSHA_POSTGRES_HOST = "exact-session-pooler-host"
   ANNRAKSHA_POSTGRES_USER = "annraksha_app.PROJECT_REF"
   ANNRAKSHA_POSTGRES_PASSWORD = "generated-app-role-password"
   ANNRAKSHA_POSTGRES_CA_PEM = "generated-certificate-string"
   ```

   These placeholders are not credentials. Copy the generated file privately
   without posting it in chat or committing it. Keep the actual DB project and
   role passwords private. The app uses TLS hostname/certificate verification.

6. Sign in, check the "Cloud PostgreSQL" storage label, create a sample plot and
   case, open the report, reboot from Streamlit's Manage App panel and sign in
   again. Verify the same IDs, images, case history and Health Passport. Check
   a second approved test account cannot see the first account's case.
   The smoke is not a substitute for this deployed UI test.

## Security and failure behavior

- Google OAuth validated subject is passed server-side to each storage operation.
- A private role can select/insert rows and update farmer profiles only. No
  schema ownership, application table delete grants, or bypass-RLS role.
- RLS is enabled and forced on the four tables, with transaction-local farmer
  scope and composite foreign keys to prevent cross-owner field/image links.
  This is defense in depth against missing filters, not end-user JWT database
  authentication. A stolen server role credential can change the actor context;
  keep it on the server and rotate it if exposed.
- Connections open within each outer CRUD operation and close after commit or
  rollback; no database connection is held during model inference. SQL values
  use bound parameters. Transport is TLS verify-full.
- A failed PostgreSQL connection/configuration produces a generic error; no
  fallback to SQLite. The previous validated report stays in session for a
  save retry. A stable case ID prevents a second write if commit succeeded but
  the response was lost. That retry guarantee is scoped to the same live
  pending case; a lost browser session cannot resume an unfinished case.
- Save report plus photo bytes in one transaction. Cloud intake restricts
  total photo size to 10 MiB per case; monitor database usage and stop adding
  samples before the provider limit. There is no automated retention, backup,
  deletion or storage quota accounting in this revision.

## Existing records and rollback

No existing local or temporary cloud SQLite records are imported automatically.
This avoids uploading private data without approval. Before switching, keep
any evidence needed for the capstone, as the temporary hosted SQLite may already
have been reset. Local SQLite remains the default if no backend setting is
provided. Changing the backend to SQLite is an explicit configuration change
and will not display the PostgreSQL records. Do not use an admin credential in
the deployed app. Review logs and data handling with an expert before any
real-farmer deployment.

### Cold-start routing regression

On 26 Dec 2026 a live PostgreSQL smoke passed, then the deployed dashboard
saved and displayed a tomato case. After a cloud reboot, hitting the saved
`/case_history` URL activated legacy automatic `pages/` discovery and raised
a missing-session-state error. This was a routing failure, not proof of lost
data. The view files now live under `views/`; explicit navigation is registered
before authentication, while page execution remains gated until the authenticated
farmer and database have been initialized. Existing public route names are retained.

Retest with a new session opened directly at `/case_history` after a cloud app
reboot: unauthorized sessions must show sign-in, authorized sessions must load
the authenticated case history with the same pre-reboot case and image. No
database migration or secret change is needed for this routing fix.
