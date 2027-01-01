"""Streamlit UI. All Azure API logic lives in advisor.py."""
import streamlit as st

from demo import demo_reply, demo_stream

from advisor import (
    CONFIG_MESSAGE, ConfigurationError, EFFORTS, MAX_INPUT_CHARS, build_instructions, contains_obvious_personal_details,
    create_client, default_effort, friendly_error, get_settings, stream_reply,
)

st.set_page_config(page_title="BrightPath Course Advisor", page_icon="🎓", layout="centered")
st.title("🎓 BrightPath Course Advisor")
st.caption("Find a learning path based on your background and career goal.")
st.caption("Educational demo • Fictional course catalogue • Do not enter personal information")

# Keep conversations private to each browser session.
if "messages" not in st.session_state:
    st.session_state.messages = []
if "last_usage" not in st.session_state:
    st.session_state.last_usage = {}


def load_advisor():
    settings = get_settings()
    return create_client(settings), settings["deployment"], build_instructions()


ready = False
setup_message = CONFIG_MESSAGE
try:
    client, deployment, instructions = load_advisor()
    ready = True
except ConfigurationError as exc:
    # Validation messages contain only settings names, never their values.
    setup_message = str(exc)
    st.info(setup_message + " Optional offline demo is available in Settings.")
except (OSError, ValueError):
    setup_message = "Course catalogue or prompt could not be loaded."
    st.error(setup_message)
except Exception:
    setup_message = "Unable to set up the advisor. Check your configuration."
    st.error(setup_message)

with st.sidebar:
    st.header("Settings")
    offline = st.checkbox("Offline demo (no AI/API)", value=False, help="Explicitly choose a rule-based catalogue demonstration with no model calls.")
    if offline:
        st.info("Demo mode: suggestions use local rules; token usage is unavailable.")
    effort = default_effort()
    if effort:
        effort = st.select_slider("Thinking effort", options=EFFORTS,
                                  value=effort if effort in EFFORTS else "low",
                                  help="More thinking typically takes longer and uses more tokens.")
    if st.button("New conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.last_usage = {}
    usage = st.session_state.last_usage
    if usage and not offline:
        st.metric("Tokens in last answer", usage["total"])
        st.caption(f"Input: {usage['input']} | Output: {usage['output']} | Reasoning: {usage['thinking']}")
    elif not offline:
        st.caption("Token count appears after a successful reply.")
    if ready:
        st.caption(f"Deployment: {deployment}")
    st.caption("Azure model calls may consume your deployment quota.")

with st.chat_message("assistant"):
    st.write("Hi! What do you study or do now, and what career would you like next?")

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])

question = st.chat_input("I'm a BCom student and want a data job", max_chars=MAX_INPUT_CHARS)
if question:
    question = question.strip()
    if not question:
        st.warning("Please enter a question.")
        st.stop()
    if contains_obvious_personal_details(question):
        st.warning("Please remove phone numbers, emails or IDs. You can describe your studies and goals instead.")
        st.stop()
    local_only = bool(offline or not ready)
    st.session_state.messages.append({"role": "user", "content": question, "local_only": local_only})
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        latest_usage = {}
        try:
            if offline:
                reply = st.write_stream(demo_stream(demo_reply(question, st.session_state.messages)))
            elif not ready:
                # Keep chat usable and place setup guidance in the response itself.
                reply = setup_message
                st.write(reply)
            else:
                # Do not send local-only demo or setup-error turns to the provider.
                model_history = [
                    {"role": m["role"], "content": m["content"]}
                    for m in st.session_state.messages if not m.get("local_only")
                ]
                reply = st.write_stream(stream_reply(
                    client, deployment, instructions, model_history,
                    effort, latest_usage,
                ))
            if not isinstance(reply, str) or not reply.strip():
                raise RuntimeError("Empty response")
            st.session_state.messages.append({"role": "assistant", "content": reply, "local_only": local_only})
            # Retain at most ten exchanges in memory as well as on the wire.
            st.session_state.messages = st.session_state.messages[-20:]
            st.session_state.last_usage = latest_usage
        except Exception as exc:
            st.session_state.messages.pop()
            st.error(friendly_error(exc))
            st.stop()
    st.rerun()
