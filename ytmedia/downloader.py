# ytmedia/downloader.py

import os
import sys
import subprocess
import threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from yt_dlp import YoutubeDL

from .paths import downloads_folder, cache_folder
from .thumbnails import save_thumbnail
from .format_resolver import resolve_format_id


# =====================================================
# WORKER LIMITS (single source of truth)
# =====================================================
SIMPLE_MAX_WORKERS = 2
META_MAX_WORKERS = 2


# =====================================================
# EXECUTORS & STATE
# =====================================================
_simple_executor = ThreadPoolExecutor(max_workers=SIMPLE_MAX_WORKERS)
_meta_executor = ThreadPoolExecutor(max_workers=META_MAX_WORKERS)

# (video_id, intent) -> {"proc": Popen}
_active_jobs = {}
_jobs_lock = threading.Lock()  # 🔒 Thread safety for the jobs dictionary


# =====================================================
# YT-DLP BINARY SETUP
# =====================================================
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BIN_DIR = os.path.join(BASE_DIR, "bin")

if sys.platform.startswith("win"):
    YT_DLP_BIN = os.path.join(BIN_DIR, "yt-dlp.exe")
else:
    YT_DLP_BIN = os.path.join(BIN_DIR, "yt-dlp")
    try:
        os.chmod(YT_DLP_BIN, 0o755)
    except Exception:
        pass

if not os.path.exists(YT_DLP_BIN):
    raise RuntimeError("yt-dlp binary not found in ./bin/")


# =====================================================
# HELPERS
# =====================================================
def _sanitize(title: str) -> str:
    return title.replace("/", "_").replace("\\", "_")


def _best_thumb(info: dict) -> str:
    return info.get("thumbnail") or f"https://i.ytimg.com/vi/{info['id']}/hqdefault.jpg"


def _format_size(num_bytes: int | None) -> str:
    if not num_bytes:
        return "Unknown"
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def _get_filesize(fmt: dict, duration: int | None) -> int | None:
    if fmt.get("filesize"):
        return fmt["filesize"]
    if fmt.get("filesize_approx"):
        return fmt["filesize_approx"]
    tbr = fmt.get("tbr")
    if tbr and duration:
        return int((tbr * 1024 / 8) * duration)
    return None


def _job_key(video_id: str, intent: str):
    return (video_id, intent)


def _ensure_thumbnail(video_id: str, info: dict):
    return save_thumbnail(video_id, _best_thumb(info))


def _spawn_download(url: str, format_id: str, out_path: str) -> subprocess.Popen:
    cmd = [
        YT_DLP_BIN,
        "-f", format_id,
        "-o", out_path,
        "--continue",
        "--retries", "10",
        url,
    ]
    return subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,  # 🚨 Catch errors instead of hiding them
        text=True,
    )


def _monitor_process(proc: subprocess.Popen, key: tuple):
    # Wait for completion and grab any error output
    _, err = proc.communicate()
    
    # 🚨 Log to file if it crashed
    if proc.returncode != 0 and err:
        log_path = os.path.join(BASE_DIR, "yt-dlp-errors.log")
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n[{timestamp}] ERROR FOR {key}:\n{err}\n")

    # Safely remove from active jobs
    with _jobs_lock:
        _active_jobs.pop(key, None)


# =====================================================
# CORE DOWNLOAD (internal)
# =====================================================
def _start_download(
    url: str,
    intent: str,
    format_id: str,
    executor: ThreadPoolExecutor,
    out_folder_func,
) -> dict:

    info = YoutubeDL({"quiet": True, "no_warnings": True}).extract_info(
        url, download=False
    )

    video_id = info["id"]
    key = _job_key(video_id, intent)

    with _jobs_lock:
        if key in _active_jobs:
            return {"status": "blocked", "reason": "duplicate_download"}

    title_raw = info.get("title") or video_id
    title = _sanitize(title_raw)

    duration = info.get("duration")
    fmt = next(f for f in info["formats"] if f["format_id"] == format_id)
    is_audio = fmt["vcodec"] == "none"

    resolution = "audio" if is_audio else f"{fmt.get('height', 'NA')}p"

    filesize = _get_filesize(fmt, duration)
    filesize_human = _format_size(filesize)

    out_dir = out_folder_func(is_audio)
    tag = f"({fmt['acodec']})" if is_audio else f"({resolution})"
    file_name = f"{title}{tag}.{fmt['ext']}"
    out_path = os.path.join(out_dir, file_name)

    thumb_path = _ensure_thumbnail(video_id, info)

    proc = _spawn_download(url, format_id, out_path)

    with _jobs_lock:
        _active_jobs[key] = {"proc": proc}
        
    executor.submit(_monitor_process, proc, key)

    return {
        "video_id": video_id,
        "intent": intent,
        "format_id": format_id,
        "title": title_raw,
        "sanitized_title": title,
        "resolution": resolution,
        "file_path": out_path,
        "file_dir": out_dir,
        "file_name": file_name,
        "thumb_path": thumb_path,
        "is_audio": is_audio,
        "filesize": filesize,
        "filesize_human": filesize_human,
        "duration": duration,
        "views": info.get("view_count"),
        "like_count": info.get("like_count"),
        "channel_name": info.get("channel"),
        "channel_id": info.get("channel_id"),
        "channel_url": (
            f"https://www.youtube.com/channel/{info.get('channel_id')}"
            if info.get("channel_id") else ""
        ),
    }


# =====================================================
# PUBLIC: SIMPLE DOWNLOAD
# =====================================================
def start_simple_download(
    *,
    url: str | None = None,
    video_id: str | None = None,
    intent: str,
    format_id: str | None = None,
) -> dict:

    if intent not in ("a", "v"):
        raise ValueError("intent is required and must be 'a' or 'v'")

    if not url and not video_id:
        raise ValueError("Either url or video_id must be provided")

    if not url:
        url = f"https://www.youtube.com/watch?v={video_id}"

    if format_id is None:
        try:
            format_id, _ = resolve_format_id(
                video_id=video_id or url.split("v=")[-1],
                intent=intent,
            )
        except Exception as e:
            raise RuntimeError(f"Format resolution failed: {e}") from e

    return _start_download(
        url=url,
        intent=intent,
        format_id=format_id,
        executor=_simple_executor,
        out_folder_func=downloads_folder,
    )


# =====================================================
# PUBLIC: META DOWNLOAD (unchanged behavior)
# =====================================================
def start_meta_download(url: str, format_id: str) -> dict:
    return _start_download(
        url=url,
        intent="meta",
        format_id=format_id,
        executor=_meta_executor,
        out_folder_func=cache_folder,
    )


# =====================================================
# PAUSE / STATUS
# =====================================================
def pause_download(video_id: str, intent: str) -> bool:
    key = _job_key(video_id, intent)
    
    with _jobs_lock:
        job = _active_jobs.get(key)
        if not job:
            return False

        proc = job["proc"]
        if proc.poll() is None:
            proc.terminate()

        _active_jobs.pop(key, None)
        
    return True


def is_downloading(video_id: str, intent: str) -> bool:
    with _jobs_lock:
        job = _active_jobs.get(_job_key(video_id, intent))
        if not job:
            return False
        return job["proc"].poll() is None