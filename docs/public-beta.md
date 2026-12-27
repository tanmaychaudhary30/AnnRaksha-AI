# Restricted-capacity public beta (sample only)

**Do not open access before verifying the migration, provider terms/quotas, and
all tests.** Restricted mode is unchanged by default. No existing case or review
records are changed by the additive migration. Public beta is meant for adult
professional capstone testers in India, not an unrestricted public agricultural
advisory service, not a minor-facing service, and not for sensitive data.

## Demonstrated status (27 December 2026)

Migration passed, OAuth External/In production and one previously unapproved
Gmail account completed assent, entered an empty dashboard, did not see reviewer
workspace and saved a synthetic tomato report. Actual test caps were 10 accounts,
6/user/day, 12/global/day, 4/global/minute and 30 total. Live quota denial,
no-assent refusal, reverse isolation/re-login and restricted rollback were not
confirmed; broader public rollout remains unvalidated. See
[final validation](final-validation.md). Keep restricted access for capstone
submission if outstanding controls cannot be verified.

## 1. Prepare while restricted

Run the complete regression in the established environment (with local extraction
corpus), and then the private migration:

```powershell
python -B -m unittest discover -s tests -p "test_*.py" -v
python -B -m scripts.setup_public_beta
```

Type BETA and enter the Supabase database administrator password privately (not
an API key). The migration uses the ignored existing PostgreSQL connection
snippet. The restricted-role check tests admission, one per-user limit,
release, access to ledgers and nonmember denial. All test writes roll back.
Do this before launch on the dedicated demo database. The check is not a load
test. Keep current OAuth and reviewer settings; do not share credentials.

## 2. Confirm Google and resource requirements

In Google Cloud Console > Google Auth Platform > Audience, confirm External.
Publishing to production allows users outside the test list, subject to Google's
verification requirements and account restrictions. Keep the existing redirect
URI and narrow OpenID/email/profile scope. Review the provider terms before
publishing. Google may request verification; if blocked, keep restricted.
Check available Gemini model limits in Google AI Studio, free-tier data use terms,
and Supabase storage headroom. No usage numbers below are provider allowances.

## 3. Choose limits before opening access

Append root-level keys ABOVE [auth] in private Streamlit Secrets. Preserve the
existing allowlist; it still restricts fallback mode and reviewer enrollment.

```toml
ANNRAKSHA_ACCESS_MODE = "restricted"
ANNRAKSHA_BETA_CONTACT = "support@example.invalid"
ANNRAKSHA_BETA_ACCOUNTS = "10"
ANNRAKSHA_BETA_USER_DAY = "6"
ANNRAKSHA_BETA_GLOBAL_DAY = "12"
ANNRAKSHA_BETA_GLOBAL_MINUTE = "2"
ANNRAKSHA_BETA_GLOBAL_TOTAL = "30"
```

Replace the fictitious support address with a real monitored contact whose owner
has agreed to publication. Caps are conservative examples; adjust downward if
actual provider limits, DB space or current usage require. Daily/minute counters
are rolling 24 hours/60 seconds. All actual external attempts initiated by the
beta (Gemini vision, analysis, semantic review, voice, Open-Meteo weather and
geocoding) count toward the same private ledger. Failed attempts are not refunded.
Only one active external request at a time. Crash leases expire after 15 minutes.
The lifetime request cap stays in the database until the administrator explicitly
raises the configured total after checking resources. Account cap counts
consenting distinct Google subjects, including existing accounts if admitted in
beta. Invalid settings, missing ledger or database unavailability fail closed.
These caps do not control unrelated use of the same provider project, exact
token limits or hosting availability.

Public beta also limits sample images to three totaling 2 MiB and five field
records per account. No new phone number may be entered; earlier records are
preserved. The model prompt has a length bound. Streamlit's per-file upload cap
is 10 MB in both modes. There is no independent image moderation, location/age
verification, comprehensive storage metering, load test or anti-bot service.
Eligibility is self-attested. Existing provider restrictions still apply.

Only after checks, change ANNRAKSHA_ACCESS_MODE to "public_beta". Keep hosted
demo true, PostgreSQL and Gemini, and development mode false. Reboot if necessary.

## 4. Live acceptance (non-sensitive synthetic data)

- Sign in with a verified Google account not in the original allowlist.
  Decline onboarding; confirm no profile is created and no protected view runs.
  Accept with an eligible adult account; confirm the dashboard and empty history.
- Create a sample plot and case; verify isolation from the owner's sample case.
- Confirm reviewer workspace cannot be opened by the newly registered farmer.
- With an existing approved reviewer, verify assigned review behavior remains.
- For a test deployment use very low caps and verify denied calls avoid Gemini
  and Open-Meteo requests; do not exhaust the real provider quota.
- Reconnect and verify usage cap persists, and account switching clears session.
- Set restricted mode again and confirm the new account cannot sign in. Existing
  records remain; no migration rollback or deletion is required. Re-enable
  only after all checks. Keep screenshots free of personal details.

## Privacy and limitations

Google account identity is stored in the farmer profile. Use synthetic/non-sensitive
case descriptions, images, audio and contextual data only. Provider terms for unpaid
Gemini can permit model improvement and human review of submitted content.
The onboarding is a disclosure/assent gate, not a complete production privacy
policy or an automated deletion mechanism. Before launch an operator must monitor
the configured contact and handle deletion requests securely (including copied
review snapshots and backup policies); requests require identity verification.
No evidence is a confirmed diagnosis. No automated expert booking or verified
agronomist credentials. Free infrastructure has quotas, resource limits and sleeps.

References: [Google Auth Platform audience](https://support.google.com/cloud/answer/15549945),
[Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits),
[Gemini API terms](https://ai.google.dev/gemini-api/terms),
[Streamlit resource management](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app).
