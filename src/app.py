"""Web client only.

This page does not decide the trip, call a tool, or open the database.
It sends the user's text to the FastAPI service and draws the reply.

Start the API first:
    uvicorn src.api:app --port 8000
Then start this page:
    streamlit run src/app.py
"""

import os

import httpx
import streamlit as st


def _api_base_url():
    """Prefer the shell variable. Otherwise read API_BASE_URL from .env.

    Streamlit does not load .env. Copying .env.example is how a teammate
    points this page at an API that is not on this machine. An exported
    variable still wins, so a shell setting is not overwritten.
    """
    exported = os.environ.get("API_BASE_URL")
    if exported:
        return exported
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    if os.path.isfile(env_path):
        with open(env_path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                if key.strip() == "API_BASE_URL":
                    return value.strip().strip('"').strip("'") or "http://127.0.0.1:8000"
    return "http://127.0.0.1:8000"


API_BASE_URL = _api_base_url()

st.set_page_config(page_title="Travel planner")
st.title("Constraint-Aware Travel Planner")
st.caption(
    "Group 82, project P10. This page is only a client. "
    "FastAPI decides the reply."
)


def _post(path, payload=None):
    """One HTTP call. Errors are shown as text, not as a crash."""
    url = API_BASE_URL.rstrip("/") + path
    try:
        if payload is None:
            response = httpx.post(url, timeout=30)
        else:
            response = httpx.post(url, json=payload, timeout=30)
    except httpx.HTTPError:
        return None, "Cannot reach the API at %s. Start uvicorn first." % API_BASE_URL
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code >= 400:
        detail = body.get("detail") if isinstance(body, dict) else None
        return None, detail or "The API rejected this message."
    return body, None


if "session_id" not in st.session_state:
    # The browser remembers only the session id. Slots live in the API.
    created, error = _post("/sessions")
    if error:
        st.error(error)
        st.stop()
    st.session_state.session_id = created["session_id"]
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])
        data = message.get("data")
        if data:
            with st.expander("What the API returned"):
                st.write("Step: %s" % data.get("step"))
                st.write("Slots: %s" % data.get("slots"))
                st.write("Tool trace: %s" % data.get("tool_trace"))

prompt = st.chat_input("Destination, dates, and budget")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    data, error = _post(
        "/sessions/%s/messages" % st.session_state.session_id,
        {"text": prompt},
    )
    if error:
        reply = error
        data = None
    else:
        reply = data["reply"]
    st.session_state.messages.append(
        {"role": "assistant", "content": reply, "data": data}
    )
    st.rerun()
