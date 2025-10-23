import sqlite3
import json
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "runs.db")

def _connect():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = _connect()
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT DEFAULT (datetime('now')),
        company_name TEXT,
        website TEXT,
        offer TEXT,
        subject TEXT,
        body_markdown TEXT,
        sources_json TEXT,
        cost_json TEXT
    )""")
    conn.commit()
    conn.close()

def add_run(company_name: str, website: str | None, offer: str | None,
            subject: str, body_markdown: str, sources: list[str], cost: dict) -> int:
    conn = _connect()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO runs (company_name, website, offer, subject, body_markdown, sources_json, cost_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (company_name, website, offer, subject, body_markdown, json.dumps(sources or []), json.dumps(cost or {}))
    )
    conn.commit()
    run_id = cur.lastrowid
    conn.close()
    return run_id

def get_run(run_id: int) -> dict | None:
    conn = _connect()
    cur = conn.cursor()
    cur.execute("SELECT id, created_at, company_name, website, offer, subject, body_markdown, sources_json, cost_json FROM runs WHERE id=?", (run_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "id": row[0],
        "created_at": row[1],
        "company_name": row[2],
        "website": row[3],
        "offer": row[4],
        "subject": row[5],
        "body_markdown": row[6],
        "sources": json.loads(row[7] or "[]"),
        "cost": json.loads(row[8] or "{}"),
    }

def list_runs(limit: int = 20) -> list[dict]:
    conn = _connect()
    cur = conn.cursor()
    cur.execute("SELECT id, created_at, company_name, website, offer, subject, body_markdown, sources_json, cost_json FROM runs ORDER BY id DESC LIMIT ?", (limit,))
    rows = cur.fetchall()
    conn.close()
    result = []
    for row in rows:
        result.append({
            "id": row[0],
            "created_at": row[1],
            "company_name": row[2],
            "website": row[3],
            "offer": row[4],
            "subject": row[5],
            "body_markdown": row[6],
            "sources": json.loads(row[7] or "[]"),
            "cost": json.loads(row[8] or "{}"),
        })
    return result
