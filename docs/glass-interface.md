# Liquid glass interface refresh

The existing Streamlit application retains its native controls and authenticated
page routing. This refresh layers an emerald/sage glass visual system over the
previous high-contrast component styles. It changes dashboard presentation and
adds public policy links to sign-in and beta onboarding. No model, retrieval,
database schema, quota, account-role, or session authentication changes.

- `assets/glass.css`: visual tokens, translucent layered gradient surfaces with 18px backdrop blur, luminous emerald edge highlights, matching raised/inset shadows, real native segmented tabs,
  pill buttons, recessed inputs, card shadows, responsive layout, keyboard focus,
  disabled states, reduced motion, reduced transparency, and forced-color handling.
- `components/style.py`: loads the local CSS following existing style rules.
- `views/dashboard.py`: a single headline, native investigation/history actions,
  retained metrics, supported crops, model and recent case records.
- `components/public_links.py`: verified public homepage and policy URLs.
- `tests/test_glass_ui.py`: offline checks for links, styling and selected
  foreground/background contrast endpoints.

Offline source and color checks are not a full Streamlit or accessibility audit.
Streamlit DOM selectors can vary across framework versions. Re-test on the
actual deployed version (and after any framework upgrade). Native Streamlit
sidebar collapsing remains enabled; no fake mobile navigation is introduced.

## Live checks before final Public Beta activation

1. Open the app signed out: confirm clear sign-in and working public links.
2. Sign in with an approved account. Use the dashboard investigation and history
   actions, then visit each existing sidebar route. Verify active state and keyboard focus.
3. Check the investigation form, radio/checkbox, select, upload, scroll, voice
   controls, and report tabs/expanders. Verify status messages and disabled actions.
4. Check the expert reviewer tabs. Confirm status, permissions, request workflow.
5. At narrow viewport widths, expand/collapse the sidebar and scroll long tabs.
   Verify readability without horizontal page scrolling and keyboard operation.
6. Run the full regression suite. Keep restricted mode until separately completing
   the public beta acceptance and provider checks in public-beta.md.

## Live-screen refinements

After inspecting the deployed dashboard, case history and investigation results,
the hero was shortened, active navigation marked via the actual selected Page,
and bordered content given stable CSS container keys. The speech player uses
matching button styles without JavaScript changes. These refinements do not
change authorization, session initialization, report content, or data operations.
