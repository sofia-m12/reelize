import json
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
    tags          TEXT,
    apply_prompt  TEXT,
    collection_id INTEGER REFERENCES collections(id) ON DELETE SET NULL,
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

CREATE TABLE IF NOT EXISTS items (
    id          INTEGER PRIMARY KEY,
    save_id     INTEGER NOT NULL REFERENCES saves(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL CHECK (kind IN ('repo', 'library', 'framework', 'tool', 'site')),
    name        TEXT NOT NULL,
    url         TEXT,
    stars       INTEGER,
    last_commit TEXT,
    license     TEXT,
    UNIQUE (save_id, name)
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
    conn = sqlite3.connect(storage.db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init() -> None:
    with connect() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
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


def add_text(save_id: int, kind: str, text: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO texts (save_id, kind, text) VALUES (?, ?, ?)",
            (save_id, kind, text),
        )


def get_save(save_id: int) -> sqlite3.Row | None:
    with connect() as conn:
        return conn.execute("SELECT * FROM saves WHERE id = ?", (save_id,)).fetchone()


def get_text(save_id: int, kind: str) -> str | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT text FROM texts WHERE save_id = ? AND kind = ?", (save_id, kind)
        ).fetchone()
        return row["text"] if row else None


def claim_next_queued() -> sqlite3.Row | None:
    with connect() as conn:
        rows = conn.execute(
            """UPDATE saves SET status = 'downloading', updated_at = datetime('now')
               WHERE id = (SELECT id FROM saves WHERE status = 'queued' ORDER BY id LIMIT 1)
               RETURNING id, url, source"""
        ).fetchall()
        return rows[0] if rows else None


def collection_names() -> list[str]:
    with connect() as conn:
        return [row["name"] for row in conn.execute("SELECT name FROM collections ORDER BY id")]


def save_extraction(
    save_id: int, summary: str, tags: list[str], collection: str, items: list[dict]
) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE saves SET summary = ?, tags = ?, "
            "collection_id = (SELECT id FROM collections WHERE name = ?) WHERE id = ?",
            (summary, json.dumps(tags), collection, save_id),
        )
        conn.execute("DELETE FROM items WHERE save_id = ?", (save_id,))
        conn.executemany(
            "INSERT OR IGNORE INTO items (save_id, kind, name, url) VALUES (?, ?, ?, ?)",
            [(save_id, item["kind"], item["name"], item["url"]) for item in items],
        )


def get_collection(save_id: int) -> str | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT c.name FROM saves s JOIN collections c ON c.id = s.collection_id "
            "WHERE s.id = ?",
            (save_id,),
        ).fetchone()
        return row["name"] if row else None


def get_items(save_id: int) -> list[sqlite3.Row]:
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM items WHERE save_id = ? ORDER BY id", (save_id,)
        ).fetchall()


def set_repo_details(item_id: int, stars: int, last_commit: str, license: str | None) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE items SET stars = ?, last_commit = ?, license = ? WHERE id = ?",
            (stars, last_commit, license, item_id),
        )


def delete_item(item_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM items WHERE id = ?", (item_id,))


def next_with_status(statuses: list[str]) -> sqlite3.Row | None:
    marks = ", ".join("?" * len(statuses))
    with connect() as conn:
        return conn.execute(
            f"SELECT * FROM saves WHERE status IN ({marks}) "
            "ORDER BY error IS NOT NULL, updated_at, id LIMIT 1",
            statuses,
        ).fetchone()


def set_status(save_id: int, status: str, error: str | None = None) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE saves SET status = ?, error = ?, updated_at = datetime('now') WHERE id = ?",
            (status, error, save_id),
        )


def requeue_interrupted() -> int:
    with connect() as conn:
        return conn.execute(
            "UPDATE saves SET status = 'queued', updated_at = datetime('now') "
            "WHERE status = 'downloading'"
        ).rowcount
