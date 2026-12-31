# ytmedia/queue/play_queue.py

from collections import deque
from typing import List, Optional, Iterable


class PlayQueue:
    """
    Playback queue manager.

    Responsibilities:
    - maintain play order
    - history navigation (prev)
    - play-next insertion
    - next-N preview
    """

    def __init__(self):
        self._queue: deque[str] = deque()
        self._history: List[str] = []
        self._cursor: int = -1   # index in history

    # =====================================================
    # LOADERS
    # =====================================================

    def load(self, sequence: Iterable[str], reset: bool = True):
        """
        Replace queue completely.
        """
        if reset:
            self.clear()

        for vid in sequence:
            self._push_unique(vid)

    def append(self, sequence: Iterable[str]):
        """
        Append items to end of queue.
        """
        for vid in sequence:
            self._push_unique(vid)

    # =====================================================
    # INSERTION
    # =====================================================

    def play_next(self, sequence: Iterable[str] | str):
        """
        Insert video(s) right after current playing item.
        First element in sequence will play next.
        """
        if isinstance(sequence, str):
            sequence = [sequence]

        temp: List[str] = []
        for vid in sequence:
            if self._is_unique(vid):
                temp.append(vid)

        for vid in reversed(temp):
            self._queue.appendleft(vid)

    # =====================================================
    # PLAYBACK
    # =====================================================

    def next(self) -> Optional[str]:
        if not self._queue:
            return None

        vid = self._queue.popleft()
        self._history.append(vid)
        self._cursor = len(self._history) - 1
        return vid

    def prev(self) -> Optional[str]:
        """
        Go back to previous track.
        Re-queues current track safely.
        """
        if self._cursor <= 0:
            return None

        current = self._history[self._cursor]
        if current not in self._queue:
            self._queue.appendleft(current)

        self._cursor -= 1
        return self._history[self._cursor]

    # =====================================================
    # PREVIEW / STATE
    # =====================================================

    def peek_next(self, n: int = 5) -> List[str]:
        return list(self._queue)[:n]

    # alias (menu/tests)
    def peek(self, n: int = 5) -> List[str]:
        return self.peek_next(n)

    def remaining(self) -> int:
        return len(self._queue)

    def needs_refill(self, threshold: int = 2) -> bool:
        return len(self._queue) < threshold

    def clear(self):
        self._queue.clear()
        self._history.clear()
        self._cursor = -1

    # =====================================================
    # INTERNAL
    # =====================================================

    def _push_unique(self, vid: Optional[str]):
        if vid and self._is_unique(vid):
            self._queue.append(vid)

    def _is_unique(self, vid: str) -> bool:
        return vid not in self._queue and vid not in self._history
