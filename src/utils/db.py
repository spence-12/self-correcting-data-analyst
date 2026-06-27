import os
import re
import sqlite3
from collections.abc import Iterable


BLOCKED_SQL_PATTERNS = [
    r"\bINSERT\b",
    r"\bUPDATE\b",
    r"\bDELETE\b",
    r"\bDROP\b",
    r"\bALTER\b",
    r"\bCREATE\b",
    r"\bPRAGMA\b",
    r"\bTRUNCATE\b",
    r"\bREPLACE\b",
    r"\bATTACH\b",
]


def create_sample_database(db_path: str) -> None:
    if os.path.exists(db_path):
        os.remove(db_path)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.executescript(
        """
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            customer_name TEXT NOT NULL,
            segment TEXT NOT NULL,
            city TEXT NOT NULL,
            country TEXT NOT NULL
        );

        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price REAL NOT NULL
        );

        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER NOT NULL,
            order_date TEXT NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );

        CREATE TABLE order_items (
            order_item_id INTEGER PRIMARY KEY,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        );
        """
    )

    customers = [
        (1, "Acme Retail", "Retail", "San Francisco", "USA"),
        (2, "Northwind Traders", "Wholesale", "Seattle", "USA"),
        (3, "Blue Ocean Stores", "Retail", "Austin", "USA"),
        (4, "Summit Goods", "Enterprise", "Denver", "USA"),
        (5, "Golden State Market", "Retail", "Los Angeles", "USA"),
        (6, "Maple Supply", "Wholesale", "Toronto", "Canada"),
        (7, "Beacon Health", "Enterprise", "Boston", "USA"),
        (8, "Urban Home", "Retail", "Chicago", "USA"),
    ]

    products = [
        (1, "Laptop Pro 15", "Electronics", 1400.00),
        (2, "Wireless Mouse", "Electronics", 35.00),
        (3, "Office Chair", "Furniture", 220.00),
        (4, "Standing Desk", "Furniture", 480.00),
        (5, "USB-C Dock", "Electronics", 150.00),
        (6, "Notebook Pack", "Office Supplies", 18.00),
        (7, "Monitor 27", "Electronics", 310.00),
        (8, "Desk Lamp", "Furniture", 42.00),
    ]

    orders = [
        (1001, 1, "2025-01-15", "Completed"),
        (1002, 2, "2025-01-21", "Completed"),
        (1003, 3, "2025-02-05", "Completed"),
        (1004, 4, "2025-02-18", "Completed"),
        (1005, 5, "2025-03-03", "Completed"),
        (1006, 1, "2025-03-14", "Completed"),
        (1007, 6, "2025-03-29", "Completed"),
        (1008, 7, "2025-04-08", "Completed"),
        (1009, 8, "2025-04-17", "Completed"),
        (1010, 2, "2025-04-24", "Completed"),
        (1011, 4, "2025-05-02", "Completed"),
        (1012, 5, "2025-05-11", "Completed"),
        (1013, 3, "2025-05-19", "Completed"),
        (1014, 7, "2025-05-26", "Completed"),
        (1015, 1, "2025-06-04", "Completed"),
    ]

    order_items = [
        (1, 1001, 1, 2, 1400.00),
        (2, 1001, 2, 4, 35.00),
        (3, 1002, 4, 3, 480.00),
        (4, 1002, 5, 2, 150.00),
        (5, 1003, 3, 5, 220.00),
        (6, 1003, 6, 10, 18.00),
        (7, 1004, 1, 4, 1400.00),
        (8, 1004, 7, 4, 310.00),
        (9, 1005, 8, 6, 42.00),
        (10, 1005, 6, 12, 18.00),
        (11, 1006, 5, 3, 150.00),
        (12, 1006, 2, 5, 35.00),
        (13, 1007, 4, 2, 480.00),
        (14, 1007, 3, 3, 220.00),
        (15, 1008, 1, 1, 1400.00),
        (16, 1008, 7, 8, 310.00),
        (17, 1009, 2, 7, 35.00),
        (18, 1009, 8, 4, 42.00),
        (19, 1010, 1, 2, 1400.00),
        (20, 1010, 5, 3, 150.00),
        (21, 1011, 4, 5, 480.00),
        (22, 1011, 3, 2, 220.00),
        (23, 1012, 6, 20, 18.00),
        (24, 1012, 8, 5, 42.00),
        (25, 1013, 7, 3, 310.00),
        (26, 1013, 2, 10, 35.00),
        (27, 1014, 1, 3, 1400.00),
        (28, 1014, 4, 2, 480.00),
        (29, 1015, 5, 4, 150.00),
        (30, 1015, 6, 15, 18.00),
    ]

    cursor.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?)", customers)
    cursor.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", products)
    cursor.executemany("INSERT INTO orders VALUES (?, ?, ?, ?)", orders)
    cursor.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)", order_items)

    conn.commit()
    conn.close()


def get_database_schema(db_path: str) -> str:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    tables = cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()

    lines: list[str] = []
    for (table_name,) in tables:
        lines.append(f"Table: {table_name}")
        columns = cursor.execute(f"PRAGMA table_info({table_name})").fetchall()
        for column in columns:
            _, name, data_type, not_null, _, pk = column
            parts = [name, data_type]
            if pk:
                parts.append("PRIMARY KEY")
            if not_null:
                parts.append("NOT NULL")
            lines.append(f"  - {' '.join(parts)}")
        lines.append("")

    conn.close()
    return "\n".join(lines).strip()


def is_safe_select_query(sql_query: str) -> tuple[bool, str]:
    normalized = sql_query.strip()
    if not normalized:
        return False, "The SQL query is empty."

    if normalized.endswith(";"):
        normalized = normalized[:-1].strip()

    if not normalized.upper().startswith("SELECT"):
        return False, "Only SELECT queries are allowed."

    for pattern in BLOCKED_SQL_PATTERNS:
        if re.search(pattern, normalized, flags=re.IGNORECASE):
            return False, "The SQL query contains a blocked SQL operation."

    if ";" in normalized:
        return False, "Only a single SELECT statement is allowed."

    return True, ""


def execute_read_only_query(db_path: str, sql_query: str) -> tuple[list[dict], str]:
    is_safe, safety_error = is_safe_select_query(sql_query)
    if not is_safe:
        return [], safety_error

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row

    try:
        cursor = conn.execute(sql_query)
        rows = cursor.fetchall()
        result = [dict(row) for row in rows]
        return result, ""
    except sqlite3.Error as exc:
        return [], str(exc)
    finally:
        conn.close()


def preview_rows(rows: Iterable[dict], limit: int = 5) -> list[dict]:
    preview = list(rows)[:limit]
    return preview
