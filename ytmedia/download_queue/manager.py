# ytmedia/download_queue/manager.py

import time
import threading
from pathlib import Path
from typing import Optional

from ytmedia.downloader import (
    start_simple_download,
    pause_download,
    is_downloading,
    SIMPLE_MAX_WORKERS,
)
from ytmedia.download_queue.db import get_connection


PROGRESS_INTERVAL = 2
CLEANUP_INTERVAL = 3600
CANCEL_CLEANUP_AFTER = 24 * 3600


class DownloadQueueManager:
    def __init__(self):
        self._stop_event = threading.Event()
        self._wake_scheduler = threading.Event()  # Instantly wakes the dispatcher

        self._scheduler_thread = threading.Thread(
            target=self._scheduler_loop, daemon=True
        )
        self._progress_thread = threading.Thread(
            target=self._progress_loop, daemon=True
        )
        self._cleanup_thread = threading.Thread(
            target=self._cleanup_loop, daemon=True
        )

    # =====================================================
    # Lifecycle
    # =====================================================
    def start(self):
        self._scheduler_thread.start()
        self._progress_thread.start()
        self._cleanup_thread.start()

    def stop(self):
        self._stop_event.set()
        self._wake_scheduler.set()  # Wake it up so it can exit cleanly
        
        # Kill all running downloads
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, video_id, intent
                FROM downloads
                WHERE download_status='downloading'
                """
            ).fetchall()
        
            for row in rows:
                pause_download(row["video_id"], row["intent"])
                conn.execute(
                    """
                    UPDATE downloads
                    SET download_status='paused',
                        updated_at=?
                    WHERE id=?
                    """,
                    (int(time.time()), row["id"]),
                )
        
            conn.commit()
    
    # =====================================================
    # Public API
    # =====================================================
    def enqueue(self, *, video_id: str, intent: str, format_id: Optional[str] = None) -> int:
        now = int(time.time())

        with get_connection() as conn:
            # 🔒 Dedup check
            existing = conn.execute(
                """
                SELECT id FROM downloads
                WHERE video_id=?
                  AND intent=?
                  AND download_status IN ('queued','downloading','paused')
                """,
                (video_id, intent),
            ).fetchone()

            if existing:
                # Already queued / running / paused → return existing ID
                return existing["id"]

            # Safe to insert
            cur = conn.execute(
                """
                INSERT INTO downloads (
                    video_id, intent, format_id,
                    download_status, file_status,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, 'queued', 'deleted', ?, ?)
                """,
                (video_id, intent, format_id, now, now),
            )
            conn.commit()
            
            # 🚀 Instantly wake the scheduler to start the download
            self._wake_scheduler.set()
            
            return cur.lastrowid

    def pause(self, download_id: int):
        with get_connection() as conn:
            row = conn.execute(
                "SELECT video_id, intent FROM downloads WHERE id=? AND download_status='downloading'",
                (download_id,),
            ).fetchone()

            if not row:
                return

            pause_download(row["video_id"], row["intent"])

            conn.execute(
                """
                UPDATE downloads
                SET download_status='paused',
                    updated_at=?
                WHERE id=?
                """,
                (int(time.time()), download_id),
            )
            conn.commit()

    def resume(self, download_id: int):
        with get_connection() as conn:
            conn.execute(
                """
                UPDATE downloads
                SET download_status='queued',
                    updated_at=?
                WHERE id=? AND download_status='paused'
                """,
                (int(time.time()), download_id),
            )
            conn.commit()
        
        # 🚀 Instantly wake the scheduler to pick up the resumed job
        self._wake_scheduler.set()

    def cancel(self, download_id: int):
        with get_connection() as conn:
            row = conn.execute(
                "SELECT video_id, intent FROM downloads WHERE id=?",
                (download_id,),
            ).fetchone()

            if row:
                pause_download(row["video_id"], row["intent"])

            conn.execute(
                """
                UPDATE downloads
                SET download_status='cancelled',
                    cancelled_at=?,
                    updated_at=?
                WHERE id=?
                """,
                (int(time.time()), int(time.time()), download_id),
            )
            conn.commit()
    
    def delete(self, download_id: int):
        """
        Hard delete:
        - stop download if running
        - delete files immediately
        - reset progress & file state
        """
        with get_connection() as conn:
            row = conn.execute(
                """
                SELECT video_id, intent, file_location, file_name
                FROM downloads
                WHERE id=?
                """,
                (download_id,),
            ).fetchone()

            if not row:
                return

            # Kill yt-dlp if running (safe even if not)
            pause_download(row["video_id"], row["intent"])

            final_path = Path(row["file_location"] or "") / (row["file_name"] or "")
            part_path = final_path.with_suffix(final_path.suffix + ".part")

            for p in (final_path, part_path):
                if p.exists():
                    try:
                        p.unlink()
                    except Exception:
                        pass

            conn.execute(
                """
                UPDATE downloads
                SET
                    download_status='cancelled',
                    file_status='deleted',
                    progress=0,
                    current_filesize=0,
                    updated_at=?
                WHERE id=?
                """,
                (int(time.time()), download_id),
            )
            conn.commit()

    # =====================================================
    # Scheduler
    # =====================================================
    def _scheduler_loop(self):
        while not self._stop_event.is_set():
            try:
                self._reconcile_orphans()
                self._dispatch()
            except Exception:
                pass
            
            # Wait until a job is queued/resumed, or wake up every 5s as a fallback
            self._wake_scheduler.wait(timeout=5.0)
            self._wake_scheduler.clear()

    def _dispatch(self):
        with get_connection() as conn:
            running = conn.execute(
                "SELECT COUNT(*) FROM downloads WHERE download_status='downloading'"
            ).fetchone()[0]

            slots = SIMPLE_MAX_WORKERS - running
            if slots <= 0:
                return

            rows = conn.execute(
                """
                SELECT * FROM downloads
                WHERE download_status='queued'
                ORDER BY created_at ASC
                LIMIT ?
                """,
                (slots,),
            ).fetchall()

            for row in rows:
                self._start_job(conn, row)

    def _start_job(self, conn, row):
        result = start_simple_download(
            video_id=row["video_id"],
            intent=row["intent"],
            format_id=row["format_id"],
        )

        conn.execute(
            """
            UPDATE downloads
            SET
                title=?,
                resolution=?,
                file_location=?,
                file_name=?,
                thumb_path=?,
                expected_filesize=?,
                duration=?,
                views=?,
                like_count=?,
                channel_name=?,
                channel_id=?,
                channel_url=?,
                download_status='downloading',
                file_status='partial-present',
                updated_at=?
            WHERE id=?
            """,
            (
                result["title"],
                result["resolution"],
                result["file_dir"],
                result["file_name"],
                result["thumb_path"],
                result["filesize"],
                result["duration"],
                result["views"],
                result["like_count"],
                result["channel_name"],
                result["channel_id"],
                result["channel_url"],
                int(time.time()),
                row["id"],
            ),
        )
        conn.commit()

    # =====================================================
    # Progress tracking
    # =====================================================
    def _progress_loop(self):
        while not self._stop_event.is_set():
            try:
                self._update_progress()
            except Exception:
                pass
            time.sleep(PROGRESS_INTERVAL)

    def _update_progress(self):
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM downloads
                WHERE download_status='downloading'
                """
            ).fetchall()

            for row in rows:
                final_path = Path(row["file_location"] or "") / (row["file_name"] or "")
                part_path = final_path.with_suffix(final_path.suffix + ".part")

                size = 0
                file_status = "deleted"

                if final_path.exists():
                    size = final_path.stat().st_size
                    file_status = "present"
                elif part_path.exists():
                    size = part_path.stat().st_size
                    file_status = "partial-present"

                progress = 0.0
                if row["expected_filesize"]:
                    progress = min((size / row["expected_filesize"]) * 100, 100)

                new_status = row["download_status"]
                if file_status == "present" and progress >= 100:
                    new_status = "downloaded"

                conn.execute(
                    """
                    UPDATE downloads
                    SET current_filesize=?,
                        file_status=?,
                        progress=?,
                        download_status=?,
                        updated_at=?
                    WHERE id=?
                    """,
                    (size, file_status, progress, new_status, int(time.time()), row["id"]),
                )

            conn.commit()

    # =====================================================
    # Cleanup
    # =====================================================
    def _cleanup_loop(self):
        while not self._stop_event.is_set():
            try:
                self._cleanup_cancelled()
            except Exception:
                pass
            time.sleep(CLEANUP_INTERVAL)

    def _cleanup_cancelled(self):
        cutoff = int(time.time()) - CANCEL_CLEANUP_AFTER
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM downloads
                WHERE download_status='cancelled'
                  AND cancelled_at < ?
                  AND file_status != 'deleted'
                """,
                (cutoff,),
            ).fetchall()

            for row in rows:
                final_path = Path(row["file_location"]) / row["file_name"]
                part_path = final_path.with_suffix(final_path.suffix + ".part")

                for p in (final_path, part_path):
                    if p.exists():
                        try:
                            p.unlink()
                        except Exception:
                            pass

                conn.execute(
                    """
                    UPDATE downloads
                    SET file_status='deleted',
                        updated_at=?
                    WHERE id=?
                    """,
                    (int(time.time()), row["id"]),
                )

            conn.commit()

    def _reconcile_orphans(self):
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, video_id, intent
                FROM downloads
                WHERE download_status='downloading'
                  AND progress < 100
                """
            ).fetchall()

            for row in rows:
                if not is_downloading(row["video_id"], row["intent"]):
                    conn.execute(
                        """
                        UPDATE downloads
                        SET download_status='paused',
                            updated_at=?
                        WHERE id=?
                        """,
                        (int(time.time()), row["id"]),
                    )
            conn.commit()


    # =====================================================
    # READ APIs
    # =====================================================
    def get_downloads(self, status: Optional[str] = None) -> list[dict]:
        with get_connection() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM downloads WHERE download_status=? ORDER BY created_at ASC",
                    (status,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM downloads ORDER BY created_at DESC"
                ).fetchall()
            return [dict(row) for row in rows]

    def get_active_downloads(self) -> list[dict]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM downloads WHERE download_status='downloading'"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_queue(self) -> list[dict]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM downloads WHERE download_status='queued' ORDER BY created_at ASC"
            ).fetchall()
            return [dict(row) for row in rows]

    def get_progress(self, download_id: int) -> Optional[dict]:
        with get_connection() as conn:
            row = conn.execute(
                """
                SELECT progress, current_filesize, expected_filesize,
                       download_status, file_status
                FROM downloads
                WHERE id=?
                """,
                (download_id,),
            ).fetchone()
            return dict(row) if row else None