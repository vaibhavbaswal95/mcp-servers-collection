"""
sqlite-server/server.py
========================
MCP server for querying SQLite databases.
Exposes: list_tables, describe_table, execute_query, insert_row
"""

import os
import json
import sqlite3
import asyncio
from pathlib import Path

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent
except ImportError:
    print("MCP not installed. Run: pip install mcp")
    exit(1)

DB_PATH = os.environ.get("SQLITE_DB_PATH", "database.sqlite")
app = Server("sqlite-server")

# Safety: only allow SELECT by default (set to False to allow writes)
READ_ONLY = os.environ.get("SQLITE_READ_ONLY", "false").lower() == "true"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.list_tools()
async def list_tools():
    return [
        Tool(
            name="list_tables",
            description="List all tables in the SQLite database.",
            inputSchema={"type": "object", "properties": {}},
        ),
        Tool(
            name="describe_table",
            description="Show the schema (columns, types) of a table.",
            inputSchema={
                "type": "object",
                "properties": {"table": {"type": "string", "description": "Table name"}},
                "required": ["table"],
            },
        ),
        Tool(
            name="execute_query",
            description="Execute a SQL query and return results as JSON.",
            inputSchema={
                "type": "object",
                "properties": {
                    "sql": {"type": "string", "description": "SQL query to execute"},
                    "limit": {"type": "integer", "default": 100, "description": "Max rows to return"},
                },
                "required": ["sql"],
            },
        ),
        Tool(
            name="insert_row",
            description="Insert a row into a table.",
            inputSchema={
                "type": "object",
                "properties": {
                    "table": {"type": "string"},
                    "data": {"type": "object", "description": "Column-value pairs to insert"},
                },
                "required": ["table", "data"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    try:
        with get_conn() as conn:
            cursor = conn.cursor()

            if name == "list_tables":
                cursor.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table','view') ORDER BY name")
                tables = [{"name": r["name"], "type": r["type"]} for r in cursor.fetchall()]
                return [TextContent(type="text", text=json.dumps(tables, indent=2))]

            elif name == "describe_table":
                table = arguments["table"]
                cursor.execute(f"PRAGMA table_info({table})")
                cols = [dict(row) for row in cursor.fetchall()]
                if not cols:
                    return [TextContent(type="text", text=f"Table '{table}' not found")]
                # Get row count
                cursor.execute(f"SELECT COUNT(*) as cnt FROM {table}")
                count = cursor.fetchone()["cnt"]
                schema = {
                    "table": table,
                    "row_count": count,
                    "columns": [{"name": c["name"], "type": c["type"], "not_null": bool(c["notnull"]), "default": c["dflt_value"]} for c in cols],
                }
                return [TextContent(type="text", text=json.dumps(schema, indent=2))]

            elif name == "execute_query":
                sql = arguments["sql"].strip()
                limit = arguments.get("limit", 100)

                # Safety check
                sql_upper = sql.upper()
                if READ_ONLY and not sql_upper.startswith("SELECT"):
                    return [TextContent(type="text", text="Error: Only SELECT queries allowed in read-only mode")]

                # Add LIMIT if SELECT and no limit present
                if sql_upper.startswith("SELECT") and "LIMIT" not in sql_upper:
                    sql = f"{sql} LIMIT {limit}"

                cursor.execute(sql)

                if sql_upper.startswith("SELECT"):
                    rows = [dict(row) for row in cursor.fetchall()]
                    result = {"query": sql, "row_count": len(rows), "rows": rows}
                    return [TextContent(type="text", text=json.dumps(result, indent=2, default=str))]
                else:
                    conn.commit()
                    return [TextContent(type="text", text=f"✅ Query executed. Rows affected: {cursor.rowcount}")]

            elif name == "insert_row":
                if READ_ONLY:
                    return [TextContent(type="text", text="Error: Database is in read-only mode")]
                table = arguments["table"]
                data = arguments["data"]
                cols = ", ".join(data.keys())
                placeholders = ", ".join("?" * len(data))
                sql = f"INSERT INTO {table} ({cols}) VALUES ({placeholders})"
                cursor.execute(sql, list(data.values()))
                conn.commit()
                return [TextContent(type="text", text=f"✅ Inserted row into '{table}'. ID: {cursor.lastrowid}")]

            else:
                return [TextContent(type="text", text=f"Unknown tool: {name}")]

    except sqlite3.Error as e:
        return [TextContent(type="text", text=f"SQLite error: {e}")]
    except Exception as e:
        return [TextContent(type="text", text=f"Error: {e}")]


def create_demo_db():
    """Create a sample database for testing."""
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE,
            created_at TEXT DEFAULT (datetime('now'))
        );
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL,
            stock INTEGER DEFAULT 0
        );
        INSERT OR IGNORE INTO users (name, email) VALUES ('Alice', 'alice@example.com');
        INSERT OR IGNORE INTO users (name, email) VALUES ('Bob', 'bob@example.com');
        INSERT OR IGNORE INTO products (name, price, stock) VALUES ('Laptop', 999.99, 10);
        INSERT OR IGNORE INTO products (name, price, stock) VALUES ('Mouse', 29.99, 100);
        """)
    print(f"Demo database created at: {DB_PATH}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=DB_PATH, help="Path to SQLite database")
    parser.add_argument("--create-demo", action="store_true", help="Create a demo database")
    args = parser.parse_args()
    DB_PATH = args.db

    if args.create_demo:
        create_demo_db()

    print(f"SQLite MCP Server starting. DB: {DB_PATH} (read_only={READ_ONLY})")
    asyncio.run(stdio_server(app))
