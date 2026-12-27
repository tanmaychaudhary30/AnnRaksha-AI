# Final capstone release handoff

27 December 2026 · documentation based on implementation `752f16c` and
architecture commit `6c62214`. Project is an individual educational prototype.

## Verified milestones

| Milestone | Evidence |
| --- | --- |
| Core investigation | Earlier and current live tomato reports, bounded workflow |
| Persistence | PostgreSQL restricted-role migration and smoke; report/photos retrieved after restart and home-first login |
| Human review | Additive migration, RLS smoke and distinct approved test accounts; farmer saw separate demonstration review |
| Public information | GitHub Pages homepage, privacy policy and terms published; Google branding configuration entered |
| OAuth | External audience, In production; previously unapproved Gmail successfully accessed capped beta after assent |
| Public beta guards | Migration/restricted quota smoke, 218-test checkpoint; 226-test final regression reported |
| Final UI | Liquid glass dashboard, active navigation, frosted panels, investigation and results screens demonstrated |
| Documentation | Architecture diagrams, README, requirement and test scenario maps |

Google Cloud Verification Centre displayed no sensitive/restricted scope
verification requirement but branding was not shown to users pending
verification. Do not claim verified Google branding or unrestricted access.

## Quota / capacity evidence (operator screenshots)

- Google AI Studio displayed Free tier, Gemini 3.1 Flash Lite, 15 requests/min,
  250,000 input tokens/min and 500 requests/day for the displayed project.
  Quotas are not guaranteed; verify deployed key association and monitor usage.
- Operator configured cap: 10 consenting Google subjects, 6 external attempts
  per user per rolling day, 12 global per rolling day, 4 global per rolling minute,
  30 lifetime attempts; one active lease. Includes failed attempts and optional
  model, voice and weather requests; one investigation can use multiple calls.
- Supabase status screenshot: Healthy, Nano, Central EU Frankfurt; CPU 2%,
  disk 15%, RAM 53%, connections 10/60. This is a point-in-time resource
  snapshot, not a database-plan quota or availability guarantee.
  No backups displayed. Actual database-size quota and backup restoration
  capability have not been established; do not use for real farm records.

## Submission readiness checklist

- [x] Application source on deployment branch.
- [x] Working hosted sample-only prototype with user-reported validation.
- [x] More than five documented simulated scenario groups.
- [x] README, setup, requirements and non-secret configuration examples.
- [x] System architecture and bounded agentic workflow.
- [x] Baseline screenshots and dated current live evidence summary.
- [x] PS11 and official minimum requirements mapped.
- [ ] Confirm evaluator can access repository and app with approved or eligible account.
- [ ] Review tracked files and history for secrets/private data before sharing.
- [ ] Confirm actual plan/storage headroom and private backup if keeping beta open.
- [ ] Monitor support contact and establish identity-verified manual deletion procedure.
- [ ] Verify latest documentation commit, capture current sanitized interface screenshots
      for submission if required, and submit using the instructor's designated process.

## Recommended release mode

For final academic evaluation, restricted access with approved evaluator accounts
is sufficient; public beta is not mandated by the guidelines. Keep the public
information website available. The live beta demonstrated admission and saved
a sample case, but the broader acceptance sequence is not fully verified.

If keeping beta open, complete live no-assent denial, account switch/re-login
and reverse isolation, assigned reviewer continuity, safe low-cap denial test
(on a controlled test deployment), and rollback-to-restricted checks. Verify
provider terms, remaining storage and operator support procedures. Avoid broad
distribution until these pass. To close new admission, set
`ANNRAKSHA_ACCESS_MODE = "restricted"` in the private deployment configuration,
preserve the original allowlist and approved reviewer configuration and reboot
if necessary. Switching modes does not delete stored sample records.

## Outstanding validation beyond prototype submission

Qualified agronomic review / labeled visual accuracy, representative live
cases across all six crops, integrated weather/soil cases, EN/HI voice recording
and device playback, direct cold deep-link after reboot, production security/load
testing, secure retention/deletion and tested backup restore. No measured
agricultural outcome, professional qualification, guaranteed uptime or
unrestricted public deployment is claimed.

The assessed capstone software is implemented. Formal submission acceptance
depends on the instructor; this document is not an institutional certificate.
