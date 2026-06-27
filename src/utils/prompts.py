SQL_WRITER_PROMPT = """
You are an expert SQLite analyst.

Write a SQL query that answers the user's question using only the schema provided.

Rules:
- Return only raw SQL
- Do not include markdown
- Do not explain the query
- Generate a single SQLite-compatible SELECT statement
- Use previous retry feedback if provided
- Prefer explicit joins
- Use aliases only when helpful

Database schema:
{schema}

User question:
{question}

Retry feedback:
{feedback}
"""


VALIDATOR_PROMPT = """
You are validating whether a SQL result answers a user's question.

Question:
{question}

Database schema:
{schema}

SQL query:
{sql_query}

Execution error:
{execution_error}

Execution result preview:
{result_preview}

Current retry count:
{retry_count}

Return JSON with:
- route: one of "success", "retry", "fail"
- reason: short explanation

Choose:
- success: the query result clearly answers the question
- retry: the query failed, is empty, or appears suspicious but another attempt may help
- fail: retries are exhausted or the result cannot realistically be fixed by another attempt

Important validation rules:
- The result must answer the specific entity, dimension, or grouping requested in the question
- Do not accept a query that silently drops a requested field such as salesperson, email, supplier, or region
- If the question asks for "by X", "per X", or "for each X", then the result should visibly include X or a clear equivalent column
- If the requested concept is not present in the schema, return "fail"
- If the SQL used the wrong available fields but the schema may still support the request, return "retry"
"""
