# Human expert escalation (restricted hosted capstone)

## User workflow

An AI report remains **inconclusive** and unchanged. A farmer can open
Expert Review from a completed Investigation Results page or the navigation.
Choose a saved case and another approved reviewer account. Inspect the exact
snapshot, optionally include the original non-sensitive sample crop photos,
and explicitly consent. Requests are not sent to public agencies, emailed, or
automatically routed to a real agronomist. The assigned account must sign in
and view its own reviewer workspace.

| State | Action |
|---|---|
| Pending | Farmer submits consented request; assigned reviewer can see it. |
| Under review | Assigned reviewer explicitly begins; Google subject bound to the request. |
| Reviewed | Assigned reviewer submits an outcome and human-authored note with attestation. |
| Withdrawn | Farmer withdraws a pending or under-review request; it disappears from reviewer access. |

The farmer can see review status, dates and feedback separately from AI findings.
A review cannot be overwritten once submitted or reopened after withdrawal.
A duplicate case/recipient request returns its existing status. A different
approved reviewer may be requested separately. Actual qualifications are not
verified by the software: enroll only reviewers who consent to participate,
and label demonstration feedback as synthetic. No clinical/agricultural
diagnostic authority or treatment authorization is implied.

## One-time migration and configuration

The existing SQLite/local mode, RAG, database credentials, reports and schema
remain unchanged. This is hosted PostgreSQL-only. The feature is off by default
so updated code can be deployed safely before database provisioning.

From the activated cloud worktree, run:

```powershell
python -B -m scripts.setup_expert_review
python -B -m scripts.smoke_expert_review --confirm-sample-write
```

Enter REVIEW and the existing Supabase database administrator password privately.
The script reads the already-generated ignored
`.streamlit/postgres-secrets.toml` file; no password rotation, new project,
billing or dependency is required. The smoke creates three synthetic profiles,
one case and two internal review requests, with no actual human participation
or external notifications. It checks access, RLS and transition guard, withdrawal,
idempotency, and persistence after reconnect. No AI request is made.

After live smoke passes, add these two root-level Streamlit Cloud secrets ABOVE
the existing `[auth]` table (replace existing keys if present):

```toml
ANNRAKSHA_EXPERT_REVIEW_ENABLED = "true"
ANNRAKSHA_EXPERT_REVIEWERS = "consenting-reviewer@example.invalid"
```

Replace the fictitious address with an actual consenting reviewer Google account.
It must also occur in the existing comma-separated
`ANNRAKSHA_DEMO_ALLOWED_EMAILS` list (and Google OAuth test users if required).
Keep the existing farmer email and all other secrets. Reviewer addresses are
shown in the farmer assignment selector; obtain explicit agreement to listing.
Use a separate approved test account for demonstration; do not claim it is an
agronomist. If no eligible reviewer is enrolled, the UI clearly states that
no review can be requested. Never post secrets or reviewer personal details
in chat or commit them.

## Privacy and authorization

- The review service derives the actor from the authenticated, verified Google
  identity; only allowlisted reviewer emails that also pass the demo allowlist
  get reviewer context. Farmers cannot review their own case.
- Review snapshots are immutable under the application role. They duplicate
  only selected saved context fields and the AI report with retrieved passages,
  weather and soil. Raw profile contacts, field location, raw additional/follow-up
  context, file names and the image fingerprint are excluded. Free-text report
  content may still include personal data: the farmer sees the exact snapshot
  preview and must consent. Optional photos are copied as base64 without filenames
  (metadata inside photos may still reveal information; use only non-sensitive
  sample photos). Up to 10 MiB of original photo bytes per request, 256 KiB report
  snapshot; duplicated data consume database quota. No raw audio upload.
- Separate table, forced RLS, recipient email plus subject binding after claim,
  column-specific grants, state-transition trigger and ownership composite foreign
  key. Reviewer never receives general access to another farmer's original case,
  profile, or other fields. The trusted server role sets actor context; a stolen
  server credential can forge context, as with the original storage layer.
- Withdrawal hides records from the reviewer going forward; it does not delete
  data or recall information already seen/copied. Completed review remains
  immutable; no retention/deletion workflow is implemented.
- No notifications, external expert directory, appointment or SLA. No model
  generates human feedback or changes review status. Operator must enroll accounts
  and coordinate actual expert participation independently.
- Tests simulate service behavior with SQLite and mock auth. PostgreSQL RLS
  and trigger behavior require live smoke, and two separate authorized account
  browser sessions must test deployed sharing and access.

## Live UI acceptance checklist

1. Farmer signs in; creates/opens a sample saved case and checks exact preview.
2. Without consent, request must not be created. With consent and a second
   approved reviewer, confirm Pending status and unique review ID.
3. Sign in as reviewer in another browser session, view only the assigned case,
   begin review; farmer sees Under review.
4. Submit a synthetic test note with attestation; farmer sees Reviewed and
   separate human feedback; AI report remains inconclusive. Try a second submit.
5. On a separate request, test withdrawal and access refusal after withdrawal.
6. Restart and verify persisted review state. Remove reviewer allowlist entry
   when a test reviewer is no longer authorized (also revoke demo login if needed).
