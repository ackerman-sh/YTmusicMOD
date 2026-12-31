# ytmedia/playlists/liked_songs.py

import sqlite3
import random
from typing import List, Dict, Tuple
from .base import BaseDB


class LikedSongsManager(BaseDB):
    def __init__(self):
        super().__init__("db/ytmusic.db")

        # in-memory session state
        self._cache_key: Tuple[int, ...] | None = None
        self._sequence: List[str] = []
        self._cursor: int = 0

    # =====================================================
    # CRUD
    # =====================================================

    def like(self, video_id: str, tier: int = 2) -> Dict:
        if tier not in (1, 2, 3):
            return {"ok": False, "error": "Invalid tier"}

        try:
            with self._conn() as c:
                c.execute(
                    """
                    INSERT OR REPLACE INTO liked_songs
                    (v_id, like_tier, is_last_played)
                    VALUES (?, ?, 0)
                    """,
                    (video_id, tier)
                )
            self._invalidate_cache()
            return {"ok": True}
        except Exception:
            return {"ok": False, "error": "Like failed"}

    def unlike(self, video_id: str) -> Dict:
        try:
            with self._conn() as c:
                c.execute(
                    "DELETE FROM liked_songs WHERE v_id=?",
                    (video_id,)
                )
            self._invalidate_cache()
            return {"ok": True}
        except Exception:
            return {"ok": False, "error": "Unlike failed"}

    def set_tier(self, video_id: str, tier: int) -> Dict:
        if tier not in (1, 2, 3):
            return {"ok": False, "error": "Invalid tier"}

        try:
            with self._conn() as c:
                cur = c.execute(
                    """
                    UPDATE liked_songs
                    SET like_tier=?
                    WHERE v_id=?
                    """,
                    (tier, video_id)
                )
                if cur.rowcount == 0:
                    return {"ok": False, "error": "Not liked"}
            self._invalidate_cache()
            return {"ok": True}
        except Exception:
            return {"ok": False, "error": "Update failed"}

    def mark_last_played(self, video_id: str):
        try:
            with self._conn() as c:
                c.execute(
                    "UPDATE liked_songs SET is_last_played=0"
                )
                c.execute(
                    """
                    UPDATE liked_songs
                    SET is_last_played=1
                    WHERE v_id=?
                    """,
                    (video_id,)
                )
            self._invalidate_cache()
        except Exception:
            pass

    # =====================================================
    # QUEUE ENGINE
    # =====================================================

    def next_batch(self, tiers: List[int], count: int = 5) -> List[str]:
        key = tuple(sorted(tiers))

        if key != self._cache_key:
            self._rebuild_sequence(key)

        if not self._sequence:
            return []

        start = self._cursor
        end = start + count
        batch = self._sequence[start:end]

        self._cursor = end
        return batch

    # =====================================================
    # INTERNALS
    # =====================================================

    def _rebuild_sequence(self, key: Tuple[int, ...]):
        self._cache_key = key
        self._cursor = 0

        if not key:
            self._sequence = []
            return

        with self._conn() as c:
            rows = c.execute(
                f"""
                SELECT v_id, like_tier, is_last_played
                FROM liked_songs
                WHERE like_tier IN ({",".join("?" * len(key))})
                """,
                key
            ).fetchall()

        if not rows:
            self._sequence = []
            return

        last_played = [r[0] for r in rows if r[2] == 1]

        tier1 = [r[0] for r in rows if r[1] == 1 and r[2] == 0]
        tier2 = [r[0] for r in rows if r[1] == 2 and r[2] == 0]
        tier3 = [r[0] for r in rows if r[1] == 3 and r[2] == 0]

        random.shuffle(tier1)
        random.shuffle(tier2)
        random.shuffle(tier3)

        self._sequence = (
            last_played
            + tier1
            + tier2
            + tier3
        )

    def _invalidate_cache(self):
        self._cache_key = None
        self._sequence = []
        self._cursor = 0

    def debug_list(self):
        try :
            with self._conn() as c:
                rows = c.execute(
                    "SELECT v_id, like_tier, is_last_played FROM liked_songs"
                ).fetchall()
            return rows
        except Exception:
            return []