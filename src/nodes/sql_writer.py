import re

from src.state import AnalystState
from src.utils.prompts import SQL_WRITER_PROMPT


def _clean_sql_output(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^```sql\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"^```\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def build_sql_writer(llm) -> callable:
    def sql_writer(state: AnalystState) -> dict:
        question = state["user_question"]
        schema = state["database_schema"]
        feedback = state["formatted_error"] or "No retry feedback."

        if llm is None:
            return {
                "sql_query": _fallback_sql(question, feedback),
                "execution_error": "",
            }

        prompt = SQL_WRITER_PROMPT.format(
            schema=schema,
            question=question,
            feedback=feedback,
        )
        response = llm.invoke(prompt)
        return {
            "sql_query": _clean_sql_output(response.content),
            "execution_error": "",
        }

    return sql_writer


def _fallback_sql(question: str, feedback: str) -> str:
    normalized = question.lower()
    feedback_normalized = feedback.lower()

    if "top 5 customers" in normalized and "revenue" in normalized:
        return """
SELECT
    c.customer_name,
    ROUND(SUM(oi.quantity * oi.unit_price), 2) AS total_revenue
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY c.customer_id, c.customer_name
ORDER BY total_revenue DESC
LIMIT 5
""".strip()

    if "products" in normalized and "most sales" in normalized:
        return """
SELECT
    p.product_name,
    ROUND(SUM(oi.quantity * oi.unit_price), 2) AS total_sales
FROM products p
JOIN order_items oi ON p.product_id = oi.product_id
GROUP BY p.product_id, p.product_name
ORDER BY total_sales DESC
""".strip()

    if "how many orders" in normalized and "each customer" in normalized:
        return """
SELECT
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM customers c
LEFT JOIN orders o ON c.customer_id = o.customer_id
GROUP BY c.customer_id, c.customer_name
ORDER BY order_count DESC, c.customer_name ASC
""".strip()

    if "average order value" in normalized and "segment" in normalized:
        return """
SELECT
    c.segment,
    ROUND(AVG(order_totals.order_total), 2) AS average_order_value
FROM (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS order_total
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    GROUP BY o.order_id, o.customer_id
) AS order_totals
JOIN customers c ON order_totals.customer_id = c.customer_id
GROUP BY c.segment
ORDER BY average_order_value DESC
""".strip()

    if (
        "retry demo" in normalized
        and "no such table" not in feedback_normalized
        and "table that does not exist" not in feedback_normalized
    ):
        return "SELECT customer_name, total_sales FROM customer_sales"

    return """
SELECT
    strftime('%Y-%m', o.order_date) AS month,
    ROUND(SUM(oi.quantity * oi.unit_price), 2) AS total_sales
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY strftime('%Y-%m', o.order_date)
ORDER BY month
""".strip()
