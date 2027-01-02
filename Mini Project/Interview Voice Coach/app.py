"""Interview Voice Coach — explicitly authorised Azure practice only."""
from pathlib import Path
import json
import streamlit as st
from config import load_settings, MISSING_MESSAGE
from speech import VOICES, check_wav, speak, transcribe_wav, speaking_stats
from coach import get_feedback

ROOT = Path(__file__).resolve().parent
QUESTIONS = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))

st.set_page_config(page_title="Interview Voice Coach", page_icon="🎙️", layout="wide")
st.title("🎙️ Interview Voice Coach")
st.caption("Practise answering real interview questions. Answer quality, not accent, matters.")
# Stop here if API configuration is absent. No offline/fake AI runs in the user app.
try:
    load_settings(require_speech=False)
except ValueError as exc:
    st.warning(str(exc))
    st.stop()

st.sidebar.info("Azure requests can incur service usage charges. Nothing is called until you choose an action.")
role = st.selectbox("Target role", list(QUESTIONS))
question = st.selectbox("Interview question", QUESTIONS[role])
st.markdown("### Your question")
st.info(question)

# Never make an API call simply because Streamlit reruns the page.
if "question_audio" not in st.session_state:
    st.session_state.question_audio = {}
if "result" not in st.session_state:
    st.session_state.result = None

voice_label = st.selectbox("Question voice", list(VOICES))
voice = VOICES[voice_label]
consent = st.checkbox("I consent to Azure processing my practice text/audio and understand charges may apply.")
if st.button("Speak question", disabled=not consent):
    try:
        settings = load_settings()
        key = (question, voice, settings.region)
        if key not in st.session_state.question_audio:
            st.session_state.question_audio[key] = speak(question, voice, settings)
    except ValueError as exc:
        st.warning(str(exc))
    except Exception:
        st.error("Speech synthesis failed. Verify your Azure Speech setup.")
# The cache is per session, not written to disk.
if consent:
    prior = next((v for k, v in st.session_state.question_audio.items()
                  if k[0] == question and k[1] == voice), None)
    if prior:
        st.audio(prior, format="audio/mpeg")

answer_mode = st.radio("How will you answer?", ["Type your answer", "Record audio"],
                       horizontal=True)
context_key = (role, question, answer_mode)
if st.session_state.get("answer_context") != context_key:
    st.session_state.answer_context = context_key
    st.session_state.result = None

if answer_mode == "Record audio":
    st.caption("Use a practice-only recording (maximum two minutes). Do not include personal information.")
    # We never access the device microphone ourselves; the user controls this widget.
    recording = st.audio_input("Record your answer", sample_rate=16000, key="interview_recording")
    if recording is not None:
        try:
            raw = recording.getvalue()
            seconds = check_wav(raw)
            st.caption(f"Validated recording: {seconds:.1f} seconds")
        except ValueError as exc:
            raw = None
            st.warning(str(exc))
    else:
        raw = None
    if st.button("Transcribe and coach", disabled=not consent or raw is None):
        try:
            settings = load_settings()
            answer, duration = transcribe_wav(raw, settings)
            stats = speaking_stats(answer, duration)
            feedback = get_feedback(question, answer, stats, settings)
            st.session_state.result = (answer, stats, feedback, "Azure AI")
        except ValueError as exc:
            st.warning(str(exc))
        except Exception:
            st.error("Speech or coaching failed. Check your Azure endpoint, model and region.")
else:
    answer = st.text_area("Your answer", max_chars=8000, height=180, key="typed_answer")
    if st.button("Get feedback", disabled=not consent):
        try:
            stats = speaking_stats(answer)
            feedback = get_feedback(question, answer, stats, load_settings(require_speech=False))
            source = "Azure AI"
            st.session_state.result = (answer, stats, feedback, source)
        except ValueError as exc:
            st.warning(str(exc))
        except Exception:
            st.error("Coaching failed. Check your Azure endpoint, model and connection.")

if not consent:
    st.warning("Enable consent before invoking Azure.")
if consent:
    try:
        load_settings(require_speech=(answer_mode == "Record audio"))
    except ValueError as exc:
        st.warning(str(exc) if str(exc) != MISSING_MESSAGE else MISSING_MESSAGE)

if st.session_state.result:
    transcript, stats, feedback, source = st.session_state.result
    st.divider()
    st.subheader("Your practice feedback")
    st.caption(source + " · Review AI feedback against your own answer; models can make mistakes.")
    a, b, c, d = st.columns(4)
    a.metric("Words", stats["words"])
    b.metric("Time", f"{stats['seconds']}s" if stats["seconds"] is not None else "Not measured")
    c.metric("Words/min", stats["words_per_minute"] if stats["words_per_minute"] is not None else "Not measured")
    d.metric("Filler expressions", stats["filler_count"])
    if stats["fillers"]:
        st.write("Detected:", ", ".join(f"{key} × {value}" for key, value in stats["fillers"].items()))
    with st.expander("Your transcript / answer"):
        st.write(transcript)
    st.metric("Practice score (out of 10)", feedback.score)
    st.markdown("### STAR check")
    columns = st.columns(4)
    for col, (part, present) in zip(columns, feedback.star.model_dump().items()):
        col.metric(part.title(), "Present" if present else "Not detected")
    left, right = st.columns(2)
    with left:
        st.markdown("### Strengths")
        for item in feedback.strengths:
            st.write("• " + item)
    with right:
        st.markdown("### Next steps")
        for item in feedback.improvements:
            st.write("• " + item)
    st.markdown("### Stronger answer")
    st.write(feedback.stronger_answer)
    st.markdown("### Follow-up question")
    st.write(feedback.follow_up_question)

if st.button("Clear session feedback"):
    st.session_state.result = None
    st.session_state.question_audio.clear()
    st.rerun()
