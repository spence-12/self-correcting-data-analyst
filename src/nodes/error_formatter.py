from src.state import AnalystState


def build_error_formatter(llm) -> callable:
    def error_formatter(state: AnalystState) -> dict:
        retry_count = state["retry_count"] + 1
        raw_error = state["execution_error"] or state["formatted_error"]

        if llm is None:
            helpful_error = _fallback_error_message(raw_error)
        else:
            prompt = f"""
You are helping a SQL agent recover from a failed or weak query.

User question:
{state["user_question"]}

Database schema:
{state["database_schema"]}

Previous SQL:
{state["sql_query"]}

Raw error or issue:
{raw_error}

Rewrite the issue as brief retry guidance for the SQL writer.
Be specific about likely schema mistakes, joins, columns, empty results, or aggregation problems.
Do not write SQL.
"""
            response = llm.invoke(prompt)
            helpful_error = response.content.strip()

        return {
            "formatted_error": helpful_error,
            "retry_count": retry_count,
            "execution_error": "",
            "execution_result": [],
        }

    return error_formatter


def _fallback_error_message(raw_error: str) -> str:
    error = raw_error.lower()

    if "no such column" in error:
        return "The previous SQL used a column that does not exist. Check the schema and use the exact available column names."
    if "no such table" in error:
        return "The previous SQL referenced a table that does not exist. Rewrite the query using only the listed tables."
    if "no rows" in error or "returned no rows" in error:
        return "The previous SQL returned no rows. Recheck the joins, filters, and grouping so the query answers the business question."
    if "only select queries are allowed" in error:
        return "The previous attempt was blocked because only SELECT statements are allowed. Rewrite the query as a single read-only SELECT."
    return f"The previous SQL did not work: {raw_error}. Use the schema carefully and rewrite the query."
