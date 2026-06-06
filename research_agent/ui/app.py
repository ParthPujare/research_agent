import asyncio
import sys
import threading
import time
from datetime import datetime

import streamlit as st

from research_agent.main import _run_pipeline
from research_agent.database import init_db

STEPS = ["plan", "search", "collect", "extract", "merge", "generate"]

STEP_LABELS = {
    "plan": "Planning research strategy",
    "search": "Searching the web for sources",
    "collect": "Collecting page content",
    "extract": "Extracting facts from content",
    "merge": "Merging and deduplicating facts",
    "generate": "Generating final report",
}


def _log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def _run_in_thread(query: str):
    _log("Pipeline started")
    _log("Initializing database...")
    init_db()
    _log("Database ready")
    progress = {
        "steps": {s: {"status": "pending", "elapsed": 0.0, "detail": ""} for s in STEPS},
        "current_step": None,
        "report": None,
        "done": False,
        "error": None,
    }

    def callback(step: str, status: str, elapsed: float, detail: str):
        progress["current_step"] = step
        progress["steps"][step] = {"status": status, "elapsed": elapsed, "detail": detail}
        label = STEP_LABELS.get(step, step)
        if status == "running":
            _log(f"→ {label}...")
        elif status == "done":
            _log(f"✓ {label} — {detail} ({elapsed:.1f}s)")
        elif status == "warning":
            _log(f"⚠ {label} — {detail}")
        elif status == "error":
            _log(f"✗ {label} — {detail}")
            progress["error"] = detail
        if step == "generate" and status == "done":
            progress["done"] = True

    try:
        _log("Starting LLM calls (this may take a while)...")
        report = asyncio.run(_run_pipeline(query, callback))
        progress["report"] = report
        if report:
            _log(f"Report generated ({len(report)} chars)")
        else:
            _log("No report was generated")
        progress["done"] = True
    except Exception as exc:
        _log(f"Pipeline failed: {exc}")
        progress["error"] = str(exc)
        progress["done"] = True

    _log("Pipeline finished — check the browser for results")
    st.session_state.progress = progress
    st.session_state.running = False


st.set_page_config(
    page_title="Research Agent",
    page_icon="🔬",
    layout="wide",
)

st.title("🔬 Research Agent")
st.markdown("Enter a research topic and the agent will gather, extract, and synthesize information from the web.")

if "progress" not in st.session_state:
    st.session_state.progress = None
if "running" not in st.session_state:
    st.session_state.running = False

query = st.text_input(
    "Research query",
    placeholder="e.g. What is LangGraph?",
    disabled=st.session_state.running,
)

col1, col2 = st.columns([1, 5])
with col1:
    start = st.button(
        "Start Research",
        type="primary",
        disabled=st.session_state.running or not query,
        use_container_width=True,
    )

if start:
    st.session_state.running = True
    st.session_state.progress = None
    thread = threading.Thread(target=_run_in_thread, args=(query,), daemon=True)
    thread.start()
    st.rerun()

if st.session_state.running or st.session_state.progress:
    st.divider()
    st.subheader("Pipeline Progress")

    progress = st.session_state.progress
    running = st.session_state.running

    for s in STEPS:
        if progress and s in progress["steps"]:
            info = progress["steps"][s]
        else:
            info = {"status": "pending", "elapsed": 0.0, "detail": ""}

        if info["status"] == "done":
            icon = "✅"
        elif info["status"] == "running":
            icon = "⏳"
        elif info["status"] == "warning":
            icon = "⚠️"
        elif info["status"] == "error":
            icon = "❌"
        else:
            icon = "⬜"

        label = STEP_LABELS[s]
        detail = info["detail"]
        elapsed = info["elapsed"]

        if detail:
            cols = st.columns([1, 8, 3])
            cols[0].markdown(f"**{icon}**")
            cols[1].markdown(f"**{label}**")
            cols[2].markdown(f"`{detail}`" if info["status"] == "done" else f"`{elapsed:.1f}s`")
        else:
            cols = st.columns([1, 11])
            cols[0].markdown(f"**{icon}**")
            cols[1].markdown(f"**{label}**")

if st.session_state.progress and st.session_state.progress["error"]:
    st.error(f"Pipeline error: {st.session_state.progress['error']}")

if st.session_state.progress and st.session_state.progress["done"]:
    report = st.session_state.progress["report"]
    if report:
        st.divider()
        st.subheader("Research Report")
        st.markdown(report)

        st.download_button(
            label="📄 Download Report (.md)",
            data=report,
            file_name=f"research_report_{int(time.time())}.md",
            mime="text/markdown",
        )
    else:
        st.info("No report was generated. Try broadening the query.")

    if st.button("🔄 New Research"):
        st.session_state.progress = None
        st.rerun()
