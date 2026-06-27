import os

from dotenv import load_dotenv

from src.graph import build_graph
from src.utils.db import create_sample_database, get_database_schema


def main() -> None:
    load_dotenv()

    db_path = "sample_data.db"
    if not os.path.exists(db_path):
        create_sample_database(db_path)

    schema = get_database_schema(db_path)
    graph = build_graph(db_path)

    print("\nSelf-Correcting Data Analyst")
    print("Type a business question about the sample database.\n")
    if not os.getenv("GROQ_API_KEY", "").strip():
        print("Note: GROQ_API_KEY is not set, so the app is running in local fallback mode.\n")

    user_question = input("Question: ").strip()
    if not user_question:
        print("No question provided.")
        return

    initial_state = {
        "user_question": user_question,
        "database_schema": schema,
        "sql_query": "",
        "execution_result": [],
        "execution_error": "",
        "validation_status": "",
        "formatted_error": "",
        "retry_count": 0,
        "final_answer": "",
    }

    result = graph.invoke(initial_state)
    print("\n" + "=" * 80)
    print(result["final_answer"])
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
