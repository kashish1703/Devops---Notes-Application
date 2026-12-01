import os
import sqlite3
from urllib.parse import urlparse
from flask import current_app, g


def _is_postgres(db_url: str) -> bool:
    return db_url.startswith("postgres://") or db_url.startswith("postgresql://")


def get_db():
    """Return a per-request database connection for SQLite or PostgreSQL."""
    if "db" not in g:
        db_url = current_app.config["DATABASE_URL"]
        if _is_postgres(db_url):
            import psycopg2
            import psycopg2.extras

            conn = psycopg2.connect(db_url, cursor_factory=psycopg2.extras.RealDictCursor)
            g.db = conn
            g.db_backend = "postgres"
        else:
            path = db_url.replace("sqlite:///", "", 1) if db_url.startswith("sqlite:///") else db_url
            if path != ":memory:":
                parent = os.path.dirname(os.path.abspath(path))
                if parent:
                    os.makedirs(parent, exist_ok=True)
            conn = sqlite3.connect(path)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            g.db = conn
            g.db_backend = "sqlite"
    return g.db


def close_db(e=None):
    """Close the per-request database connection."""
    db = g.pop("db", None)
    g.pop("db_backend", None)
    if db is not None:
        db.close()


def execute_query(query: str, params=(), fetchone=False, fetchall=False, commit=False):
    """Execute a parameterized query uniformly across SQLite (?) and PostgreSQL (%s)."""
    conn = get_db()
    backend = getattr(g, "db_backend", "sqlite")
    sql = query.replace("?", "%s") if backend == "postgres" else query

    cur = conn.cursor()
    cur.execute(sql, params)
    result = None
    if fetchone:
        row = cur.fetchone()
        result = dict(row) if row is not None else None
    elif fetchall:
        rows = cur.fetchall()
        result = [dict(r) for r in rows]

    last_id = None
    if commit:
        if backend == "sqlite":
            last_id = cur.lastrowid
        elif "RETURNING id" in sql.upper() and result is not None:
            last_id = result.get("id")
        conn.commit()
    cur.close()
    return (result, last_id) if commit and last_id is not None else result


def insert_returning_id(query: str, params=()):
    """Insert a record and return its generated primary key across SQLite and PostgreSQL."""
    conn = get_db()
    backend = getattr(g, "db_backend", "sqlite")
    cur = conn.cursor()
    if backend == "postgres":
        sql = query.replace("?", "%s") + " RETURNING id"
        cur.execute(sql, params)
        row = cur.fetchone()
        new_id = row["id"]
    else:
        cur.execute(query, params)
        new_id = cur.lastrowid
    conn.commit()
    cur.close()
    return new_id


def init_db():
    """Initialize users and notes tables."""
    conn = get_db()
    backend = getattr(g, "db_backend", "sqlite")
    pk_def = "SERIAL PRIMARY KEY" if backend == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"
    bool_type = "BOOLEAN" if backend == "postgres" else "INTEGER"
    default_false = "FALSE" if backend == "postgres" else "0"

    statements = [
        f"""
        CREATE TABLE IF NOT EXISTS users (
            id {pk_def},
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """,
        f"""
        CREATE TABLE IF NOT EXISTS notes (
            id {pk_def},
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'General',
            is_pinned {bool_type} NOT NULL DEFAULT {default_false},
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    ]
    cur = conn.cursor()
    for stmt in statements:
        cur.execute(stmt)
    conn.commit()
    cur.close()


def check_db_health() -> bool:
    """Verify database connectivity for readiness probes."""
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        cur.close()
        return True
    except Exception:
        return False
