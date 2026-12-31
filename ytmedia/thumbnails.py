# ytmedia/thumbnails.py

import os
import requests
from .paths import DIRS

def save_thumbnail(video_id: str, url: str):
    """Downloads thumbnail as thumbs/<video_id>.jpg"""
    if not url or not video_id:
        return None

    save_path = os.path.join(DIRS["thumbs"], f"{video_id}.jpg")

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()  # catch 404, 403, etc.

        with open(save_path, "wb") as f:
            f.write(response.content)

        return save_path
    except:
        return None