import json
import re
from typing import Any

from pydantic import BaseModel, ValidationError

from src.state import AnalystState, ValidationRoute
from src.utils.db import preview_rows
from src.utils.prompts import VALIDATOR_PROMPT


class ValidationDecision(BaseModel):
    route: ValidationRoute
    reason: str


def build_validator(llm, max_retries: int) -> callable:
    def validator(state: AnalystState) -> dict[str, Any]:
        retry_count = state["retry_count"]
        execution_error = state["execution_error"]
        rows = state["execution_result"]

        if execution_error:
            route = "fail" if retry_count >= max_retries else "retry"
            return {"validation_status": route, "formatted_error": execution_error}

        if not rows:
            route = "fail" if retry_count >= max_retries else "retry"
            return {
                "validation_status": route,
                "formatted_error": "The query returned no rows, so it likely did not answer the question.",
            }

        coverage_issue = _check_question_coverage(
            question=state["user_question"],
            schema=state["database_schema"],
            sql_query=state["sql_query"],
            rows=rows,
            retry_count=retry_count,
            max_retries=max_retries,
        )
        if coverage_issue is not None:
            return coverage_issue

        if llm is None:
            return {"validation_status": "success", "formatted_error": ""}

        prompt = VALIDATOR_PROMPT.format(
            question=state["user_question"],
            schema=state["database_schema"],
            sql_query=state["sql_query"],
            execution_error=execution_error or "None",
            result_preview=preview_rows(rows),
            retry_count=retry_count,
        )

        try:
            response = llm.invoke(prompt)
            decision = ValidationDecision.model_validate_json(_extract_json(response.content))
            return {
                "validation_status": decision.route,
                "formatted_error": decision.reason if decision.route != "success" else "",
            }
        except (ValidationError, ValueError, json.JSONDecodeError):
            route = "fail" if retry_count >= max_retries else "retry"
            return {
                "validation_status": route,
                "formatted_error": "The validator could not confidently confirm the answer. Try rewriting the SQL more carefully.",
            }

    return validator


def _extract_json(text: str) -> str:
    stripped = text.strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("Validator did not return JSON.")
    return stripped[start : end + 1]


def _check_question_coverage(
    question: str,
    schema: str,
    sql_query: str,
    rows: list[dict],
    retry_count: int,
    max_retries: int,
) -> dict[str, str] | None:
    requested_terms = _extract_requested_terms(question)
    if not requested_terms:
        return None

    schema_terms = _normalized_terms(schema)
    sql_terms = _normalized_terms(sql_query)
    result_terms = _normalized_terms(" ".join(rows[0].keys())) if rows else set()
    available_terms = schema_terms | sql_terms | result_terms

    for term in requested_terms:
        term_variants = _term_variants(term)
        if available_terms & term_variants:
            continue

        route = "fail" if retry_count >= max_retries or not _term_exists_in_schema(term, schema_terms) else "retry"
        if route == "fail":
            return {
                "validation_status": route,
                "formatted_error": (
                    f"The question asks for '{term}', but that concept is not available in the current schema "
                    "or does not appear in the result. Do not substitute a different dimension."
                ),
            }

        return {
            "validation_status": route,
            "formatted_error": (
                f"The query does not appear to include the requested dimension '{term}'. "
                "Rewrite it so the result clearly includes that grouping or field."
            ),
        }

    return None


def _extract_requested_terms(question: str) -> list[str]:
    patterns = [
        r"\bfor each ([a-zA-Z_][a-zA-Z0-9_]*)",
        r"\beach ([a-zA-Z_][a-zA-Z0-9_]*)",
        r"\bper ([a-zA-Z_][a-zA-Z0-9_]*)",
        r"\bby ([a-zA-Z_][a-zA-Z0-9_]*)",
    ]
    requested_terms: list[str] = []
    normalized_question = question.lower()

    for pattern in patterns:
        for match in re.findall(pattern, normalized_question):
            term = _singularize(match)
            if term not in requested_terms:
                requested_terms.append(term)

    return requested_terms


def _normalized_terms(text: str) -> set[str]:
    tokens = re.findall(r"[a-zA-Z_]+", text.lower())
    normalized: set[str] = set()
    for token in tokens:
        normalized.add(token)
        normalized.add(_singularize(token))
    return normalized


def _term_variants(term: str) -> set[str]:
    variants = {term, _singularize(term), f"{_singularize(term)}s"}
    synonym_map = {
        "customer": {"customer", "customer_name", "customers"},
        "product": {"product", "product_name", "products"},
        "month": {"month", "order_date"},
        "revenue": {"revenue", "sales", "total_sales", "total_revenue"},
        "sale": {"sale", "sales", "revenue", "total_sales", "total_revenue"},
        "segment": {"segment"},
        "order": {"order", "orders", "order_id", "order_count", "order_date"},
    }
    variants |= synonym_map.get(_singularize(term), set())
    return variants


def _term_exists_in_schema(term: str, schema_terms: set[str]) -> bool:
    derived_terms = {"month", "year", "date", "revenue", "sale", "count", "average", "avg", "total"}
    if term in derived_terms:
        return True
    return bool(schema_terms & _term_variants(term))


def _singularize(term: str) -> str:
    if term.endswith("ies") and len(term) > 3:
        return term[:-3] + "y"
    if term.endswith("s") and not term.endswith("ss") and len(term) > 3:
        return term[:-1]
    return term
