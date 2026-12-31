# ytmedia/queue/queue_coordinator.py

from typing import Optional, List
from .play_queue import PlayQueue
from .queue_mode import QueueModeController


class QueueCoordinator:
    """
    Single entry-point for playback queue operations.

    UI / Player / CLI should ONLY talk to this class.

    Responsibilities:
    - keep track of current playing video
    - ask controller to refill when needed
    - expose simple next / prev / peek APIs
    """

    def __init__(self, queue: PlayQueue, controller: QueueModeController):
        self.queue = queue
        self.controller = controller
        self.current_video_id: Optional[str] = None

    # =====================================================
    # STATE
    # =====================================================

    def set_current_video(self, video_id: str):
        """
        Seed the currently playing video.

        REQUIRED for autoplay to work when queue is empty.
        """
        self.current_video_id = video_id

    # =====================================================
    # PLAYBACK
    # =====================================================

    def next(self) -> Optional[str]:
        """
        Advance to next track.

        Order:
        1. Ensure queue has items (based on current video)
        2. Pop next item
        3. Update current video
        """
        # make sure queue has items BEFORE popping
        self.controller.ensure_queue(self.current_video_id)

        vid = self.queue.next()
        if vid:
            self.current_video_id = vid
        return vid

    def prev(self) -> Optional[str]:
        """
        Go back to previous track.
        """
        vid = self.queue.prev()
        if vid:
            self.current_video_id = vid
        return vid

    # =====================================================
    # INSERTION
    # =====================================================

    def play_next(self, video_id: str):
        """
        Insert a video to play immediately after current.
        """
        self.queue.play_next(video_id)

    # =====================================================
    # PREVIEW / INFO
    # =====================================================

    def peek(self, n: int = 5) -> List[str]:
        return self.queue.peek(n)

    def remaining(self) -> int:
        return self.queue.remaining()

    def clear_queue(self):
        self.queue.clear()

    # =====================================================
    # MODE SWITCHING
    # =====================================================

    def set_autoplay(self):
        self.queue.clear()
        self.controller.set_autoplay()

    def set_yt_playlist(self, playlist_id: int):
        self.queue.clear()
        self.controller.set_yt_playlist(playlist_id)

    def set_custom_playlist(self, playlist_id: int):
        self.queue.clear()
        self.controller.set_custom_playlist(playlist_id)

    def set_liked_songs(self, tiers: List[int]):
        self.queue.clear()
        self.controller.set_liked_songs(tiers)
