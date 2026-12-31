# ytmedia/formats.py

from yt_dlp import YoutubeDL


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

    tbr = fmt.get("tbr")  # kbps
    if tbr and duration:
        return int((tbr * 1024 / 8) * duration)

    return None


def get_yt_formats(url: str):
    ydl_opts = {
        # "cookiesfrombrowser": ("chrome",),
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "youtube_include_dash_manifest": False,
        "youtube_include_hls_manifest": True,
    }

    info = YoutubeDL(ydl_opts).extract_info(url, download=False)
    duration = info.get("duration")

    audio_map = {}
    video_map = {}

    for f in info.get("formats", []):
        ac, vc = f.get("acodec"), f.get("vcodec")
        fmt_id = f.get("format_id")

        size_bytes = _get_filesize(f, duration)

        # ---------- AUDIO ----------
        if ac and ac != "none" and (not vc or vc == "none"):
            abr = f.get("abr") or f.get("tbr")
            if not abr:
                continue

            entry = audio_map.setdefault(fmt_id, {
                "bitrate": int(abr),
                "codecs": set(),
                "exts": set(),
                "filesize": size_bytes,
            })

            entry["codecs"].add(ac)
            entry["exts"].add(f.get("ext", "?"))

        # ---------- VIDEO ----------
        if ac and ac != "none" and vc and vc != "none":
            height = f.get("height")
            if not height:
                continue

            entry = video_map.setdefault(fmt_id, {
                "height": height,
                "fps": f.get("fps", 30),
                "exts": set(),
                "filesize": size_bytes,
            })

            entry["exts"].add(f.get("ext", "mp4").upper())

    audio = []
    for fmt_id, v in audio_map.items():
        audio.append({
            "format_id": fmt_id,
            "bitrate": v["bitrate"],
            "codecs": sorted(v["codecs"]),
            "exts": sorted(v["exts"]),
            "filesize": v["filesize"],
            "filesize_human": _format_size(v["filesize"]),
            "type": "audio",
        })

    video = []
    for fmt_id, v in video_map.items():
        video.append({
            "format_id": fmt_id,
            "height": v["height"],
            "fps": v["fps"],
            "exts": sorted(v["exts"]),
            "filesize": v["filesize"],
            "filesize_human": _format_size(v["filesize"]),
            "type": "video",
        })

    # Sort by filesize (largest first)
    audio.sort(key=lambda x: x["filesize"] or 0, reverse=True)
    video.sort(key=lambda x: x["filesize"] or 0, reverse=True)

    return {
        "audio": audio,
        "video": video,
    }
