import streamlit as st
import sqlite3
import logging
from dataclasses import replace
from uuid import uuid4

from components.layout import render_page_header, render_status_chip
from services.crop_catalog import CROP_LABELS
from services.database import Database, DatabaseAccessError
from services.investigation import (
    InvestigationInput,
    InvestigationInputError,
    InvestigationValidationError,
    RetrievalError,
    prepare_uploaded_images,
    run_investigation,
)
from tools.model_client import (
    create_model_client,
    model_backend,
    model_label,
    MalformedModelOutputError,
    ModelConnectionError,
    ModelTimeoutError,
    ModelConfigurationError,
    ModelInferenceError,
)

# Attach one console handler across Streamlit reruns, without logging farmer data.
model_logger = logging.getLogger("tools.model_client")
if not model_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    model_logger.addHandler(handler)
model_logger.setLevel(logging.INFO)
model_logger.propagate = False

MAX_FOLLOW_UP_ROUNDS = 3


def _render_image_previews(uploaded_images: list) -> None:
    if not uploaded_images:
        return

    st.subheader("Image previews")
    columns = st.columns(min(3, len(uploaded_images)))
    for index, uploaded_image in enumerate(uploaded_images):
        with columns[index % len(columns)]:
            st.image(
                uploaded_image,
                caption=uploaded_image.name,
                width="stretch",
            )


def _input_from_state(
    *,
    crop,
    problem_description,
    symptom_progression,
    affected_parts,
    fertilizer_history,
    irrigation_information,
    additional_context,
    language,
    image_bytes,
    image_names,
) -> InvestigationInput:
    return InvestigationInput(
        crop=crop,
        language=language,
        problem_description=problem_description,
        symptom_progression=symptom_progression,
        affected_parts=tuple(affected_parts),
        fertilizer_history=fertilizer_history,
        irrigation_information=irrigation_information,
        additional_context=additional_context,
        image_bytes=image_bytes,
        image_names=image_names,
    )


def _save_investigation(
    *,
    database: Database,
    farmer_id: str,
    field_id: str,
    investigation: InvestigationInput,
    report,
    image_records: list[tuple[str, str, bytes]],
) -> dict:
    return database.create_investigation(
        farmer_id=farmer_id,
        field_id=field_id,
        crop=investigation.crop,
        problem_description=investigation.problem_description,
        symptom_progression=investigation.symptom_progression,
        affected_parts=investigation.affected_parts,
        fertilizer_history=investigation.fertilizer_history,
        irrigation_information=investigation.irrigation_information,
        additional_context=investigation.additional_context,
        language=investigation.language,
        report=report,
        image_records=image_records,
    )


def _should_continue(pending: dict) -> bool:
    report = pending["report"]
    return (
        not pending.get("finalize_requested", False)
        and pending["rounds"] < MAX_FOLLOW_UP_ROUNDS
        and bool(report.missing_information)
        and bool(report.follow_up_questions)
    )


def _finish_pending(*, database: Database, farmer_id: str, pending: dict) -> None:
    # Keep the validated report and its matching inputs together until saved.
    # A database failure must not require another Gemma request.
    retrying = pending.get("finalize_requested", False)
    pending["finalize_requested"] = True
    report = pending["report"]
    if report.missing_information or report.follow_up_questions:
        report = report.model_copy(update={"expert_review_required": True})
    try:
        saved = _save_investigation(
            database=database,
            farmer_id=farmer_id,
            field_id=pending["field_id"],
            investigation=pending["investigation"],
            report=report,
            image_records=pending["image_records"],
        )
    except (sqlite3.Error, DatabaseAccessError):
        st.error("The report could not be saved. Use Retry save to try again.")
        st.session_state["pending_follow_up"] = pending
        if not retrying:
            st.rerun()
        return

    st.session_state.pop("pending_follow_up", None)
    st.session_state["selected_investigation_id"] = saved["id"]
    st.success(f"Investigation {saved['id']} completed and saved.")
    st.info("This report is unconfirmed. Missing information and expert review "
            "requirements are preserved.")
    st.page_link(
        "pages/investigation_results.py",
        label="View investigation report",
        icon=":material/analytics:",
    )
    st.page_link(
        "pages/case_history.py",
        label="View case history",
        icon=":material/history:",
    )


def _render_follow_up(
    *,
    database: Database,
    farmer_id: str,
) -> None:
    pending = st.session_state.get("pending_follow_up")
    if not pending:
        return

    # Older in-flight sessions do not contain a report that can safely be saved.
    if "report" not in pending or pending.get("farmer_id") != farmer_id:
        st.warning("This investigation cannot be resumed safely. Restart it.")
        if st.button("Restart investigation"):
            st.session_state.pop("pending_follow_up", None)
            st.rerun()
        return

    if not _should_continue(pending):
        st.warning("The validated report is ready to save. No additional model call is needed.")
        if st.button("Retry save", width="stretch"):
            _finish_pending(database=database, farmer_id=farmer_id, pending=pending)
        return

    question = pending["report"].follow_up_questions[0]
    round_number = pending["rounds"] + 1
    form_key = f"investigation_follow_up_{pending['id']}_{round_number}"
    st.subheader("A quick follow-up")
    st.caption(f"Question {round_number} of up to {MAX_FOLLOW_UP_ROUNDS}")
    st.write(question)
    with st.form(form_key):
        answer = st.text_area(
            "Your answer",
            placeholder="Type your answer, or choose I don't know.",
            key=f"{form_key}_answer",
        )
        unknown = st.checkbox("I don't know", key=f"{form_key}_unknown")
        submitted = st.form_submit_button("Continue", type="primary", width="stretch")
        finalize = st.form_submit_button(
            "Finalize investigation", type="secondary", width="stretch"
        )
        st.caption("Finalize saves the latest validated report without submitting "
                   "an answer typed for this question.")

    if finalize:
        _finish_pending(database=database, farmer_id=farmer_id, pending=pending)
        return
    if not submitted:
        return

    answer_text = "I don't know" if unknown else answer.strip()
    if not answer_text:
        st.error("Enter an answer or choose I don't know.")
        return

    if pending.get("model_backend", "ollama") != model_backend():
        st.error("The AI backend changed during this case. Finalize the existing report instead.")
        return
    prior = pending["investigation"]
    next_context = (
        f"{prior.additional_context}\n"
        f"Follow-up question: {question}\n"
        f"Follow-up answer: {answer_text}"
    ).strip()
    investigation = replace(prior, additional_context=next_context)

    try:
        with st.spinner("Updating the investigation..."):
            report = run_investigation(
                investigation,
                client=create_model_client(),
                prior_report=pending["report"],
            )
    except (InvestigationInputError, InvestigationValidationError,
            ModelConnectionError, ModelInferenceError, ModelTimeoutError,
            ModelConfigurationError, MalformedModelOutputError,
            RetrievalError) as error:
        st.error(str(error))
        return

    # A failed model response never overwrites the last validated report or
    # consumes a follow-up round.
    pending.update(
        investigation=investigation,
        report=report,
        rounds=round_number,
    )
    st.session_state["pending_follow_up"] = pending
    if _should_continue(pending):
        st.rerun()
        return

    _finish_pending(database=database, farmer_id=farmer_id, pending=pending)


def render() -> None:
    render_page_header(
        "New Investigation",
        f"Submit crop images and farmer context for {model_label()}: "
        "investigation. Results remain unconfirmed and require expert review.",
        eyebrow="Farmer case intake",
    )

    database: Database = st.session_state["database"]
    farmer_id = st.session_state["farmer_id"]
    fields = database.list_fields(farmer_id)
    if not fields:
        st.info("Create a crop/field record before starting an investigation.")
        st.page_link(
            "pages/fields.py",
            label="Create crop/field record",
            icon=":material/agriculture:",
        )
        return

    if st.session_state.get("pending_follow_up"):
        _render_follow_up(database=database, farmer_id=farmer_id)
        return

    hosted = model_backend() == "gemini"
    with st.form("new_investigation_form", clear_on_submit=False):
        with st.container(border=True):
            st.subheader("1. Crop & Images")
            field = st.selectbox(
                "Crop / field",
                options=fields,
                format_func=lambda item: (
                    f"{item['name']} — {CROP_LABELS[item['crop']]}"
                ),
            )
            language = st.selectbox(
                "Response language",
                options=["en", "hi"],
                format_func=lambda value: "English" if value == "en" else "Hindi",
            )
            camera_image = st.camera_input("Take a crop photo")
            uploaded_images = st.file_uploader(
                "Crop images",
                type=["jpg", "jpeg", "png"],
                accept_multiple_files=True,
                help="Upload clear images. Use the × control to remove a selected image.",
            )
            st.caption("JPEG or PNG • multiple images supported • remove with ×")

        with st.container(border=True):
            st.subheader("2. Farmer Observations")
            problem_description = st.text_area(
                "Farmer problem description",
                placeholder="Describe the visible symptoms and the farmer's concern.",
                height=120,
            )
            symptom_progression = st.text_area(
                "Symptom progression",
                placeholder="When symptoms started and how they changed.",
                height=90,
            )
            affected_parts = st.multiselect(
                "Affected plant parts",
                options=[
                    "Leaves",
                    "Stem",
                    "Roots",
                    "Flowers",
                    "Fruit / pods",
                    "Whole plant",
                ],
            )

        with st.container(border=True):
            st.subheader("3. Field Management")
            fertilizer_history = st.text_area(
                "Fertilizer history",
                placeholder="Type, amount, timing and recent application details.",
                height=90,
            )
            irrigation_information = st.text_area(
                "Irrigation information",
                placeholder="Frequency, recent rainfall, waterlogging or drought.",
                height=90,
            )
            additional_context = st.text_area(
                "Additional relevant context",
                placeholder="Weather, recent field changes or anything else relevant.",
                height=90,
            )

        consent = True
        if hosted:
            st.warning("Cloud demo: use non-sensitive sample photos and descriptions only. Google receives the supplied images, crop context and retrieved passages; free-tier inputs may be used to improve its services.")
            consent = st.checkbox("I agree to send this sample case to the hosted AI service.")
        submitted = st.form_submit_button(
            "Submit investigation",
            type="primary",
            width="stretch",
        )

    preview_images = []
    if camera_image is not None:
        preview_images.append(camera_image)
    preview_images.extend(uploaded_images or [])
    _render_image_previews(preview_images)

    if preview_images:
        render_status_chip(
            f"{len(preview_images)} image(s) selected",
            tone="success",
        )

    if submitted:
        if not consent:
            st.error("Consent is required before sending a sample case to hosted inference.")
            return
        errors = []
        if not problem_description.strip():
            errors.append("Enter a farmer problem description.")

        if errors:
            for error in errors:
                st.error(error)
            return

        try:
            selected_uploads = list(uploaded_images or [])
            if camera_image is not None:
                selected_uploads.insert(0, camera_image)
            image_bytes = prepare_uploaded_images(selected_uploads)
            investigation = _input_from_state(
                crop=field["crop"],
                problem_description=problem_description,
                symptom_progression=symptom_progression,
                affected_parts=affected_parts,
                fertilizer_history=fertilizer_history,
                irrigation_information=irrigation_information,
                additional_context=additional_context,
                language=language,
                image_bytes=image_bytes,
                image_names=tuple(item.name for item in selected_uploads),
            )

            with st.spinner("Running crop observation and investigation agents..."):
                report = run_investigation(
                    investigation,
                    client=create_model_client(),
                )

            image_records = [
                (
                    item.name,
                    getattr(item, "type", "image/jpeg"),
                    item.getvalue(),
                )
                for item in selected_uploads
            ]
            pending = {
                "id": uuid4().hex,
                "farmer_id": farmer_id,
                "investigation": investigation,
                "report": report,
                "rounds": 0,
                "model_backend": model_backend(),
                "field_id": field["id"],
                "image_records": image_records,
            }
            st.session_state["pending_follow_up"] = pending
            if _should_continue(pending):
                st.rerun()
                return

            _finish_pending(database=database, farmer_id=farmer_id, pending=pending)

        except InvestigationInputError as error:
            st.error(str(error))
        except (ModelTimeoutError, ModelConfigurationError) as error:
            st.error(str(error))
        except ModelConnectionError:
            st.error(
                "Could not connect to the configured AI model. "
                "Check the inference service and configuration."
            )
        except ModelInferenceError as error:
            st.error(str(error))
        except MalformedModelOutputError:
            st.error(
                "The AI model returned invalid or schema-incompatible JSON. "
                "No successful case was created."
            )
        except (InvestigationValidationError, RetrievalError) as error:
            st.error(
                f"The investigation report failed validation: {error} "
                "No successful case was created."
            )
        except (sqlite3.Error, DatabaseAccessError):
            st.error(
                "The investigation could not be saved to the local database. "
                "Your input remains on screen."
            )


render()
