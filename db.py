"""All SQL lives here (v1: Supabase Postgres + pgvector)."""

import sqlite3
from contextlib import contextmanager

import storage

SCHEMA = """
CREATE TABLE IF NOT EXISTS collections (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS saves (
    id            INTEGER PRIMARY KEY,
    url           TEXT NOT NULL,
    source        TEXT NOT NULL,
    note          TEXT,
    status        TEXT NOT NULL DEFAULT 'queued' CHECK (status IN
                  ('queued', 'downloading', 'downloaded', 'transcribed',
                   'extracted', 'ready', 'failed')),
    error         TEXT,
    summary       TEXT,
    tags          TEXT,                                -- JSON array
    apply_prompt  TEXT,
    collection_id INTEGER REFERENCES collections(id) ON DELETE SET NULL,  -- NULL = Unsorted
    confidence    REAL,
    created_at    TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS saves_status ON saves (status, id);

CREATE TABLE IF NOT EXISTS texts (
    save_id INTEGER NOT NULL REFERENCES saves(id) ON DELETE CASCADE,
    kind    TEXT NOT NULL CHECK (kind IN ('caption', 'transcript', 'screen')),
    text    TEXT NOT NULL,
    PRIMARY KEY (save_id, kind)
);

CREATE TABLE IF NOT EXISTS links (
    id          INTEGER PRIMARY KEY,
    save_id     INTEGER NOT NULL REFERENCES saves(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL CHECK (kind IN ('repo', 'package', 'site')),
    url         TEXT NOT NULL,
    stars       INTEGER,
    last_commit TEXT,
    license     TEXT,
    UNIQUE (save_id, url)
);

-- A plain BLOB so no vector size is fixed before the embedding model is picked.
-- sqlite-vec's vec_distance_cosine() works on this column directly.
CREATE TABLE IF NOT EXISTS embeddings (
    save_id INTEGER PRIMARY KEY REFERENCES saves(id) ON DELETE CASCADE,
    vector  BLOB NOT NULL
);
"""

COLLECTIONS = [
    "UI components",
    "Animations and effects",
    "Design inspiration",
    "Prompts",
    "Libraries and tools",
    "Workflow tips",
    "Learning",
]


@contextmanager
def connect():
    """One short-lived connection; commits on success, rolls back on error."""
    conn = sqlite3.connect(storage.db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init() -> None:
    """Create tables and seed collections. Safe to run from both containers."""
    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        # Seed only an empty table, so later renames and deletes stick.
        conn.execute("BEGIN IMMEDIATE")
        if not conn.execute("SELECT 1 FROM collections LIMIT 1").fetchone():
            conn.executemany(
                "INSERT INTO collections (name) VALUES (?)",
                [(name,) for name in COLLECTIONS],
            )


def add_save(url: str, source: str, note: str | None) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO saves (url, source, note) VALUES (?, ?, ?)",
            (url, source, note),
        )
        return cur.lastrowid


def claim_next_queued() -> sqlite3.Row | None:
    """Mark the oldest queued save as downloading and return it."""
    with connect() as conn:
        rows = conn.execute(
            """UPDATE saves SET status = 'downloading', updated_at = datetime('now')
               WHERE id = (SELECT id FROM saves WHERE status = 'queued' ORDER BY id LIMIT 1)
               RETURNING id, url"""
        ).fetchall()
        return rows[0] if rows else None


def set_status(save_id: int, status: str, error: str | None = None) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE saves SET status = ?, error = ?, updated_at = datetime('now') WHERE id = ?",
            (status, error, save_id),
        )


def requeue_interrupted() -> int:
    """Put back saves left mid-download by a stopped worker (there is one worker)."""
    with connect() as conn:
        return conn.execute(
            "UPDATE saves SET status = 'queued', updated_at = datetime('now') "
            "WHERE status = 'downloading'"
        ).rowcount
