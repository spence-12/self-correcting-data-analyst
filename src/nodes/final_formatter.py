from src.state import AnalystState


def build_final_formatter() -> callable:
    def final_formatter(state: AnalystState) -> dict:
        if state["validation_status"] == "success" and state["execution_result"]:
            answer = _format_success(state)
        else:
            answer = _format_failure(state)

        return {"final_answer": answer}

    return final_formatter


def _format_success(state: AnalystState) -> str:
    rows = state["execution_result"]
    table = _markdown_table(rows)

    summary = (
        f"Question: {state['user_question']}\n\n"
        f"Generated SQL:\n{state['sql_query']}\n\n"
        f"Result:\n{table}"
    )
    return summary


def _format_failure(state: AnalystState) -> str:
    if state["retry_count"] >= 3:
        failure_summary = "The agent could not produce a reliable answer after reaching the retry limit."
    else:
        failure_summary = "The agent could not produce a reliable answer with the current database schema."

    return (
        f"Question: {state['user_question']}\n\n"
        f"{failure_summary}\n\n"
        f"Last SQL attempted:\n{state['sql_query'] or 'No SQL generated.'}\n\n"
        f"Why it failed:\n{state['formatted_error'] or state['execution_error'] or 'Unknown failure.'}\n\n"
        f"Retries used: {state['retry_count']}"
    )


def _markdown_table(rows: list[dict]) -> str:
    if not rows:
        return "No rows returned."

    headers = list(rows[0].keys())
    header_line = "| " + " | ".join(headers) + " |"
    divider_line = "| " + " | ".join(["---"] * len(headers)) + " |"
    value_lines = [
        "| " + " | ".join(str(row.get(header, "")) for header in headers) + " |"
        for row in rows
    ]
    return "\n".join([header_line, divider_line, *value_lines])
