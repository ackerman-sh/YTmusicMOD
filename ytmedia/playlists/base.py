# ytmedia/playlists/base.py

import sqlite3
import time
from pathlib import Path


class BaseDB:
    def __init__(self, db_path: str):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path

    def _conn(self):
        return sqlite3.connect(
            self.db_path,
            check_same_thread=False  # REQUIRED for background threads
        )

    @staticmethod
    def now():
        return int(time.time())
