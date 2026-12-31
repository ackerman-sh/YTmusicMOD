# ytmedia/download_queue/db.py

import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DB_DIR = BASE_DIR / "db"
DB_PATH = DB_DIR / "ytmusic.db"


def get_connection() -> sqlite3.Connection:
    """
    Runtime DB connection for download queue.
    Assumes schema is already initialized via db_init.py
    """
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = None

    try:
        conn = sqlite3.connect(
            DB_PATH,
            check_same_thread=False,
            timeout=30
        )
        conn.row_factory = sqlite3.Row

        # Pragmas (safe to run every time)
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 30000;")

        return conn

    except sqlite3.Error as e:
        if conn:
            conn.close()
        raise RuntimeError(f"Download DB connection failed: {e}") from e
