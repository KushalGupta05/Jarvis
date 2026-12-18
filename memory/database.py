import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from core.config import ROOT

DATA_DIR = ROOT / "data"


@contextmanager
def connect():
    Path(DATA_DIR).mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DATA_DIR / "jarvis.db", timeout=2)) as db:
        db.row_factory = sqlite3.Row
        with db:
            yield db


def init_db():
    with connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY, question TEXT NOT NULL, reply TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                due_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS reminders_by_due ON reminders(status, due_at);
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL,
                completed_at TEXT
            );
        """)
        if "vector" not in {row["name"] for row in db.execute("PRAGMA table_info(conversations)")}:
            db.execute("ALTER TABLE conversations ADD COLUMN vector BLOB")
