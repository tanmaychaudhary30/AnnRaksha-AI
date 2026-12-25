# English and Hindi voice assistance

Select **Investigation language / जाँच की भाषा** before filling in the form.
The main intake, follow-up and report labels use the selected language; the
rest of the interface and technical/source details remain English. Model
output is requested in the selected language, but translation quality and
Hindi search/category coverage are not guaranteed.

## Record and review (hosted Gemini only)

1. In the farmer description or pending follow-up, record a short non-sensitive
   sample of speech (maximum 60 seconds at the widget's 16 kHz sample rate).
2. Explicitly check the voice consent box and select **Transcribe recording**.
   The WAV alone and a language-specific transcription prompt are sent to the
   same configured hosted Gemini model. No images or farmer profile are sent
   by the transcription request. One provider request consumes existing quota.
3. Check the text appended to the existing input; correct any mistakes.
   Transcribing does not initiate an investigation, use a follow-up round, or
   save a case. Submit the checked text separately as before.
4. If microphone permission, provider availability, quota, silence, length, or
   response validation is a problem, use the text box instead.

Raw microphone audio is transient in Streamlit and is not written to the
case database by AnnRaksha. Google receives the audio on explicit consent;
free-tier processing and retention policies still apply. Do not use personal
or sensitive recordings. The consent control resets after transcription.
Typed input remains the fallback on local Ollama; device keyboard dictation
may be available without changing the AnnRaksha backend. No separate audio AI
account, secret, package, or paid service is required.

## Listen

The follow-up question and investigation summary include Listen/Stop controls.
The browser selects an installed local English/Hindi voice; there is no remote
voice fallback, speech upload, or additional model request. A matching voice
must be installed and available in the browser. If no local voice is exposed,
the written text remains available. Playback is opt-in, reads qualitative
unconfirmed findings, and begins and ends with the uncertainty/safety warnings.

## Testing and limitations

- Python: `python -B -m unittest discover -s tests -v`
- Optional JS simulation: `node tests/speech_player_test.cjs`
- Live: select Hindi, record "पत्ते दो दिन से पीले हो रहे हैं", consent and
  transcribe, verify the draft (including existing text), edit it, and verify
  that only actual case submission starts investigation. Repeat in English.
- Test follow-up recording and Listen/Stop; test missing permission, missing
  local Hindi voice, failure/retry, no voice consent, and typed fallback.
- Live microphone, actual model transcription, and actual device audio output
  require a browser and the approved hosted account for verification.
  The tests use simulated responses and browser APIs, not speech accuracy
  measurement or a confirmed agricultural diagnosis.

Official references: [Streamlit microphone widget](https://docs.streamlit.io/develop/api-reference/widgets/st.audio_input),
[Gemini model audio support](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite),
[MDN device voice availability](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesisVoice/localService).
