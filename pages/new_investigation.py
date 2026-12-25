import streamlit as st
import sqlite3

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
    GemmaClient,
    MalformedModelOutputError,
    ModelConnectionError,
    ModelInferenceError,
)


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


def _render_follow_up(
    *,
    database: Database,
    farmer_id: str,
) -> None:
    pending = st.session_state.get("pending_follow_up")
    if not pending:
        return

    questions = pending["questions"]
    index = pending["question_index"]
    if index >= len(questions):
        return

    st.subheader("A quick follow-up")
    st.write(questions[index])
    with st.form("investigation_follow_up"):
        answer = st.text_area(
            "Your answer",
            placeholder="Type your answer, or choose I don't know.",
        )
        unknown = st.checkbox("I don't know")
        submitted = st.form_submit_button("Continue", width="stretch")

    if not submitted:
        return

    answer_text = "I don't know" if unknown else answer.strip()
    if not answer_text:
        st.error("Enter an answer or choose I don't know.")
        return

    prior = pending["investigation"]
    next_context = (
        f"{prior.additional_context}\n"
        f"Follow-up answer: {answer_text}"
    ).strip()
    investigation = _input_from_state(
        crop=prior.crop,
        problem_description=prior.problem_description,
        symptom_progression=prior.symptom_progression,
        affected_parts=prior.affected_parts,
        fertilizer_history=prior.fertilizer_history,
        irrigation_information=prior.irrigation_information,
        additional_context=next_context,
        language=prior.language,
        image_bytes=prior.image_bytes,
        image_names=prior.image_names,
    )

    try:
        with st.spinner("Updating the investigation..."):
            report = run_investigation(
                investigation,
                client=GemmaClient(timeout_seconds=120),
            )
        if report.follow_up_questions and report.missing_information:
            pending["investigation"] = investigation
            pending["questions"] = report.follow_up_questions
            pending["question_index"] = 0
            st.session_state["pending_follow_up"] = pending
            st.rerun()

        saved = _save_investigation(
            database=database,
            farmer_id=farmer_id,
            field_id=pending["field_id"],
            investigation=investigation,
            report=report,
            image_records=pending["image_records"],
        )
        st.session_state.pop("pending_follow_up", None)
        st.success(
            f"Investigation {saved['id']} completed and saved."
        )
        st.page_link(
            "pages/investigation_results.py",
            label="View investigation report",
            icon=":material/analytics:",
        )
    except (InvestigationInputError, InvestigationValidationError,
            ModelConnectionError, ModelInferenceError,
            MalformedModelOutputError, RetrievalError) as error:
        st.error(str(error))


def render() -> None:
    render_page_header(
        "New Investigation",
        "Submit crop images and farmer context for a Gemma 4 12B "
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

    _render_follow_up(database=database, farmer_id=farmer_id)
    if st.session_state.get("pending_follow_up"):
        return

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

        submitted = st.form_submit_button(
            "Submit investigation",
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

            with st.spinner("Running Gemma 4 12B investigation..."):
                report = run_investigation(
                    investigation,
                    client=GemmaClient(timeout_seconds=120),
                )

            image_records = [
                (
                    item.name,
                    getattr(item, "type", "image/jpeg"),
                    item.getvalue(),
                )
                for item in selected_uploads
            ]
            if report.follow_up_questions and report.missing_information:
                st.session_state["pending_follow_up"] = {
                    "investigation": investigation,
                    "questions": report.follow_up_questions,
                    "question_index": 0,
                    "field_id": field["id"],
                    "image_records": image_records,
                }
                st.rerun()

            saved = _save_investigation(
                database=database,
                farmer_id=farmer_id,
                field_id=field["id"],
                investigation=investigation,
                report=report,
                image_records=image_records,
            )

            st.success(
                f"Investigation {saved['id']} completed and validated."
            )
            st.info("This report is an unconfirmed investigation.")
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

        except InvestigationInputError as error:
            st.error(str(error))
        except ModelConnectionError:
            st.error(
                "Could not connect to the local Ollama server. "
                "Start Ollama and confirm gemma4:12b is available."
            )
        except ModelInferenceError:
            st.error(
                "Gemma 4 12B could not complete the investigation. "
                "Please try again."
            )
        except MalformedModelOutputError:
            st.error(
                "Gemma returned invalid or schema-incompatible JSON. "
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
