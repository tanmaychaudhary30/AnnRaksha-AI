"""Voice controls. Rendered strings are data, never executable code."""
import json
from pathlib import Path

from services.voice import append_transcript, transcribe_recording
from tools.model_client import ModelClientError, create_model_client


def tr(language: str, en: str, hi: str) -> str:
    return hi if language == "hi" else en


def prepare_voice_text(key: str, language: str) -> None:
    """Apply a transcript before its text widget is instantiated on rerun."""
    import streamlit as st
    if (text := st.session_state.pop(key + "_voice_update", None)) is not None:
        st.session_state[key] = text
        st.session_state[key + "_voice_consent"] = False
        st.success(tr(language, "Transcript added. Check and edit it before submitting.",
                      "बोले गए शब्द जोड़ दिए गए हैं। भेजने से पहले जाँचें और सुधारें।"))


def voice_form_controls(key: str, language: str):
    """Must be inside the existing case form, so unsent typed text is retained."""
    import streamlit as st
    st.caption(tr(language,
        "Optional voice input • record up to 60 seconds. Your sample audio goes to Google only if you consent and select Transcribe. Do not record personal information; free-tier inputs may be used to improve services. Audio is not saved to case history.",
        "वैकल्पिक बोलकर लिखें • 60 सेकंड तक रिकॉर्ड करें। सहमति देकर 'लिखें' दबाने पर ही नमूना ऑडियो Google को भेजा जाएगा। निजी जानकारी रिकॉर्ड न करें; मुफ़्त सेवा में जानकारी सेवाएँ सुधारने में उपयोग हो सकती है। ऑडियो केस इतिहास में नहीं रखा जाता।"))
    recording = st.audio_input(tr(language, "Record sample speech", "नमूना आवाज़ रिकॉर्ड करें"),
                               sample_rate=16000, key=key + "_audio")
    consent = st.checkbox(tr(language, "I agree to send this sample recording to Google for transcription.",
                            "मैं लिखने के लिए यह नमूना रिकॉर्डिंग Google को भेजने की सहमति देता/देती हूँ।"),
                          key=key + "_voice_consent")
    transcribe = st.form_submit_button(tr(language, "Transcribe recording", "रिकॉर्डिंग को लिखें"),
                                       width="stretch")
    return recording, consent, transcribe


def handle_transcription(recording, consent: bool, *, key: str,
                         current_text: str, language: str) -> None:
    import streamlit as st
    # Do not construct a cloud client or call the provider without consent.
    if consent is not True or recording is None:
        st.warning(tr(language, "Record speech and grant voice consent first.",
                      "पहले आवाज़ रिकॉर्ड करें और सहमति दें।"))
        return
    try:
        with st.spinner(tr(language, "Transcribing sample recording…", "रिकॉर्डिंग लिखी जा रही है…")):
            transcript = transcribe_recording(recording.getvalue(), language,
                                               consent=consent, client=create_model_client())
    except ModelClientError:
        st.warning(tr(language, "Voice transcription failed. Your text is unchanged. Use typing or try a shorter recording.",
                      "आवाज़ लिखी नहीं जा सकी। आपका लिखा पाठ सुरक्षित है। टाइप करें या छोटी रिकॉर्डिंग आज़माएँ।"))
        return
    st.session_state[key + "_voice_update"] = append_transcript(current_text, transcript)
    st.rerun()


def speech_html(text: str, language: str) -> str:
    """Encode untrusted report/question text safely in a JSON script element."""
    payload = json.dumps({"text": text, "language": "hi-IN" if language == "hi" else "en-IN"},
                         ensure_ascii=True)
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    template = (Path(__file__).resolve().parent / "speech_player.html").read_text(encoding="utf-8")
    return template.replace("__VOICE_PAYLOAD__", payload)


def render_speech(text: str, language: str) -> None:
    import streamlit as st
    if text.strip():
        st.components.v1.html(speech_html(text, language), height=142, scrolling=True)


def report_readout(report, language: str) -> str:
    """Read the bounded summary, never the full retrieved corpus or instructions."""
    strength = {"weak": "कमज़ोर", "moderate": "मध्यम", "strong": "मज़बूत"}
    lines = [tr(language,
                 "Investigation is inconclusive. No confirmed diagnosis. Expert review is required.",
                 "जाँच का निष्कर्ष निश्चित नहीं है। रोग की पुष्टि नहीं हुई है। विशेषज्ञ से समीक्षा ज़रूरी है।")]
    lines.append(tr(language, "Reported and visible observations:", "बताए गए और दिखाई देने वाले लक्षण:"))
    lines.extend(item.symptom[:250] for item in report.observations[:8])
    lines.append(tr(language, "Unconfirmed possible causes:", "अपुष्ट संभावित कारण:"))
    for cause in report.possible_causes[:3]:
        evidence = strength.get(cause.evidence_strength, cause.evidence_strength) if language == "hi" else cause.evidence_strength
        lines.append(tr(language, f"{cause.cause[:200]}. Evidence strength: {evidence}.",
                        f"{cause.cause[:200]}। प्रमाण की मज़बूती: {evidence}।"))
    lines.append(tr(language, "Missing information:", "अभी आवश्यक जानकारी:"))
    lines.extend(item[:250] for item in report.missing_information[:5])
    lines.append(tr(language, "Do not use this report as permission to apply treatment.",
                    "इस रिपोर्ट को उपचार करने की अनुमति न समझें।"))
    return "\n".join(lines)
