from __future__ import annotations
import json
import os
from pathlib import Path
import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="CareDoc AI", layout="wide")
st.title("CareDoc AI")
st.caption("Automated nursing care documentation pipeline with structured output and validation.")


def check_backend_health(url: str, api_key: str | None = None) -> tuple[bool, str]:
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        resp = requests.get(f"{url.rstrip('/')}/health", headers=headers, timeout=3)
        if resp.status_code == 200:
            return True, resp.text
        return False, f"{resp.status_code} {resp.text}"
    except Exception as exc:
        return False, str(exc)


with st.sidebar:
    st.subheader("Backend")
    backend_url = st.text_input("API URL", value=BACKEND_URL, key="backend_url_input")
    api_key = st.text_input("API Key", value="", type="password", help="Optional bearer token for secured backend.")
    health_ok, health_message = check_backend_health(backend_url, api_key if api_key else None)
    auth_required = "Auth required" if api_key.strip() else "Auth optional"
    st.metric("Backend status", "OK" if health_ok else "DOWN", delta=None)
    st.caption(health_message)
    st.info(auth_required)
    if not api_key:
        st.warning("No API key configured. If the backend is protected, requests will fail with unauthorized errors.")
    st.markdown("Use the demo note below or upload audio if your backend has Whisper installed.")


tabs = st.tabs(["Demo", "Review & Override", "Evaluation"])

if "latest_result" not in st.session_state:
    st.session_state.latest_result = None

with tabs[0]:
    col1, col2 = st.columns([1.2, 1])
    with col1:
        default_text = Path("sample_data/sample_transcript.txt").read_text() if Path("sample_data/sample_transcript.txt").exists() else ""
        audio = st.file_uploader("Optional audio file", type=["wav", "mp3", "m4a", "ogg"])
        transcript_value = default_text if "transcript_input" not in st.session_state else st.session_state.transcript_input
        transcript = st.text_area(
            "Care note / shift handover",
            value="" if audio is not None else transcript_value,
            height=260,
            key="transcript_input",
            disabled=audio is not None,
        )
        if audio is not None:
            st.info("Audio-only mode active: transcript input is disabled and audio will be transcribed instead.")

        if st.button("Load sample note"):
            st.session_state.transcript_input = default_text
            st.experimental_rerun()

        submitted = st.button("Process note", type="primary")
    with col2:
        st.markdown("### What it returns")
        st.write("- Transcript")
        st.write("- Structured JSON documentation")
        st.write("- Validation issues")
        st.write("- Human review flag")

    request_mode = "audio-only" if audio is not None else ("text" if transcript.strip() else "empty")

    if submitted:
        files = {}
        data = {"transcript": transcript}
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        if audio is not None:
            files["audio"] = (audio.name, audio.getvalue(), audio.type or "application/octet-stream")
            data["transcript"] = ""
        try:
            resp = requests.post(
                f"{backend_url.rstrip('/')}/v1/process",
                data=data,
                files=files,
                headers=headers,
                timeout=120,
            )
            resp.raise_for_status()
            result = resp.json()
            st.session_state.latest_result = result
            st.session_state.request_mode = request_mode
            st.success("Processed successfully.")
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else "unknown"
            if status in (401, 403):
                st.error("Unauthorized: missing or invalid API key. Please set the API Key in the sidebar and retry.")
            else:
                st.error(f"Request failed ({status}): {exc}")
        except Exception as exc:
            st.error(f"Request failed: {exc}")

    result = st.session_state.latest_result
    if result:
        request_mode = st.session_state.get("request_mode", "text")
        structured = result.get("structured_documentation", {})
        left, right = st.columns(2)
        with left:
            st.subheader("Structured output")
            st.metric("Care activities", len(structured.get("care_activities", [])))
            st.metric("Medications", len(structured.get("medications", [])))
            st.metric("Incidents", len(structured.get("incidents", [])))
            st.metric("Risk flags", len(structured.get("risk_flags", [])))
        with right:
            st.subheader("Validation")
            st.write(f"Needs review: **{result['needs_review']}**")
            st.write(f"Latency: **{result['latency_ms']} ms**")
            st.metric("Confidence", structured.get("confidence", 0.0))
            st.metric("Request mode", request_mode)
            st.json(result["validation_issues"])

        st.markdown("### Output sanity check")
        try:
            json.loads(json.dumps(structured))
            st.success("Structured output is syntactically valid JSON.")
        except Exception as exc:
            st.error(f"Structured output invalid JSON: {exc}")

        missing_keys = [
            key
            for key in [
                "resident_id",
                "resident_name",
                "shift_date",
                "care_activities",
                "observations",
                "medications",
                "incidents",
                "follow_up_actions",
                "risk_flags",
                "confidence",
                "source_notes",
            ]
            if key not in structured
        ]
        if missing_keys:
            st.warning(f"Missing expected keys: {', '.join(missing_keys)}")

        with st.expander("View full structured JSON", expanded=False):
            st.json(structured)

        st.subheader("Transcript")
        st.write(result["transcript"])

with tabs[1]:
    st.subheader("Human override path")
    if st.session_state.latest_result:
        current_doc = st.session_state.latest_result["structured_documentation"]
    else:
        current_doc = {
            "resident_id": "UNKNOWN",
            "resident_name": "",
            "shift_date": "",
            "care_activities": [],
            "observations": [],
            "medications": [],
            "incidents": [],
            "follow_up_actions": [],
            "risk_flags": [],
            "confidence": 0.0,
            "source_notes": "",
        }

    review_json = json.dumps(current_doc, indent=2)
    edited = st.text_area("Edit JSON before saving", value=review_json, height=380, key="review_json")
    validate_col, save_col = st.columns(2)
    validate_pressed = validate_col.button("Validate JSON")
    save_pressed = save_col.button("Save reviewed JSON")

    if validate_pressed:
        try:
            json.loads(edited)
            st.success("JSON is syntactically valid.")
        except Exception as exc:
            st.error(f"Invalid JSON: {exc}")

    if save_pressed:
        try:
            parsed = json.loads(edited)
            out_dir = Path("sample_data/reviews")
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / "reviewed_documentation.json"
            out_file.write_text(json.dumps(parsed, indent=2))
            st.success(f"Saved to {out_file}")
        except Exception as exc:
            st.error(f"Invalid JSON: {exc}")

with tabs[2]:
    st.subheader("Evaluation loop")
    st.write("This tab is designed for comparing predicted vs ground-truth documents.")
    st.code(
        """POST /v1/evaluate
[
  {
    "prediction": {...},
    "ground_truth": {...},
    "latency_ms": 420
  }
]""",
        language="json",
    )
    st.info("A production setup would upload a labeled JSONL file, compute field-level metrics, and store results for monitoring.")
