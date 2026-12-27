import streamlit as st
import sqlite3
import logging
from dataclasses import replace
from uuid import uuid4

from components.layout import render_page_header, render_status_chip
from components.voice import (tr, prepare_voice_text, voice_form_controls,
                              handle_transcription, render_speech)
from components.weather import render_town_search, select_weather_location
from components.soil import render_soil_inputs
from tools.soil import parse_soil_input, SoilInputError
from services.crop_catalog import CROP_LABELS
from services.database import Database, DatabaseAccessError, DatabaseUnavailableError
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
    weather_location=None,
    soil=None,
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
        weather_location=weather_location,
        soil=soil,
    )


def _save_investigation(
    *,
    database: Database,
    farmer_id: str,
    field_id: str,
    investigation: InvestigationInput,
    report,
    image_records: list[tuple[str, str, bytes]],
    request_id: str,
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
        request_id=request_id,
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
    pending.setdefault("save_request_id", uuid4().hex)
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
            request_id=pending["save_request_id"],
        )
    except (sqlite3.Error, DatabaseAccessError, DatabaseUnavailableError):
        st.error("The report could not be saved. Use Retry save to try again.")
        st.session_state["pending_follow_up"] = pending
        if not retrying:
            st.rerun()
        return

    st.session_state.pop("pending_follow_up", None)
    st.session_state.pop(f"intake_{farmer_id}_weather_results", None)
    st.session_state[f"intake_{farmer_id}_soil_generation"] = uuid4().hex
    st.session_state["selected_investigation_id"] = saved["id"]
    st.success(f"Investigation {saved['id']} completed and saved.")
    st.info("This report is unconfirmed. Missing information and expert review "
            "requirements are preserved.")
    st.page_link(
        "views/investigation_results.py",
        label="View investigation report",
        icon=":material/analytics:",
    )
    st.page_link(
        "views/case_history.py",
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
    language = pending["investigation"].language
    answer_key = f"{form_key}_answer"
    voice_enabled = (model_backend() == "gemini" and pending.get("model_backend") == "gemini")
    st.subheader(tr(language, "A quick follow-up", "एक छोटा सवाल"))
    st.caption(tr(language, f"Question {round_number} of up to {MAX_FOLLOW_UP_ROUNDS}",
                  f"सवाल {round_number} (अधिकतम {MAX_FOLLOW_UP_ROUNDS})"))
    st.write(question)
    render_speech(question, language)
    if not voice_enabled:
        st.caption(tr(language, "Type an answer or use device keyboard dictation.", "जवाब लिखें या डिवाइस की बोलकर लिखने की सुविधा इस्तेमाल करें।"))
    prepare_voice_text(answer_key, language)
    transcribe = False
    with st.form(form_key, enter_to_submit=False):
        answer = st.text_area(
            tr(language, "Your answer", "आपका जवाब"),
            placeholder=tr(language, "Type your answer, or choose I don't know.",
                           "अपना जवाब लिखें, या 'मुझे नहीं पता' चुनें।"),
            key=answer_key,
        )
        if voice_enabled:
            recording, voice_consent, transcribe = voice_form_controls(answer_key, language)
        unknown = st.checkbox(tr(language, "I don't know", "मुझे नहीं पता"), key=f"{form_key}_unknown")
        submitted = st.form_submit_button(tr(language, "Continue", "आगे बढ़ें"), type="primary", width="stretch")
        finalize = st.form_submit_button(
            tr(language, "Finalize investigation", "जाँच पूरी करें"), type="secondary", width="stretch"
        )
        st.caption(tr(language, "Finalize saves the latest validated report without submitting "
                   "an answer typed for this question.", "जाँच पूरी करने पर वर्तमान रिपोर्ट सहेजी जाएगी; इस सवाल का जवाब नहीं भेजा जाएगा।"))
    if transcribe:
        handle_transcription(recording, voice_consent, key=answer_key,
                             current_text=answer, language=language)
        return

    if finalize:
        _finish_pending(database=database, farmer_id=farmer_id, pending=pending)
        return
    if not submitted:
        return

    answer_text = "I don't know" if unknown else answer.strip()
    if not answer_text:
        st.error(tr(language, "Enter an answer or choose I don't know.",
                    "जवाब लिखें या 'मुझे नहीं पता' चुनें।"))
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
            "views/fields.py",
            label="Create crop/field record",
            icon=":material/agriculture:",
        )
        return

    if st.session_state.get("pending_follow_up"):
        _render_follow_up(database=database, farmer_id=farmer_id)
        return

    hosted = model_backend() == "gemini"
    # Choose the language before entering the form; canonical stored keys stay English.
    language = st.selectbox(
        "Investigation language / जाँच की भाषा",
        options=["en", "hi"], format_func=lambda value: "English" if value == "en" else "हिंदी",
        key=f"intake_{farmer_id}_language",
    )
    st.caption(tr(language, "Choose your language before filling the form.", "फॉर्म भरने से पहले भाषा चुनें।"))
    prefix = f"intake_{farmer_id}"
    render_town_search(prefix, language)
    problem_key = prefix + "_problem"
    prepare_voice_text(problem_key, language)
    transcribe = False
    if not hosted:
        st.caption(tr(language, "Type your description or use your device's keyboard dictation. In-app transcription is only available with hosted Gemini.",
                      "अपना विवरण लिखें या डिवाइस की बोलकर लिखने की सुविधा का उपयोग करें। ऐप में रिकॉर्डिंग से लिखना केवल hosted Gemini पर उपलब्ध है।"))
    with st.form("new_investigation_form", clear_on_submit=False, enter_to_submit=False):
        with st.container(border=True, key="glass_panel_crop_images"):
            st.subheader(tr(language, "1. Crop & Images", "1. फसल और तस्वीरें"))
            field = st.selectbox(
                tr(language, "Crop / field", "फसल / खेत"),
                options=fields, key=prefix + "_field",
                format_func=lambda item: (
                    f"{item['name']} — {CROP_LABELS[item['crop']]}"
                ),
            )
            weather_location = select_weather_location(prefix, language)
            camera_image = st.camera_input(tr(language, "Take a crop photo", "फसल की तस्वीर लें"), key=prefix + "_camera")
            uploaded_images = st.file_uploader(
                tr(language, "Crop images", "फसल की तस्वीरें"),
                key=prefix + "_images",
                type=["jpg", "jpeg", "png"],
                accept_multiple_files=True,
                help="Upload clear images. Use the × control to remove a selected image.",
            )
            st.caption("JPEG or PNG • multiple images supported • remove with ×")

        with st.container(border=True, key="glass_panel_farmer_observations"):
            st.subheader(tr(language, "2. Farmer Observations", "2. किसान की जानकारी"))
            problem_description = st.text_area(
                tr(language, "Farmer problem description", "फसल की समस्या का विवरण"),
                key=problem_key,
                placeholder=tr(language, "Describe the visible symptoms and the farmer's concern.", "दिखाई देने वाले लक्षण और समस्या बताएँ।"),
                height=120,
            )
            if hosted:
                recording, voice_consent, transcribe = voice_form_controls(problem_key, language)
            symptom_progression = st.text_area(
                tr(language, "Symptom progression", "लक्षणों में बदलाव"),
                key=prefix + "_progression",
                placeholder=tr(language, "When symptoms started and how they changed.", "लक्षण कब शुरू हुए और कैसे बदले।"),
                height=90,
            )
            affected_parts = st.multiselect(
                tr(language, "Affected plant parts", "पौधे के प्रभावित भाग"),
                key=prefix + "_parts",
                format_func=lambda part: part if language != "hi" else {
                    "Leaves": "पत्तियाँ", "Stem": "तना", "Roots": "जड़ें",
                    "Flowers": "फूल", "Fruit / pods": "फल / फलियाँ", "Whole plant": "पूरा पौधा",
                }[part],
                options=[
                    "Leaves",
                    "Stem",
                    "Roots",
                    "Flowers",
                    "Fruit / pods",
                    "Whole plant",
                ],
            )

        with st.container(border=True, key="glass_panel_field_management"):
            st.subheader(tr(language, "3. Field Management", "3. खेत की देखभाल"))
            fertilizer_history = st.text_area(
                tr(language, "Fertilizer history", "खाद का विवरण"),
                key=prefix + "_fertilizer",
                placeholder=tr(language, "Type, amount, timing and recent application details.", "खाद का प्रकार, मात्रा और कब डाली।"),
                height=90,
            )
            irrigation_information = st.text_area(
                tr(language, "Irrigation information", "सिंचाई की जानकारी"),
                key=prefix + "_irrigation",
                placeholder=tr(language, "Frequency, recent rainfall, waterlogging or drought.", "सिंचाई कितनी बार, हाल की बारिश, जलभराव या सूखा।"),
                height=90,
            )
            additional_context = st.text_area(
                tr(language, "Additional relevant context", "अन्य जानकारी"),
                key=prefix + "_context",
                placeholder=tr(language, "Weather, recent field changes or anything else relevant.", "मौसम, खेत में हाल के बदलाव या अन्य जानकारी।"),
                height=90,
            )

        soil_key = prefix + "_" + st.session_state.get(prefix + "_soil_generation", "initial")
        raw_soil = render_soil_inputs(soil_key, language)
        consent = True
        if hosted:
            st.warning(tr(language, "Cloud demo: use non-sensitive sample photos and descriptions only. Google receives the supplied images, crop and optional soil/weather context, and retrieved passages; free-tier inputs may be used to improve its services.",
                "क्लाउड डेमो: केवल गैर-निजी नमूने इस्तेमाल करें। Google को तस्वीरें, फसल व वैकल्पिक मिट्टी/मौसम की जानकारी और संदर्भ भेजे जाते हैं; मुफ़्त सेवा में यह जानकारी सेवाएँ सुधारने में उपयोग हो सकती है।"))
            consent = st.checkbox(tr(language, "I agree to send this sample case to the hosted AI service.",
                "मैं यह नमूना केस होस्टेड AI को भेजने की सहमति देता/देती हूँ।"), key=prefix + "_consent")
        submitted = st.form_submit_button(
            tr(language, "Submit investigation", "जाँच शुरू करें"),
            type="primary",
            width="stretch",
        )
    if transcribe:
        handle_transcription(recording, voice_consent, key=problem_key,
                             current_text=problem_description, language=language)
        return

    preview_images = []
    if camera_image is not None:
        preview_images.append(camera_image)
    preview_images.extend(uploaded_images or [])
    from services.public_beta import public_beta_enabled
    if public_beta_enabled() and (len(preview_images) > 3 or sum(item.size for item in preview_images) > 2 * 1024 * 1024):
        st.warning("Public beta accepts at most three sample photos totaling 2 MiB.")
        return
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
            if database.backend == "postgres" and sum(map(len, image_bytes)) > 10 * 1024 * 1024:
                raise InvestigationInputError("Cloud cases support up to 10 MiB total image data. Use smaller sample photos.")
            if public_beta_enabled() and (len(image_bytes) > 3 or sum(map(len, image_bytes)) > 2 * 1024 * 1024):
                raise InvestigationInputError("Public beta accepts at most three sample photos totaling 2 MiB.")
            soil = parse_soil_input(raw_soil)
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
                weather_location=weather_location,
                soil=soil,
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

        except SoilInputError as error:
            st.error(tr(language, f"Soil information: {error}", f"मिट्टी की जानकारी जाँचें: {error}"))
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
        except (sqlite3.Error, DatabaseAccessError, DatabaseUnavailableError):
            st.error(
                "The investigation could not be saved to the configured database. "
                "Your input remains on screen."
            )


render()
