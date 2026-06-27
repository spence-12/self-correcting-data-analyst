import os
from typing import Any

from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph
from langchain_groq import ChatGroq

from src.nodes.error_formatter import build_error_formatter
from src.nodes.final_formatter import build_final_formatter
from src.nodes.sql_executor import build_sql_executor
from src.nodes.sql_writer import build_sql_writer
from src.nodes.validator import build_validator
from src.state import AnalystState


MAX_RETRIES = 3


def get_llm() -> Any:
    load_dotenv()

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    model_name = os.getenv("MODEL_NAME", "llama-3.1-8b-instant")

    if not api_key:
        return None

    return ChatGroq(
        api_key=api_key,
        model=model_name,
        temperature=0,
    )


def build_graph(db_path: str):
    llm = get_llm()

    graph_builder = StateGraph(AnalystState)

    graph_builder.add_node("sql_writer", build_sql_writer(llm))
    graph_builder.add_node("sql_executor", build_sql_executor(db_path))
    graph_builder.add_node("validator", build_validator(llm, MAX_RETRIES))
    graph_builder.add_node("format_error", build_error_formatter(llm))
    graph_builder.add_node("final_formatter", build_final_formatter())

    graph_builder.add_edge(START, "sql_writer")
    graph_builder.add_edge("sql_writer", "sql_executor")
    graph_builder.add_edge("sql_executor", "validator")
    graph_builder.add_edge("format_error", "sql_writer")

    graph_builder.add_conditional_edges(
        "validator",
        _route_from_validator,
        {
            "success": "final_formatter",
            "retry": "format_error",
            "fail": "final_formatter",
        },
    )

    graph_builder.add_edge("final_formatter", END)

    return graph_builder.compile()


def _route_from_validator(state: AnalystState) -> str:
    return state["validation_status"]
