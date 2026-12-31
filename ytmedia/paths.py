# ytmedia/paths.py


import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))

DIRS = {
    "cache_a": os.path.join(ROOT, "cache", "a"),
    "cache_v": os.path.join(ROOT, "cache", "v"),
    "down_a":  os.path.join(ROOT, "downloads", "a"),
    "down_v":  os.path.join(ROOT, "downloads", "v"),
    "thumbs":  os.path.join(ROOT, "thumbs")
}

# Create folders if missing
for d in DIRS.values():
    os.makedirs(d, exist_ok=True)


def downloads_folder(is_audio: bool):
    return DIRS["down_a"] if is_audio else DIRS["down_v"]


def cache_folder(is_audio: bool):
    return DIRS["cache_a"] if is_audio else DIRS["cache_v"]
