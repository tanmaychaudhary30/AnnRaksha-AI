"""Authenticated farmer handoff and approved reviewer queue."""
import base64
import streamlit as st

from components.layout import render_page_header
from components.report import render_investigation_report
from services.database import DatabaseAccessError, DatabaseUnavailableError
from services.expert_reviews import ExpertReviewService, ReviewInputError, OUTCOMES, STATUSES
from services.review_access import review_available
from tools.schemas import InvestigationReport


def _status(row):
    st.write(f"**Review status:** {STATUSES[row['status']]}")
    st.caption(f"Requested: {row['created_at']}")
    if row.get("started_at"):
        st.caption(f"Started: {row['started_at']}")
    if row.get("reviewed_at"):
        st.caption(f"Reviewed: {row['reviewed_at']}")
    if row.get("withdrawn_at"):
        st.caption(f"Withdrawn: {row['withdrawn_at']}")
    if row["status"] == "reviewed":
        st.subheader("Human reviewer feedback")
        st.write(OUTCOMES[row["outcome"]])
        st.text(row["feedback"])
        st.caption("Submitted by the assigned human reviewer account; qualifications and findings are not independently verified. This is separate from the unconfirmed AI report.")


def _photos(images):
    for index, item in enumerate(images, 1):
        st.image(base64.b64decode(item["data"], validate=True), caption=f"Shared crop photo {index}", width="stretch")


def _farmer(service):
    st.subheader("Request human review")
    cases = service.db.list_investigations(service.actor)
    recipients = service.recipients()
    if not cases:
        st.info("Complete and save an investigation first.")
    elif not recipients:
        st.info("No other approved reviewer is configured. No request has been sent.")
    else:
        ids = [case["id"] for case in cases if case.get("report")]
        if ids:
            preferred = st.session_state.get("selected_investigation_id")
            case_id = st.selectbox("Investigation", ids, index=ids.index(preferred) if preferred in ids else 0)
            recipient = st.selectbox("Approved reviewer", recipients)
            include = st.checkbox("Include the original sample crop photos", key=f"share_photos_{case_id}")
            try:
                snapshot, photos = service.preview(case_id, include_photos=include)
            except ReviewInputError as error:
                st.warning(str(error))
            else:
                with st.expander("Preview exactly what will be shared", expanded=False):
                    st.json(snapshot)
                    _photos(photos)
                st.caption("The assigned account receives a snapshot of the report, evidence, sample symptom/context fields and any selected photos. Raw profile, contact details, private field details and raw follow-up context are excluded. Check the preview for any personal information. No email or external notification is sent.")
                key = f"review_consent_{case_id}_{recipient}_{include}"
                consent = st.checkbox("I have checked the preview and consent to this sample-data sharing with the selected reviewer.", key=key)
                if st.button("Request expert review", disabled=not consent, key=f"request_{key}", type="primary"):
                    row = service.request(case_id, recipient, consent=consent, include_photos=include)
                    st.success(f"Review request {row['id']}: {STATUSES[row['status']]}. No automatic diagnosis or notification.")
    st.subheader("My review requests")
    rows = service.list_mine()
    if not rows:
        st.info("No review requests yet.")
    for index, row in enumerate(rows):
        with st.container(border=True, key=f"glass_panel_review_{index}"):
            st.write(f"**{row['investigation_id']}** · {row['crop'].replace('_', ' ').title()}")
            st.caption(f"Request {row['id']} • Assigned to {row['reviewer_email']}")
            _status(row)
            if row["status"] in {"pending", "under_review"}:
                st.caption("Withdrawing removes reviewer access within the app; previously viewed or copied information cannot be recalled.")
                if st.button("Withdraw request", key=f"withdraw_{row['id']}"):
                    service.withdraw(row["id"])
                    st.rerun()


def _reviewer(service):
    st.subheader("Assigned review queue")
    st.caption("Only cases explicitly shared with this approved account appear here. Review status is not proof of professional qualification.")
    rows = service.list_assigned()
    if not rows:
        st.info("No assigned reviews.")
        return
    filter_status = st.selectbox("Filter review status", ["All", *[STATUSES[s] for s in ("pending","under_review","reviewed")]])
    rows = [row for row in rows if filter_status == "All" or STATUSES[row["status"]] == filter_status]
    if not rows:
        st.info("No matching assigned reviews.")
        return
    lookup = {row["id"]: row for row in rows}
    selected = st.selectbox("Review request", list(lookup),
                            format_func=lambda key: f"{lookup[key]['investigation_id']} — {STATUSES[lookup[key]['status']]}")
    row = service.get_assigned(selected)
    _status(row)
    snapshot = row["snapshot"]
    st.subheader("Shared investigation")
    st.write(f"**Case:** {snapshot['investigation_id']}")
    st.write(f"**Crop:** {snapshot['crop'].replace('_', ' ').title()}")
    with st.expander("Farmer-provided sample context", expanded=True):
        st.json({k: v for k, v in snapshot.items() if k != "ai_report"})
    if row["photos"]:
        with st.expander("Consented sample crop photos"):
            _photos(row["photos"])
    st.subheader("AI-generated report (unconfirmed)")
    render_investigation_report(InvestigationReport.model_validate(snapshot["ai_report"]))
    if row["status"] == "pending":
        if st.button("Begin human review", type="primary"):
            service.start(selected)
            st.rerun()
    if row["status"] == "under_review":
        with st.form(f"submit_review_{selected}"):
            outcome = st.selectbox("Evidence assessment", list(OUTCOMES), format_func=OUTCOMES.get)
            feedback = st.text_area("Human findings, evidence limitations and suggested next observations", max_chars=6000)
            attest = st.checkbox("I personally reviewed the shared evidence and wrote this feedback. I acknowledge the limitations of remote sample review.")
            submit = st.form_submit_button("Submit human review", type="primary")
        if submit:
            service.submit(selected, outcome, feedback, attest=attest)
            st.success("Human feedback saved separately from the AI investigation.")
            st.rerun()


def render():
    render_page_header("Expert Review", "Share a saved report with an approved reviewer and track human feedback.",
                       eyebrow="Human oversight")
    database = st.session_state["database"]
    if not review_available(database):
        st.info("Expert review is not enabled for this deployment. AI reports remain unconfirmed.")
        return
    try:
        service = ExpertReviewService(database, st.session_state["auth_user"])
        if service.reviewer:
            farmer, reviewer = st.tabs(["My requests", "Reviewer workspace"])
            # Tabs can execute both bodies in Streamlit; restrict reviewer
            # methods server-side as well, not merely by hiding navigation.
            with farmer:
                _farmer(service)
            with reviewer:
                _reviewer(service)
        else:
            _farmer(service)
    except (ReviewInputError, DatabaseAccessError) as error:
        st.warning(str(error))
    except DatabaseUnavailableError:
        st.error("Expert review storage is unavailable. Existing investigations have not been changed.")


render()
