# ytmedia/format_resolver.py

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError
from typing import Dict, List, Tuple


# =====================================================
# yt-dlp setup
# =====================================================
_YDL_OPTS = {
    "quiet": True,
    "no_warnings": True,
}


# =====================================================
# Validation
# =====================================================
def _validate_video_id(video_id: str) -> None:
    if not isinstance(video_id, str) or len(video_id) != 11:
        raise ValueError("Invalid YouTube video ID (must be 11 characters)")


# =====================================================
# Info extractor
# =====================================================
def _extract_info(video_id: str) -> Dict:
    _validate_video_id(video_id)

    url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        with YoutubeDL(_YDL_OPTS) as ydl:
            return ydl.extract_info(url, download=False)
    except DownloadError as e:
        # Do NOT leak yt-dlp internals upward
        raise RuntimeError("Failed to fetch video info from YouTube") from e


# =====================================================
# AUDIO: highest quality possible
# =====================================================
def _pick_best_audio(formats: List[Dict]) -> Tuple[str, str]:
    audio = [
        f for f in formats
        if f.get("vcodec") == "none" and f.get("acodec") != "none"
    ]

    if not audio:
        raise RuntimeError("No audio-only formats available")

    # Prefer m4a for compatibility
    m4a = [f for f in audio if f.get("ext") == "m4a"]
    best = max(m4a or audio, key=lambda f: f.get("abr", 0) or 0)

    abr = int(best.get("abr") or 0)
    label = f"Audio · {abr} kbps ({best.get('ext')})"
    return best["format_id"], label


# =====================================================
# VIDEO: medium resolution, single-file (muxed)
# =====================================================
def _pick_medium_video(formats: List[Dict]) -> Tuple[str, str]:
    muxed = [
        f for f in formats
        if f.get("vcodec") != "none"
        and f.get("acodec") != "none"
        and f.get("height")
    ]

    if not muxed:
        raise RuntimeError("No muxed video formats available")

    # Prefer MP4 container
    mp4 = [f for f in muxed if f.get("ext") == "mp4"]

    # Medium resolution preference
    for target in (720, 480):
        candidates = [f for f in mp4 if f["height"] <= target]
        if candidates:
            best = max(candidates, key=lambda f: f["height"])
            label = f"Video · {best['height']}p ({best.get('ext')})"
            return best["format_id"], label

    # Fallback: best available muxed format
    best = max(muxed, key=lambda f: f["height"])
    label = f"Video · {best['height']}p ({best.get('ext')})"
    return best["format_id"], label


# =====================================================
# PUBLIC API
# =====================================================
def resolve_format_id(video_id: str, intent: str) -> Tuple[str, str]:
    """
    Resolve yt-dlp format_id + human-readable label.

    Args:
        video_id: YouTube video ID
        intent: 'a' (audio) or 'v' (video)

    Returns:
        (format_id, label)
    """
    if intent not in ("a", "v"):
        raise ValueError("intent must be 'a' (audio) or 'v' (video)")

    info = _extract_info(video_id)
    formats = info.get("formats") or []

    if not formats:
        raise RuntimeError("No formats returned by yt-dlp")

    if intent == "a":
        return _pick_best_audio(formats)

    return _pick_medium_video(formats)
