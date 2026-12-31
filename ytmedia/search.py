# ytmedia/search.py

# ytmedia/search.py

import yt_dlp
import sqlite3
import time
from pathlib import Path
from typing import List, Dict, Optional

# =====================================================
# DB (search history)
# =====================================================
BASE_DIR = Path(__file__).resolve().parents[1]
DB_DIR = BASE_DIR / "db"
DB_PATH = DB_DIR / "ytmusic.db"


def get_connection() -> sqlite3.Connection:
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


# =====================================================
# DB helpers
# =====================================================
def save_search_query(query: str):
    query = query.strip()
    if not query:
        return

    now = int(time.time())

    with get_connection() as conn:
        # 🔁 UPSERT → keeps UNIQUE + updates recency
        conn.execute(
            """
            INSERT INTO search_queries (query, last_searched_at)
            VALUES (?, ?)
            ON CONFLICT(query)
            DO UPDATE SET last_searched_at=excluded.last_searched_at
            """,
            (query, now),
        )
        conn.commit()


def get_all_search_queries() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, query, last_searched_at
            FROM search_queries
            ORDER BY last_searched_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def delete_search_query(search_id: int):
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM search_queries WHERE id=?",
            (search_id,),
        )
        conn.commit()


def clear_search_history():
    with get_connection() as conn:
        conn.execute("DELETE FROM search_queries")
        conn.commit()


# =====================================================
# YouTube Search Feed
# =====================================================
class YouTubeSearchFeed:
    """
    Lightweight YouTube search feed manager.

    - Flat yt-dlp search (fast)
    - In-memory pagination & dedup
    - Persists search queries (unique + recency)
    """

    def __init__(
        self,
        query: str,
        batch_size: int = 30,
        quiet: bool = True,
    ):
        self.query = query.strip()
        self.batch_size = batch_size
        self.page = 1
        self.exhausted = False
        self.seen_ids: set[str] = set()

        self._ydl_opts = {
            "quiet": quiet,
            "extract_flat": "in_playlist",
            "skip_download": True,
        }

        # ✅ Save query once per feed init
        save_search_query(self.query)

    # -------------------------------------------------
    # Public API
    # -------------------------------------------------
    def fetch_next(self) -> List[Dict]:
        if self.exhausted:
            return []

        limit = self.page * self.batch_size
        search = f"ytsearch{limit}:{self.query}"

        try:
            with yt_dlp.YoutubeDL(self._ydl_opts) as ydl:
                data = ydl.extract_info(search, download=False)
        except Exception:
            self.exhausted = True
            return []

        entries = data.get("entries") or []
        if not entries:
            self.exhausted = True
            return []

        results = []
        for entry in entries:
            vid = entry.get("id")
            if not vid or vid in self.seen_ids:
                continue

            self.seen_ids.add(vid)
            results.append(self._normalize(entry))

            if len(results) >= self.batch_size:
                break

        if not results:
            self.exhausted = True
            return []

        self.page += 1
        return results

    def has_more(self) -> bool:
        return not self.exhausted

    def reset(self, new_query: Optional[str] = None):
        if new_query:
            self.query = new_query.strip()
            save_search_query(self.query)

        self.page = 1
        self.exhausted = False
        self.seen_ids.clear()

    # -------------------------------------------------
    # Internal helpers
    # -------------------------------------------------
    @staticmethod
    def _normalize(entry: Dict) -> Dict:
        vid = entry.get("id")

        is_playlist = (
            entry.get("_type") == "playlist"
            or entry.get("ie_key") == "YoutubeTab"
        )

        url = (
            f"https://www.youtube.com/playlist?list={vid}"
            if is_playlist
            else f"https://youtu.be/{vid}"
        )

        return {
            "video_id": vid,
            "url": url,
            "is_playlist": bool(is_playlist),
        }
