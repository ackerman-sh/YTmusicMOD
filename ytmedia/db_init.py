# ytmedia/db_init.py

import sqlite3
from pathlib import Path

DB_DIR = Path("db")
DB_DIR.mkdir(exist_ok=True)
DB_PATH = DB_DIR / "ytmusic.db"

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        # Enable WAL mode and a 30-second busy timeout for safe concurrent writes
        conn.executescript("""
        PRAGMA journal_mode = WAL;
        PRAGMA synchronous = NORMAL;
        PRAGMA busy_timeout = 30000;
        PRAGMA foreign_keys = ON;

        -- --------------------------------------------------
        -- YouTube Playlists
        -- --------------------------------------------------
        CREATE TABLE IF NOT EXISTS y_playlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            playlist_url TEXT UNIQUE,
            name TEXT,
            added_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS yt_v_urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            y_playlists_id INTEGER,
            v_id TEXT,
            UNIQUE(y_playlists_id, v_id),
            FOREIGN KEY(y_playlists_id) REFERENCES y_playlists(id) ON DELETE CASCADE
        );

        -- --------------------------------------------------
        -- Custom Playlists
        -- --------------------------------------------------
        CREATE TABLE IF NOT EXISTS c_playlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            added_at INTEGER,
            last_edited_at INTEGER
        );
        CREATE TABLE IF NOT EXISTS custom_v_urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            c_playlists_id INTEGER,
            v_id TEXT,
            UNIQUE(c_playlists_id, v_id),
            FOREIGN KEY(c_playlists_id) REFERENCES c_playlists(id) ON DELETE CASCADE
        );

        -- --------------------------------------------------
        -- Liked Songs
        -- --------------------------------------------------
        CREATE TABLE IF NOT EXISTS liked_songs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            v_id TEXT UNIQUE,
            like_tier INTEGER NOT NULL CHECK (like_tier IN (1,2,3)),
            is_last_played INTEGER DEFAULT 0
        );

        -- --------------------------------------------------
        -- Search History
        -- --------------------------------------------------
        CREATE TABLE IF NOT EXISTS search_queries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL UNIQUE,
            last_searched_at INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_search_last_searched ON search_queries(last_searched_at);

        -- --------------------------------------------------
        -- Metadata Cache
        -- --------------------------------------------------
        CREATE TABLE IF NOT EXISTS video_meta (
            video_id TEXT PRIMARY KEY,
            url TEXT,
            title TEXT,
            categories TEXT,
            channel_name TEXT,
            channel_id TEXT,
            channel_url TEXT,
            views INTEGER,
            like_count INTEGER,
            duration INTEGER,
            upload_date INTEGER,
            thumbnail TEXT,
            is_short INTEGER,
            age_restricted INTEGER,
            fetched_at INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_video_meta_channel ON video_meta(channel_id);
        CREATE INDEX IF NOT EXISTS idx_video_meta_fetched ON video_meta(fetched_at);

        -- --------------------------------------------------
        -- Downloads
        -- --------------------------------------------------
        CREATE TABLE IF NOT EXISTS downloads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id TEXT NOT NULL,
            title TEXT,
            intent TEXT CHECK(intent IN ('a','v')) NOT NULL,
            resolution TEXT,
            format_id TEXT,
            download_status TEXT CHECK(
                download_status IN ('queued', 'downloading', 'paused', 'cancelled', 'downloaded', 'failed')
            ) NOT NULL,
            file_status TEXT CHECK(
                file_status IN ('present', 'partial-present', 'deleted')
            ) NOT NULL,
            file_location TEXT,
            file_name TEXT,
            thumb_path TEXT,
            expected_filesize INTEGER,
            current_filesize INTEGER,
            progress REAL DEFAULT 0,
            duration INTEGER,
            views INTEGER,
            like_count INTEGER,
            channel_name TEXT,
            channel_id TEXT,
            channel_url TEXT,
            created_at INTEGER NOT NULL,
            updated_at INTEGER,
            cancelled_at INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_downloads_status ON downloads(download_status);
        CREATE INDEX IF NOT EXISTS idx_downloads_created ON downloads(created_at);
        """)

# Global init
_initialized = False

def init_all():
    global _initialized
    if _initialized:
        return
    init_db()
    _initialized = True