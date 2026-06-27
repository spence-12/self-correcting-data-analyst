from typing import Literal, TypedDict


ValidationRoute = Literal["success", "retry", "fail"]


class AnalystState(TypedDict):
    user_question: str
    database_schema: str
    sql_query: str
    execution_result: list[dict]
    execution_error: str
    validation_status: str
    formatted_error: str
    retry_count: int
    final_answer: str
