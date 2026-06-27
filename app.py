import os
import sqlite3
from typing import Any

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.graph import MAX_RETRIES, build_graph
from src.utils.db import create_sample_database, get_database_schema


# Load environment variables once at startup so the model name and API key are
# available to both the sidebar and the LangGraph workflow.
load_dotenv(".env")

DB_PATH = "sample_data.db"
MODEL_NAME = os.getenv("MODEL_NAME", "llama-3.1-8b-instant")


def ensure_database() -> None:
    """Create the sample database if it does not exist yet."""
    if not os.path.exists(DB_PATH):
        create_sample_database(DB_PATH)


def get_database_status() -> str:
    """Return a simple health message for the SQLite connection."""
    try:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("SELECT 1")
        return "Connected"
    except sqlite3.Error:
        return "Disconnected"


@st.cache_resource
def get_graph():
    """Build the LangGraph workflow once and reuse it across reruns."""
    return build_graph(DB_PATH)


@st.cache_data
def get_schema() -> str:
    """Cache the database schema because it only changes when the DB changes."""
    return get_database_schema(DB_PATH)


def initial_state(question: str) -> dict[str, Any]:
    """Create the starting graph state for each user question."""
    return {
        "user_question": question,
        "database_schema": get_schema(),
        "sql_query": "",
        "execution_result": [],
        "execution_error": "",
        "validation_status": "",
        "formatted_error": "",
        "retry_count": 0,
        "final_answer": "",
    }


def default_run_data() -> dict[str, Any]:
    """Keep a consistent shape in session state for the latest run."""
    return {
        "sql_query": "",
        "execution_result": [],
        "validation_status": "idle",
        "formatted_error": "",
        "final_answer": "",
        "retry_count": 0,
        "retry_history": [],
        "error_logs": [],
        "node_events": [],
        "workflow_statuses": {
            "sql_writer": "pending",
            "sql_executor": "pending",
            "validator": "pending",
            "format_error": "pending",
            "final_formatter": "pending",
        },
    }


def apply_dark_theme() -> None:
    """Add a dark, modern console-like style without needing extra files."""
    st.markdown(
        """
        <style>
            .stApp {
                background:
                    radial-gradient(circle at top left, rgba(0, 173, 181, 0.16), transparent 30%),
                    radial-gradient(circle at top right, rgba(89, 98, 255, 0.14), transparent 25%),
                    linear-gradient(180deg, #0b1020 0%, #0f172a 45%, #111827 100%);
                color: #e5eef7;
            }
            .block-container {
                padding-top: 2rem;
                padding-bottom: 2rem;
                max-width: 1200px;
            }
            .console-card {
                background: rgba(15, 23, 42, 0.88);
                border: 1px solid rgba(148, 163, 184, 0.20);
                border-radius: 18px;
                padding: 1rem 1.2rem;
                box-shadow: 0 12px 40px rgba(2, 6, 23, 0.35);
            }
            .hero-title {
                font-size: 2rem;
                font-weight: 700;
                letter-spacing: -0.03em;
                margin-bottom: 0.2rem;
            }
            .hero-subtitle {
                color: #94a3b8;
                margin-bottom: 1.3rem;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def event_status_for(node_name: str, node_payload: dict[str, Any]) -> str:
    """Map node output to a simple UI status label."""
    if node_name == "validator":
        route = node_payload.get("validation_status", "pending")
        if route == "success":
            return "success"
        if route == "retry":
            return "retry"
        return "error"

    if node_name == "format_error":
        return "retry"

    if node_name == "sql_executor" and node_payload.get("execution_error"):
        return "error"

    return "success"


def run_workflow(question: str) -> dict[str, Any]:
    """Run the graph in streaming mode so the UI can update step by step."""
    graph = get_graph()
    state = initial_state(question)
    run_data = default_run_data()

    status_placeholder = st.empty()
    progress_bar = st.progress(0)

    step_order = [
        "sql_writer",
        "sql_executor",
        "validator",
        "format_error",
        "final_formatter",
    ]

    with st.spinner("Running the LangGraph analyst workflow..."):
        for event in graph.stream(state, stream_mode="updates"):
            for node_name, payload in event.items():
                run_data["node_events"].append({"node": node_name, "payload": payload})
                run_data["workflow_statuses"][node_name] = "running"
                status_placeholder.info(f"Running: {node_name}")

                if node_name == "sql_writer":
                    run_data["sql_query"] = payload.get("sql_query", "")

                elif node_name == "sql_executor":
                    run_data["execution_result"] = payload.get("execution_result", [])
                    if payload.get("execution_error"):
                        run_data["error_logs"].append(payload["execution_error"])

                elif node_name == "validator":
                    run_data["validation_status"] = payload.get("validation_status", "unknown")
                    if payload.get("formatted_error"):
                        run_data["formatted_error"] = payload["formatted_error"]

                elif node_name == "format_error":
                    run_data["formatted_error"] = payload.get("formatted_error", "")
                    run_data["retry_count"] = payload.get("retry_count", run_data["retry_count"])
                    run_data["retry_history"].append(
                        {
                            "retry_number": run_data["retry_count"],
                            "feedback": run_data["formatted_error"],
                        }
                    )
                    if run_data["formatted_error"]:
                        run_data["error_logs"].append(run_data["formatted_error"])

                elif node_name == "final_formatter":
                    run_data["final_answer"] = payload.get("final_answer", "")

                run_data["workflow_statuses"][node_name] = event_status_for(node_name, payload)
                completed_steps = sum(
                    1 for status in run_data["workflow_statuses"].values() if status != "pending"
                )
                progress_bar.progress(min(completed_steps / len(step_order), 1.0))

    progress_bar.progress(1.0)
    final_status = run_data["validation_status"].replace("_", " ").title()
    status_placeholder.success(f"Workflow complete. Validation status: {final_status}")
    return run_data


def show_results(run_data: dict[str, Any]) -> None:
    """Render the latest graph output in simple, inspectable sections."""
    st.subheader("Final Answer")
    st.markdown(run_data.get("final_answer") or "No answer yet.")

    with st.expander("Generated SQL", expanded=True):
        sql_query = run_data.get("sql_query") or "No SQL generated yet."
        st.code(sql_query, language="sql")

    with st.expander("Raw Database Results", expanded=True):
        rows = run_data.get("execution_result", [])
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info("No rows to display.")

    with st.expander("Retry History", expanded=False):
        retry_history = run_data.get("retry_history", [])
        if retry_history:
            st.dataframe(pd.DataFrame(retry_history), use_container_width=True, hide_index=True)
        else:
            st.info("No retries were needed.")

    with st.expander("Error Logs", expanded=False):
        error_logs = run_data.get("error_logs", [])
        if error_logs:
            for index, error in enumerate(error_logs, start=1):
                st.markdown(f"**Error {index}:** {error}")
        else:
            st.info("No errors recorded.")

    st.subheader("Validation")
    st.write(f"Current status: `{run_data.get('validation_status', 'idle')}`")
    if run_data.get("formatted_error"):
        st.warning(run_data["formatted_error"])


def main() -> None:
    ensure_database()
    st.set_page_config(
        page_title="Self-Correcting Data Analyst",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_dark_theme()

    if "last_run" not in st.session_state:
        st.session_state.last_run = default_run_data()

    st.markdown('<div class="hero-title">Self-Correcting Data Analyst</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="hero-subtitle">A lightweight AI analyst console powered by LangGraph, Groq, and SQLite.</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="console-card">
            Ask a business question in plain English. The app will generate SQL, run it safely,
            validate the answer, retry when needed, and return a final response.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    question = st.text_area(
        "Ask a question about the sample business data",
        placeholder="Example: Which products generated the most sales?",
        height=110,
    )

    if st.button("Run Analysis", type="primary", use_container_width=True):
        if not question.strip():
            st.warning("Enter a question before running the workflow.")
        else:
            st.session_state.last_run = run_workflow(question.strip())

    if st.session_state.last_run:
        st.write("")
        show_results(st.session_state.last_run)


if __name__ == "__main__":
    main()
