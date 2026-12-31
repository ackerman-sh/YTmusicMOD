# ytmedia/playlists/custom_playlists.py

import sqlite3
import re
from typing import Dict, Optional, List
from .base import BaseDB


_VIDEO_ID_RE = re.compile(r"(?:v=|youtu\.be/)([a-zA-Z0-9_-]{11})")


class CustomPlaylistManager(BaseDB):
    def __init__(self):
        super().__init__("db/ytmusic.db")

    # =====================================================
    # PLAYLIST CRUD
    # =====================================================

    def create_playlist(self, name: str) -> Dict:
        name = name.strip()
        if not name:
            return {"ok": False, "error": "Empty name"}

        try:
            with self._conn() as c:
                c.execute(
                    """
                    INSERT INTO c_playlists (name, added_at, last_edited_at)
                    VALUES (?, ?, ?)
                    """,
                    (name, self.now(), self.now())
                )
                pid = c.execute(
                    "SELECT id FROM c_playlists WHERE name=?",
                    (name,)
                ).fetchone()[0]
            return {"ok": True, "playlist_id": pid}
        except sqlite3.IntegrityError:
            return {"ok": False, "error": "Playlist already exists"}
        except Exception:
            return {"ok": False, "error": "DB error"}

    def delete_playlist(self, playlist_id: int) -> Dict:
        try:
            with self._conn() as c:
                c.execute("DELETE FROM custom_v_urls WHERE c_playlists_id=?", (playlist_id,))
                cur = c.execute(
                    "DELETE FROM c_playlists WHERE id=?",
                    (playlist_id,)
                )
                if cur.rowcount == 0:
                    return {"ok": False, "error": "Playlist not found"}
            return {"ok": True}
        except Exception:
            return {"ok": False, "error": "Delete failed"}

    def rename_playlist(self, playlist_id: int, new_name: str) -> Dict:
        new_name = new_name.strip()
        if not new_name:
            return {"ok": False, "error": "Empty name"}

        try:
            with self._conn() as c:
                cur = c.execute(
                    """
                    UPDATE c_playlists
                    SET name=?, last_edited_at=?
                    WHERE id=?
                    """,
                    (new_name, self.now(), playlist_id)
                )
                if cur.rowcount == 0:
                    return {"ok": False, "error": "Playlist not found"}
            return {"ok": True}
        except sqlite3.IntegrityError:
            return {"ok": False, "error": "Name already exists"}
        except Exception:
            return {"ok": False, "error": "Rename failed"}

    # =====================================================
    # VIDEO OPS
    # =====================================================

    def add_video(self, playlist_id: int, url_or_id: str) -> Dict:
        vid = self._extract_video_id(url_or_id)
        if not vid:
            return {"ok": False, "error": "Invalid video ID"}

        try:
            with self._conn() as c:
                exists = c.execute(
                    "SELECT 1 FROM c_playlists WHERE id=?",
                    (playlist_id,)
                ).fetchone()
                if not exists:
                    return {"ok": False, "error": "Playlist not found"}

                c.execute(
                    """
                    INSERT OR IGNORE INTO custom_v_urls (c_playlists_id, v_id)
                    VALUES (?, ?)
                    """,
                    (playlist_id, vid)
                )
                c.execute(
                    """
                    UPDATE c_playlists
                    SET last_edited_at=?
                    WHERE id=?
                    """,
                    (self.now(), playlist_id)
                )
            return {"ok": True, "video_id": vid}
        except Exception:
            return {"ok": False, "error": "Add video failed"}

    def remove_video(self, playlist_id: int, url_or_id: str) -> Dict:
        vid = self._extract_video_id(url_or_id)
        if not vid:
            return {"ok": False, "error": "Invalid video ID"}

        try:
            with self._conn() as c:
                cur = c.execute(
                    """
                    DELETE FROM custom_v_urls
                    WHERE c_playlists_id=? AND v_id=?
                    """,
                    (playlist_id, vid)
                )
                if cur.rowcount == 0:
                    return {"ok": False, "error": "Video not found"}
                c.execute(
                    """
                    UPDATE c_playlists
                    SET last_edited_at=?
                    WHERE id=?
                    """,
                    (self.now(), playlist_id)
                )
            return {"ok": True}
        except Exception:
            return {"ok": False, "error": "Remove failed"}

    def list_videos(self, playlist_id: int) -> List[str]:
        try:
            with self._conn() as c:
                rows = c.execute(
                    """
                    SELECT v_id
                    FROM custom_v_urls
                    WHERE c_playlists_id=?
                    ORDER BY id DESC
                    """,
                    (playlist_id,)
                ).fetchall()
            return [r[0] for r in rows]
        except Exception:
            return []

    # =====================================================
    # HELPERS
    # =====================================================

    def _extract_video_id(self, raw: str) -> Optional[str]:
        raw = raw.strip()

        if re.fullmatch(r"[a-zA-Z0-9_-]{11}", raw):
            return raw

        m = _VIDEO_ID_RE.search(raw)
        if m and len(m.group(1)) == 11:
            return m.group(1)

        return None

    def list_playlists(self):
        try :
            with self._conn() as c:
                rows = c.execute(
                    "SELECT id, name FROM c_playlists ORDER BY last_edited_at DESC"
                ).fetchall()
            return rows
        except Exception:
            return []
