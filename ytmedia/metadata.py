# ytmeta/metadata.py

from concurrent.futures import ThreadPoolExecutor
from yt_dlp import YoutubeDL
import sqlite3
import json
import re
from pathlib import Path
from typing import Optional, Iterable


# =====================================================
# Silent yt-dlp logger
# =====================================================

class _SilentLogger:
    def debug(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


# =====================================================
# DB CONFIG (NO INIT HERE)
# =====================================================

DB_PATH = Path("db") / "ytmusic.db"
DB_PATH.parent.mkdir(exist_ok=True)


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(
        DB_PATH,
        timeout=30,
        check_same_thread=False
    )
    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA busy_timeout = 30000;")

    return conn


# =====================================================
# VIDEO ID HELPERS
# =====================================================

_VIDEO_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{11}$")


def is_valid_video_id(v_id: str) -> bool:
    return bool(_VIDEO_ID_RE.match(v_id))


def extract_video_id(value: str) -> Optional[str]:
    value = value.strip()

    if is_valid_video_id(value):
        return value

    try:
        ydl = YoutubeDL({
            "quiet": True,
            "no_warnings": True,
            "logger": _SilentLogger(),
        })
        info = ydl.extract_info(value, download=False)
        return info.get("id")
    except Exception:
        return None


# =====================================================
# CORE METADATA FETCHER (SERVER HIT)
# =====================================================

def _fetch_metadata_from_server(video_id_or_url: str) -> dict:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "logger": _SilentLogger(),
    }

    info = YoutubeDL(ydl_opts).extract_info(video_id_or_url, download=False)

    video_id = info.get("id")
    uploader_id = info.get("uploader_id")
    channel_id = info.get("channel_id") or uploader_id

    is_short = (
        info.get("is_short")
        if info.get("is_short") is not None
        else (info.get("duration", 9999) <= 60)
    )

    thumbnail = (
        info.get("thumbnail")
        or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
    )

    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",

        "title": info.get("title"),
        "categories": info.get("categories", []),

        "channel_name": info.get("channel"),
        "channel_id": channel_id,
        "channel_url": f"https://www.youtube.com/channel/{channel_id}" if channel_id else "",

        "views": info.get("view_count"),
        "like_count": info.get("like_count"),
        "duration": info.get("duration"),
        "upload_date": info.get("upload_date"),

        "thumbnail": thumbnail,

        "is_short": is_short,
        "age_restricted": info.get("age_limit", 0) >= 18,
    }


# =====================================================
# DB HELPERS
# =====================================================

def _row_to_meta(row: sqlite3.Row) -> dict:
    return {
        "video_id": row["video_id"],
        "url": row["url"],
        "title": row["title"],
        "categories": json.loads(row["categories"]),

        "channel_name": row["channel_name"],
        "channel_id": row["channel_id"],
        "channel_url": row["channel_url"],

        "views": row["views"],
        "like_count": row["like_count"],
        "duration": row["duration"],
        "upload_date": row["upload_date"],

        "thumbnail": row["thumbnail"],
        "is_short": bool(row["is_short"]),
        "age_restricted": bool(row["age_restricted"]),
    }


# =====================================================
# PUBLIC API — READ
# =====================================================

def get_metadata(video_id_or_url: str) -> Optional[dict]:
    video_id = extract_video_id(video_id_or_url)
    if not video_id:
        return None

    conn = _get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM video_meta WHERE video_id=?",
            (video_id,)
        ).fetchone()

        if row:
            return _row_to_meta(row)

        meta = _fetch_metadata_from_server(video_id)
        save_metadata(meta)
        return meta

    finally:
        conn.close()


def get_metadata_batch(values: Iterable[str]) -> dict[str, dict]:
    video_ids = list({
        extract_video_id(v)
        for v in values
        if extract_video_id(v)
    })

    if not video_ids:
        return {}

    placeholders = ",".join("?" * len(video_ids))

    conn = _get_connection()
    try:
        rows = conn.execute(
            f"SELECT * FROM video_meta WHERE video_id IN ({placeholders})",
            video_ids
        ).fetchall()

        cached = {r["video_id"]: _row_to_meta(r) for r in rows}

        for vid in video_ids:
            if vid not in cached:
                meta = _fetch_metadata_from_server(vid)
                save_metadata(meta)
                cached[vid] = meta

        return cached

    finally:
        conn.close()


def get_all_saved_metadata() -> list[dict]:
    conn = _get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM video_meta ORDER BY fetched_at DESC"
        ).fetchall()
        return [_row_to_meta(r) for r in rows]
    finally:
        conn.close()


# =====================================================
# PUBLIC API — WRITE / CLEANUP
# =====================================================

def save_metadata(meta: dict) -> None:
    conn = _get_connection()
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO video_meta (
                video_id, url, title, categories,
                channel_name, channel_id, channel_url,
                views, like_count, duration, upload_date,
                thumbnail, is_short, age_restricted, fetched_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, strftime('%s','now'))
            """,
            (
                meta["video_id"],
                meta["url"],
                meta["title"],
                json.dumps(meta.get("categories", [])),
                meta["channel_name"],
                meta["channel_id"],
                meta["channel_url"],
                meta["views"],
                meta["like_count"],
                meta["duration"],
                meta["upload_date"],
                meta["thumbnail"],
                int(meta["is_short"]),
                int(meta["age_restricted"]),
            )
        )
        conn.commit()
    finally:
        conn.close()

MAX_META_DB_BYTES = 50 * 1024 * 1024   # 50 MB (tweak as you like)


def _db_size_bytes() -> int:
    return DB_PATH.stat().st_size if DB_PATH.exists() else 0


def delete_old_half_metadata() -> int:
    conn = _get_connection()
    try:
        total = conn.execute(
            "SELECT COUNT(*) FROM video_meta"
        ).fetchone()[0]

        if total <= 1:
            return 0

        delete_count = total // 2

        conn.execute(
            """
            DELETE FROM video_meta
            WHERE video_id IN (
                SELECT video_id
                FROM video_meta
                ORDER BY fetched_at ASC
                LIMIT ?
            )
            """,
            (delete_count,)
        )
        conn.commit()

    finally:
        conn.close()

    if _db_size_bytes() > MAX_META_DB_BYTES:
        conn = _get_connection()
        try:
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.execute("VACUUM")
        finally:
            conn.close()


    return delete_count


def clear_metadata() -> None:
    conn = _get_connection()
    try:
        conn.execute("DELETE FROM video_meta")
        conn.commit()

        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

        conn.execute("VACUUM")

    finally:
        conn.close()



# =====================================================
# STORAGE SIZE (HUMAN-READABLE)
# =====================================================

def get_meta_storage_size() -> dict:
    """
    Returns DB size with ONE correct human-readable value.
    """
    if not DB_PATH.exists():
        return {"bytes": 0, "human": "0 B"}

    size = DB_PATH.stat().st_size

    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024:
            return {
                "bytes": DB_PATH.stat().st_size,
                "human": f"{size:.0f} {unit}"
            }
        size /= 1024

    return {"bytes": DB_PATH.stat().st_size, "human": "Huge 😅"}


# =====================================================
# ASYNC / FEED API
# =====================================================

_META_EXECUTOR = ThreadPoolExecutor(max_workers=6)
_ACTIVE_META_JOBS = {}



def start_metadata_fetch(video_id_or_url: str) -> int:
    future = _META_EXECUTOR.submit(get_metadata, video_id_or_url)
    job_id = id(future)
    _ACTIVE_META_JOBS[job_id] = future
    return job_id


def start_metadata_fetch_batch(values: list[str]) -> list[int]:
    return [start_metadata_fetch(v) for v in values]


def is_metadata_ready(job_id: int) -> bool:
    future = _ACTIVE_META_JOBS.get(job_id)
    return future.done() if future else True


def wait_metadata(job_id: int) -> Optional[dict]:
    future = _ACTIVE_META_JOBS.pop(job_id, None)
    return future.result() if future else None
