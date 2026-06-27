from src.state import AnalystState
from src.utils.db import execute_read_only_query


def build_sql_executor(db_path: str) -> callable:
    def sql_executor(state: AnalystState) -> dict:
        result, error = execute_read_only_query(db_path, state["sql_query"])
        return {
            "execution_result": result,
            "execution_error": error,
        }

    return sql_executor
