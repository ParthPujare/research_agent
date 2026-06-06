import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timedelta, timezone

from research_agent.config import settings

_local = threading.local()


def _get_conn() -> sqlite3.Connection:
    if not hasattr(_local, "conn") or _local.conn is None:
        _local.conn = sqlite3.connect(settings.database_path)
        _local.conn.row_factory = sqlite3.Row
    return _local.conn


def init_db():
    conn = _get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS sources (
            id INTEGER PRIMARY KEY,
            url TEXT UNIQUE,
            title TEXT,
            source_name TEXT,
            date TEXT,
            content TEXT,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS facts (
            id INTEGER PRIMARY KEY,
            statement TEXT,
            confidence REAL,
            source_id INTEGER,
            topic TEXT,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY,
            query TEXT,
            report TEXT,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS search_cache (
            query_hash TEXT PRIMARY KEY,
            query TEXT NOT NULL,
            results TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
    """)
    conn.commit()


def insert_source(url: str, title: str, source_name: str, date: str, content: str) -> int:
    conn = _get_conn()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "INSERT OR IGNORE INTO sources (url, title, source_name, date, content, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (url, title, source_name, date, content, now),
    )
    conn.commit()
    row = conn.execute("SELECT id FROM sources WHERE url = ?", (url,)).fetchone()
    return row["id"] if row else -1


def get_source_by_url(url: str) -> dict | None:
    conn = _get_conn()
    row = conn.execute("SELECT * FROM sources WHERE url = ?", (url,)).fetchone()
    return dict(row) if row else None


def get_all_sources() -> list[dict]:
    conn = _get_conn()
    return [dict(r) for r in conn.execute("SELECT * FROM sources").fetchall()]


def insert_fact(statement: str, confidence: float, source_id: int, topic: str):
    conn = _get_conn()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "INSERT INTO facts (statement, confidence, source_id, topic, created_at) VALUES (?, ?, ?, ?, ?)",
        (statement, confidence, source_id, topic, now),
    )
    conn.commit()


def get_facts_by_topic(topic: str) -> list[dict]:
    conn = _get_conn()
    return [
        dict(r) for r in conn.execute("SELECT * FROM facts WHERE topic = ?", (topic,)).fetchall()
    ]


def insert_report(query: str, report: str):
    conn = _get_conn()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "INSERT INTO reports (query, report, created_at) VALUES (?, ?, ?)",
        (query, report, now),
    )
    conn.commit()


def get_report_by_query(query: str) -> dict | None:
    conn = _get_conn()
    row = conn.execute(
        "SELECT * FROM reports WHERE query = ? ORDER BY created_at DESC LIMIT 1", (query,)
    ).fetchone()
    return dict(row) if row else None


def _hash_query(query: str) -> str:
    return hashlib.sha256(query.encode()).hexdigest()


def get_cached_search(query: str) -> str | None:
    conn = _get_conn()
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    row = conn.execute(
        "SELECT results FROM search_cache WHERE query_hash = ? AND created_at > ?",
        (_hash_query(query), cutoff),
    ).fetchone()
    return row["results"] if row else None


def set_cached_search(query: str, results: str):
    conn = _get_conn()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "INSERT OR REPLACE INTO search_cache (query_hash, query, results, created_at) VALUES (?, ?, ?, ?)",
        (_hash_query(query), query, results, now),
    )
    conn.commit()
