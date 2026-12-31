import os
import time
from pathlib import Path
from flask import Flask, send_file, abort, request, jsonify, render_template, redirect
from concurrent.futures import ThreadPoolExecutor

# Import your pristine backend!
from ytmedia import (
    DownloadQueueManager,
    AutoPlayEngine,
    PlayQueue,
    QueueModeController,
    QueueCoordinator,
    YTPlaylistManager,
    CustomPlaylistManager,
    LikedSongsManager,
    YouTubeSearchFeed,
    get_metadata,
    get_yt_formats,
    start_meta_download
)

from ytmedia.downloader import is_downloading
from ytmedia.format_resolver import resolve_format_id
from ytmedia.download_queue.db import get_connection

app = Flask(__name__)

# ==========================================
# 1. Initialize the Core Engine (Globals)
# ==========================================
dq = DownloadQueueManager()
queue = PlayQueue()
autoplay = AutoPlayEngine()

mode_ctrl = QueueModeController(
    queue=queue,
    autoplay_engine=autoplay,
    liked_mgr=LikedSongsManager(),
    yt_playlist_mgr=YTPlaylistManager(),
    custom_playlist_mgr=CustomPlaylistManager(),
)
coordinator = QueueCoordinator(queue, mode_ctrl)

# Simple memory cache for search pagination
_search_sessions = {}


# ==========================================
# 2. SEARCH & METADATA API
# ==========================================
@app.route('/api/search', methods=['GET'])
def search():
    """Search YouTube and enrich with full metadata concurrently."""
    query = request.args.get('q')
    if not query:
        return jsonify({"error": "Missing 'q' parameter"}), 400
    
    # Create or reuse a search feed for pagination
    if query not in _search_sessions:
        _search_sessions[query] = YouTubeSearchFeed(query, batch_size=15)
        
    feed = _search_sessions[query]
    raw_results = feed.fetch_next()
    
# Fast concurrent metadata fetching (Now Error-Proof!)
    def _fetch(res):
        if res.get('is_playlist'):
            return res 
            
        try:
            meta = get_metadata(res['video_id'])
            if meta:
                res.update(meta)
            else:
                raise Exception("Missing metadata")
        except Exception as e:
            # If yt-dlp hits an Age Restriction or copyright block, catch it cleanly!
            print(f"⚠️ Skipping meta for {res['video_id']}: {e}")
            res['title'] = f"{res['video_id']} [Age Restricted/Error]"
            res['channel_name'] = "Unknown"
            res['thumbnail'] = f"https://i.ytimg.com/vi/{res['video_id']}/hqdefault.jpg"
            
        return res

    # Rip through the 15 results simultaneously 
    with ThreadPoolExecutor(max_workers=10) as executor:
        enriched_results = list(executor.map(_fetch, raw_results))
    
    return jsonify({
        "query": query,
        "has_more": feed.has_more(),
        "results": enriched_results
    })

@app.route('/api/meta/<video_id>', methods=['GET'])
def get_meta(video_id):
    """Fetch all metadata for a specific video"""
    meta = get_metadata(video_id)
    if not meta:
        return jsonify({"error": "Metadata not found"}), 404
    return jsonify(meta)


# ==========================================
# FORMATS & CACHING API
# ==========================================
@app.route('/api/formats/<video_id>', methods=['GET'])
def fetch_formats(video_id):
    """Get all available audio/video formats for a track"""
    url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        formats = get_yt_formats(url)
        return jsonify(formats)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
# Create a memory map at the top of your routing section
_cache_map = {} 

@app.route('/api/cache', methods=['POST'])
def cache_for_player():
    data = request.json or {}
    video_id = data.get('video_id')
    format_id = data.get('format_id')
    
    if not video_id:
        return jsonify({"error": "Missing video_id"}), 400
        
    url = f"https://www.youtube.com/watch?v={video_id}"

    if not format_id or format_id == 'bestaudio/best':
        try:
            formats = get_yt_formats(url)
            if formats and formats.get('audio'):
                format_id = formats['audio'][0]['format_id']
        except Exception as e:
            pass # fallback to letting yt-dlp handle it

    # 1. Fire the download!
    result = start_meta_download(url, format_id)
    
    # 2. Wait for it to hit 100%
    while is_downloading(video_id, "meta"):
        time.sleep(0.5)
        
    # 3. Map it and tell the frontend to play!
    if result and 'file_path' in result:
        _cache_map[video_id] = result['file_path']

    return jsonify({"status": "ready"})


@app.route('/api/thumb/<video_id>')
def get_thumbnail(video_id):
    """Serve local thumbnail if downloaded, else fallback to YT CDN"""
    thumb_path = Path('thumbs') / f"{video_id}.jpg"
    if thumb_path.exists():
        return send_file(thumb_path)
    return redirect(f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg")


# ==========================================
# 3. DOWNLOAD QUEUE API
# ==========================================
@app.route('/api/download', methods=['POST'])
def enqueue_download():
    """Start a download. Expects JSON: {"video_id": "...", "intent": "a"}"""
    data = request.json or {}
    video_id = data.get('video_id')
    intent = data.get('intent', 'a') # Default to audio
    
    if not video_id:
        return jsonify({"error": "Missing video_id"}), 400
        
    # Queue it up! (This triggers our new threading.Event)
    download_id = dq.enqueue(video_id=video_id, intent=intent)
    
    return jsonify({
        "status": "queued",
        "download_id": download_id,
        "video_id": video_id
    })

@app.route('/api/downloads/active', methods=['GET'])
def active_downloads():
    """Get progress of currently running downloads"""
    active = dq.get_active_downloads()
    return jsonify({"active_downloads": active})


# ==========================================
# DOWNLOAD HISTORY & QUEUE API
# ==========================================
@app.route('/api/downloads', methods=['GET'])
def all_downloads():
    """
    Get download history. 
    Pass ?status=downloaded to get only completed files, 
    or ?status=queued for pending files.
    """
    status_filter = request.args.get('status')
    history = dq.get_downloads(status=status_filter)
    return jsonify({"downloads": history})

@app.route('/api/downloads/<int:download_id>', methods=['DELETE'])
def delete_download(download_id):
    """Hard delete a download and its files"""
    dq.delete(download_id)
    return jsonify({"status": "deleted", "id": download_id})


# ==========================================
# 4. PLAYBACK QUEUE API (The Coordinator)
# ==========================================
@app.route('/api/queue/current', methods=['GET'])
def current_track():
    """Get the currently playing track ID"""
    return jsonify({"current_video_id": coordinator.current_video_id})

@app.route('/api/queue/next', methods=['POST'])
def play_next_track():
    """Pop the next track from the queue (refills automatically based on mode)"""
    vid = coordinator.next()
    return jsonify({"playing_next": vid})

@app.route('/api/queue/mode', methods=['POST'])
def set_queue_mode():
    """Change the play mode. Expects JSON: {"mode": "autoplay", "seed_id": "..."}"""
    data = request.json or {}
    mode = data.get('mode')
    
    if mode == "autoplay":
        coordinator.set_autoplay()
        seed = data.get('seed_id')
        if seed:
            coordinator.set_current_video(seed)
        return jsonify({"status": "Autoplay engaged", "seed": seed})
        
    return jsonify({"error": "Unsupported mode"}), 400

@app.route('/api/queue', methods=['GET'])
def get_play_queue():
    """Returns the currently playing track and the upcoming queue"""
    return jsonify({
        "current_video_id": coordinator.current_video_id,
        "upcoming": coordinator.peek(10), # Peek at the next 10 tracks
        "mode": mode_ctrl.mode
    })

# ==========================================
# 5. THE STREAMING ROUTE
# ==========================================
@app.route('/api/stream/<intent>/<video_id>')
def stream_media(intent, video_id):
    """Strictly streams from memory map or library. NO FALLBACK SCANNER."""
    if intent not in ('a', 'v'):
        abort(400, "Intent must be 'a' or 'v'")

    # 1. STRICT MEMORY MAP CHECK (For cached instant-play files)
    if video_id in _cache_map:
        cached_file = Path(_cache_map[video_id])
        if cached_file.exists():
            print(f"🎵 [STREAMING] Playing strict mapped file: {cached_file.name}")
            return send_file(cached_file, conditional=True)

    # 2. CHECK PERMANENT LIBRARY (SQLite)
    with get_connection() as conn:
        row = conn.execute(
            "SELECT file_location, file_name, file_status FROM downloads WHERE video_id=? AND intent=?",
            (video_id, intent)
        ).fetchone()
        
    if row and row["file_status"] == "present":
        file_path = Path(row["file_location"]) / row["file_name"]
        if file_path.exists():
            print(f"🎵 [STREAMING] Playing from library: {file_path.name}")
            return send_file(file_path, conditional=True)

    print(f"❌ [STREAMING FAILED] Media not found for {video_id}")
    abort(404, "Media not found.")

# ==========================================
# 6. SYSTEM
# ==========================================
@app.route('/api/ping')
def ping():
    return jsonify({"status": "online", "message": "Backend engine is wired up to Flask!"})


# ==========================================
# FRONTEND SPA ROUTES
# ==========================================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/pages/<page_name>')
def serve_page(page_name):
    """Securely serve HTML fragments for the SPA"""
    allowed_pages = ['search', 'downloads', 'queue', 'logs']
    if page_name in allowed_pages:
        return render_template(f'pages/{page_name}.html')
    abort(404)


# ==========================================
# Booting up safely
# ==========================================
if __name__ == '__main__':
    # Flask runs the code twice in debug mode (reloader process + worker process).
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug:
        print("🚀 Starting Download Queue Manager...")
        dq.start()
        
    try:
        app.run(host='0.0.0.0', port=5000, debug=True)
    finally:
        if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not app.debug:
            print("🛑 Stopping background workers...")
            dq.stop()