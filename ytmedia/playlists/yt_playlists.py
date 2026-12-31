# ytmedia/playlists/yt_playlists.py

import threading
import sqlite3
import yt_dlp
import re
import time
from typing import Optional, Dict
from .base import BaseDB


_PLAYLIST_ID_RE = re.compile(r"(?:list=)([a-zA-Z0-9_-]+)")


class YTPlaylistManager(BaseDB):
    def __init__(self):
        super().__init__("db/ytmusic.db")

    # =====================================================
    # PUBLIC API
    # =====================================================

    def add_playlist(self, url_or_id: str, name: Optional[str] = None) -> Dict:
        playlist_url = self._normalize_playlist_url(url_or_id)
        if not playlist_url:
            return {"ok": False, "error": "Invalid playlist URL"}

        meta = self._fetch_playlist_meta(playlist_url)
        if not meta:
            return {"ok": False, "error": "Not a valid YouTube playlist"}

        final_name = (
            name
            or meta.get("title")
            or meta.get("playlist_title")
            or "Untitled Playlist"
        ).strip()

        try:
            with self._conn() as c:
                c.execute(
                    """
                    INSERT INTO y_playlists (playlist_url, name, added_at)
                    VALUES (?, ?, ?)
                    """,
                    (playlist_url, final_name, self.now())
                )
                playlist_id = c.execute(
                    "SELECT id FROM y_playlists WHERE playlist_url=?",
                    (playlist_url,)
                ).fetchone()[0]
        except sqlite3.IntegrityError:
            return {"ok": False, "error": "Playlist already exists"}
        except Exception:
            return {"ok": False, "error": "DB error"}

        threading.Thread(
            target=self._populate_playlist,
            args=(playlist_id, playlist_url),
            daemon=True
        ).start()

        return {
            "ok": True,
            "playlist_id": playlist_id,
            "name": final_name
        }

    def remove_playlist(self, playlist_id: int) -> Dict:
        try:
            with self._conn() as c:
                c.execute("DELETE FROM yt_v_urls WHERE y_playlists_id=?", (playlist_id,))
                cur = c.execute(
                    "DELETE FROM y_playlists WHERE id=?", (playlist_id,)
                )
                if cur.rowcount == 0:
                    return {"ok": False, "error": "Playlist not found"}
            return {"ok": True}
        except Exception:
            return {"ok": False, "error": "Failed to delete playlist"}

    def rename_playlist(self, playlist_id: int, new_name: str) -> Dict:
        if not new_name.strip():
            return {"ok": False, "error": "Empty name"}

        try:
            with self._conn() as c:
                cur = c.execute(
                    "UPDATE y_playlists SET name=? WHERE id=?",
                    (new_name.strip(), playlist_id)
                )
                if cur.rowcount == 0:
                    return {"ok": False, "error": "Playlist not found"}
            return {"ok": True}
        except Exception:
            return {"ok": False, "error": "Rename failed"}

    # =====================================================
    # INTERNAL HELPERS
    # =====================================================

    def _normalize_playlist_url(self, raw: str) -> Optional[str]:
        """
        Accepts:
        - full playlist URL
        - watch URL containing list=
        - bare playlist ID
        """
        raw = raw.strip()

        # bare playlist ID
        if re.fullmatch(r"[a-zA-Z0-9_-]{10,}", raw):
            return f"https://www.youtube.com/playlist?list={raw}"

        # watch or other URL with list=
        match = _PLAYLIST_ID_RE.search(raw)
        if match:
            return f"https://www.youtube.com/playlist?list={match.group(1)}"

        # already a playlist URL
        if "youtube.com/playlist" in raw:
            return raw

        return None

    def _fetch_playlist_meta(self, playlist_url: str) -> Optional[Dict]:
        opts = {
            "quiet": True,
            "extract_flat": True,
            "skip_download": True,
        }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(playlist_url, download=False)
            if info.get("_type") != "playlist":
                return None
            return info
        except Exception:
            return None

    def _populate_playlist(self, playlist_id: int, playlist_url: str):
        """
        Uses flat-playlist extraction (stable & fast).
        Retries lightly for network issues.
        """
        opts = {
            "quiet": True,
            "extract_flat": True,
            "skip_download": True,
        }

        info = None
        for _ in range(3):
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(playlist_url, download=False)
                break
            except Exception:
                time.sleep(2)

        if not info:
            return

        entries = info.get("entries") or []
        if not entries:
            return

        try:
            with self._conn() as c:
                for e in entries:
                    vid = e.get("id")
                    if not vid:
                        continue
                    c.execute(
                        """
                        INSERT OR IGNORE INTO yt_v_urls (y_playlists_id, v_id)
                        VALUES (?, ?)
                        """,
                        (playlist_id, vid)
                    )
        except Exception:
            return

    def list_playlists(self):
        try :
            with self._conn() as c:
                rows = c.execute(
                    "SELECT id, name FROM y_playlists ORDER BY added_at DESC"
                ).fetchall()
            return rows
        except Exception:
            return []

    
    def list_videos(self, playlist_id: int) -> list[str]:
        try:
            with self._conn() as c:
                rows = c.execute(
                    """
                    SELECT v_id
                    FROM yt_v_urls
                    WHERE y_playlists_id=?
                    ORDER BY id DESC
                    """,
                    (playlist_id,)
                ).fetchall()
            return [r[0] for r in rows]
        except Exception:
            return []
