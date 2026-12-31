# ytmedia/autoplay_engine.py

import yt_dlp
import random
from collections import deque
from typing import Optional, List, Set


PHRASES = [
    "videos related to {q}",
    "music like {q}",
    "songs similar to {q}",
    "{q} music",
    "similar songs {q}",
]


class AutoPlayEngine:
    """
    Production-grade yt-dlp autoplay engine.

    - Accepts video_id OR full URL
    - Session-safe
    - Quiet mode
    - No recursion
    - Guaranteed termination
    - Returns ONLY video_id
    """

    def __init__(self):
        self.queue: deque[str] = deque()
        self.history: Set[str] = set()
        self._last_video: Optional[str] = None

        self.ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
            "skip_download": True,
        }

    # =====================================================
    # PUBLIC API
    # =====================================================

    def get_next(self, video_input: str) -> Optional[str]:
        current_vid = self._extract_video_id(video_input)
        if not current_vid:
            return None

        self._last_video = current_vid

        # Serve from queue
        while self.queue:
            vid = self.queue.popleft()
            if self._is_valid_next(vid, current_vid):
                self._mark_used(vid)
                return vid

        # Refill once
        self._refill_queue(current_vid)

        while self.queue:
            vid = self.queue.popleft()
            if self._is_valid_next(vid, current_vid):
                self._mark_used(vid)
                return vid

        return None

    def next_batch(self, n: int = 5) -> List[str]:
        """
        Batch interface for QueueCoordinator
        """
        out: List[str] = []
        base = self._last_video

        for _ in range(n):
            nxt = self.get_next(base)
            if not nxt:
                break
            out.append(nxt)
            base = nxt

        return out

    # =====================================================
    # INTERNAL
    # =====================================================

    def _refill_queue(self, current_vid: str):
        info = self._safe_extract(f"https://www.youtube.com/watch?v={current_vid}")
        if not info or not info.get("title"):
            return

        query = self._build_random_query(info["title"])
        results = self._search(query)

        picks = self._pick_diverse(results, k=2)
        for vid in picks:
            if vid != current_vid and vid not in self.history:
                self.queue.append(vid)

    def _search(self, query: str) -> List[str]:
        data = self._safe_extract(f"ytsearch10:{query}")
        if not data:
            return []

        return [e.get("id") for e in data.get("entries", []) if e.get("id")]

    def _safe_extract(self, target: str) -> Optional[dict]:
        try:
            with yt_dlp.YoutubeDL(self.ydl_opts) as ydl:
                return ydl.extract_info(target, download=False)
        except Exception:
            return None

    def _mark_used(self, vid: str):
        self.history.add(vid)
        if len(self.history) > 300:
            self.history.clear()

    def _is_valid_next(self, vid: str, current_vid: str) -> bool:
        return vid != current_vid and vid not in self.history

    # =====================================================
    # UTIL
    # =====================================================

    def _extract_video_id(self, inp: str) -> Optional[str]:
        if "/" not in inp and len(inp) >= 8:
            return inp

        info = self._safe_extract(inp)
        return info.get("id") if info else None

    # =====================================================
    # RANDOMNESS
    # =====================================================

    def _build_random_query(self, title: str) -> str:
        words = title.split()
        slices = (
            [
                " ".join(words[:2]),
                " ".join(words[:3]),
                " ".join(words[: len(words) // 2]),
                title,
            ]
            if len(words) >= 4
            else [title]
        )

        return random.choice(PHRASES).format(q=random.choice(slices))

    def _pick_diverse(self, items: List[str], k: int) -> List[str]:
        if len(items) <= k:
            return items

        n = len(items)
        parts = [items[: n // 3], items[n // 3 : 2 * n // 3], items[2 * n // 3 :]]
        pool = [random.choice(p) for p in parts if p]

        random.shuffle(pool)
        return pool[:k]
