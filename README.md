# Self-Correcting Data Analyst

A beginner-friendly LangGraph project that turns natural-language business questions into SQL, executes that SQL against SQLite, validates the results, and retries automatically when the answer is wrong or unhelpful.

The default model provider is Groq through `ChatGroq`, with a small built-in fallback mode for local testing when no API key is configured yet.

## What the project does

The app accepts a question such as:

- What were total sales by month?
- Who are the top 5 customers by revenue?
- Which products generated the most sales?

It then:

1. Reads the database schema
2. Generates SQL
3. Executes the query safely in read-only mode
4. Validates whether the result is useful
5. Retries up to 3 times with better feedback
6. Returns a final formatted answer

## Architecture Overview

The workflow is implemented with LangGraph and these nodes:

- `SQL Writer`: Converts the user question into raw SQL
- `SQL Executor`: Runs the SQL safely against SQLite
- `Router / Validator`: Decides whether the result is correct, should retry, or should fail
- `Format Error`: Turns raw SQL/database problems into better retry guidance
- `Final Answer Formatter`: Produces the final user-facing response

## Retry And Self-Correction Logic

The graph loops automatically:

`START -> SQL Writer -> SQL Executor -> Router / Validator`

- If the result is valid: `Final Answer Formatter -> END`
- If the result is invalid but retries remain: `Format Error -> SQL Writer`
- If retries are exhausted: `Final Answer Formatter -> END`

Maximum retries: `3`

## Project Structure

```text
self_correcting_data_analyst/
├── README.md
├── requirements.txt
├── .env.example
├── main.py
├── create_sample_db.py
└── src/
    ├── __init__.py
    ├── graph.py
    ├── state.py
    ├── nodes/
    │   ├── __init__.py
    │   ├── sql_writer.py
    │   ├── sql_executor.py
    │   ├── validator.py
    │   ├── error_formatter.py
    │   └── final_formatter.py
    └── utils/
        ├── __init__.py
        ├── db.py
        └── prompts.py
```

## Setup

### 1. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env` and fill in your Groq key:

```bash
cp .env.example .env
```

`.env.example` contains:

```env
GROQ_API_KEY=
MODEL_NAME=llama-3.1-8b-instant
```

### 4. Get a free Groq API key

1. Create an account at `https://console.groq.com/`
2. Open the API keys page
3. Create a key
4. Paste it into `.env`

## Create The Sample Database

```bash
python create_sample_db.py
```

This creates `sample_data.db` with:

- `customers`
- `orders`
- `products`
- `order_items`

## Run The App

```bash
python main.py
```

You will be prompted for a question in the terminal.

## Run The Streamlit Dashboard

The project also includes a lightweight AI analyst console built with Streamlit.

```bash
streamlit run app.py
```

The dashboard lets you:

- Enter a natural-language business question
- Watch the LangGraph workflow progress in real time
- Inspect generated SQL
- View raw database results in a table
- Review retries, validation status, and formatted errors
- Read the final AI-generated answer in one place

## Example Questions

- `What were total sales by month?`
- `Who are the top 5 customers by revenue?`
- `Which products generated the most sales?`
- `How many orders did each customer place?`
- `What is the average order value by customer segment?`

## Model Notes

The default model is:

```env
MODEL_NAME=llama-3.1-8b-instant
```

To swap models later, update `MODEL_NAME` in `.env`. The model is initialized centrally in [src/graph.py](/Users/spencerschornak/Desktop/self-correcting-data-analyst/src/graph.py).

## Safety Notes

- Only `SELECT` queries are allowed
- Write operations such as `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `PRAGMA`, and `TRUNCATE` are blocked
- The database is opened in read-only mode during query execution

## Local Testing Without A Groq Key

If `GROQ_API_KEY` is missing, the project falls back to a simple built-in rule-based mode so the project can still be run locally while you finish setup. Groq remains the default provider for real usage.
