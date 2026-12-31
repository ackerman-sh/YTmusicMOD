# ytmedia/__init__.py

# =========================
# Formats
# =========================
from .formats import get_yt_formats
from .format_resolver import resolve_format_id

# =========================
# Downloader
# =========================
from .downloader import (
    start_simple_download,
    start_meta_download,
    pause_download,
    is_downloading,
)

# =========================
# Metadata (DB-FIRST)
# =========================
from .metadata import (
    get_metadata,
    get_metadata_batch,
    start_metadata_fetch,
    start_metadata_fetch_batch,
    is_metadata_ready,
    wait_metadata,
    delete_old_half_metadata,
    clear_metadata,
    get_all_saved_metadata,     
    get_meta_storage_size,      
)

# =========================
# Search
# =========================
from .search import (
    YouTubeSearchFeed,
    get_all_search_queries,
    delete_search_query,
    clear_search_history,
)

# =========================
# Autoplay
# =========================
from .autoplay_engine import AutoPlayEngine

# =========================
# Playlists
# =========================
from .playlists import (
    YTPlaylistManager,
    CustomPlaylistManager,
    LikedSongsManager,
)

# =========================
# Queue (playback)
# =========================
from .queue import (
    PlayQueue,
    QueueMode,
    QueueModeController,
    QueueCoordinator,
)

# =========================
# Download Queue
# =========================
from .download_queue import DownloadQueueManager

# =========================
# DB / bootstrap
# =========================
from .db_init import init_all
init_all()

__all__ = [
    # formats
    "get_yt_formats",
    "resolve_format_id",

    # downloader
    "start_simple_download",
    "start_meta_download",
    "pause_download",
    "is_downloading",

    # metadata
    "get_metadata",
    "get_metadata_batch",
    "start_metadata_fetch",
    "start_metadata_fetch_batch",
    "is_metadata_ready",
    "wait_metadata",
    "delete_old_half_metadata",
    "clear_metadata",
    "get_all_saved_metadata",  
    "get_meta_storage_size",    

    # search
    "YouTubeSearchFeed",
    "get_all_search_queries",
    "delete_search_query",
    "clear_search_history",

    # autoplay
    "AutoPlayEngine",

    # playlists
    "YTPlaylistManager",
    "CustomPlaylistManager",
    "LikedSongsManager",

    # queues
    "PlayQueue",
    "QueueMode",
    "QueueModeController",
    "QueueCoordinator",

    # download queue
    "DownloadQueueManager",
]
