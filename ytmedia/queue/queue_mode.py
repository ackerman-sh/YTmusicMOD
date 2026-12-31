# ytmedia/queue/queue_mode.py

from typing import Optional, List
from .play_queue import PlayQueue


class QueueMode:
    AUTOPLAY = "autoplay"
    YT_PLAYLIST = "yt_playlist"
    CUSTOM_PLAYLIST = "custom_playlist"
    LIKED_SONGS = "liked_songs"


class QueueModeController:
    """
    Decides HOW the play queue is refilled.

    This is the single brain that:
    - understands current mode
    - refills queue when it runs low
    - never duplicates logic into PlayQueue
    """

    def __init__(
        self,
        queue: PlayQueue,
        autoplay_engine,
        liked_mgr=None,
        yt_playlist_mgr=None,
        custom_playlist_mgr=None,
    ):
        self.queue = queue
        self.autoplay = autoplay_engine
        self.liked_mgr = liked_mgr
        self.yt_mgr = yt_playlist_mgr
        self.custom_mgr = custom_playlist_mgr

        self.mode: str = QueueMode.AUTOPLAY
        self.context_id: Optional[int] = None
        self.liked_tiers: List[int] = [1, 2, 3]

    # =====================================================
    # MODE SETTERS
    # =====================================================

    def set_autoplay(self):
        self.mode = QueueMode.AUTOPLAY
        self.context_id = None

    def set_yt_playlist(self, playlist_id: int):
        self.mode = QueueMode.YT_PLAYLIST
        self.context_id = playlist_id

    def set_custom_playlist(self, playlist_id: int):
        self.mode = QueueMode.CUSTOM_PLAYLIST
        self.context_id = playlist_id

    def set_liked_songs(self, tiers: List[int]):
        self.mode = QueueMode.LIKED_SONGS
        self.liked_tiers = sorted(tiers)
        self.context_id = None

    # =====================================================
    # CORE REFILL LOGIC
    # =====================================================

    def ensure_queue(self, current_video_id: Optional[str], min_left: int = 3):
        """
        Ensures the queue always has enough items.

        Call this:
        - after every `queue.next()`
        - or periodically from the player loop
        """

        if self.queue.remaining() >= min_left:
            return

        # ---------------- AUTOPLAY ----------------
        if self.mode == QueueMode.AUTOPLAY:
            if not current_video_id:
                return

            if self.queue.remaining() >= min_left:
                return
            
            seed = current_video_id
            
            while self.queue.remaining() < min_left:
                nxt = self.autoplay.get_next(seed)
                if not nxt:
                    break
                self.queue.append([nxt])
                seed = nxt
            

        # ---------------- LIKED SONGS ----------------
        elif self.mode == QueueMode.LIKED_SONGS:
            if not self.liked_mgr:
                return

            batch = self.liked_mgr.next_batch(self.liked_tiers, count=5)
            if batch:
                self.queue.append(batch)

        # ---------------- YT PLAYLIST ----------------
        elif self.mode == QueueMode.YT_PLAYLIST:
            if not self.yt_mgr or not self.context_id:
                return

            vids = self.yt_mgr.list_videos(self.context_id)
            if vids:
                self.queue.append(vids[:5])

        # ---------------- CUSTOM PLAYLIST ----------------
        elif self.mode == QueueMode.CUSTOM_PLAYLIST:
            if not self.custom_mgr or not self.context_id:
                return

            vids = self.custom_mgr.list_videos(self.context_id)
            if vids:
                self.queue.append(vids[:5])
