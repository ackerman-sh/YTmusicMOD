// static/js/downloads.js
(() => {
    let pollTimer = null;

    // --- Top 1/4: Active Queue Polling ---
    async function fetchActiveDownloads() {
        const container = document.getElementById('active-queue-list');
        if (!container) {
            clearTimeout(pollTimer);
            return;
        }

        try {
            const res = await fetch('/api/downloads/active');
            const data = await res.json();
            
            if (data.active_downloads.length === 0) {
                container.innerHTML = `<div class="empty-state"><i class="fas fa-check"></i> All caught up.</div>`;
            } else {
                container.innerHTML = data.active_downloads.map(d => {
                    const icon = d.intent === 'a' ? '<i class="fas fa-music"></i>' : '<i class="fas fa-video"></i>';
                    return `
                    <div class="queue-item">
                        <div class="queue-header">
                            <span>${d.title || d.video_id}</span>
                            <span>${d.download_status}</span>
                        </div>
                        <div class="progress-track"><div class="progress-fill" style="width: ${d.progress || 0}%"></div></div>
                        <div class="queue-meta">
                            <span>${icon} ${(d.progress || 0).toFixed(1)}%</span>
                            <span>${d.resolution || 'Preparing...'}</span>
                        </div>
                    </div>`;
                }).join('');
            }
        } catch (err) {
            console.error("Queue poll error:", err);
        }

        pollTimer = setTimeout(fetchActiveDownloads, 2000);
    }

    // --- Bottom 3/4: Local Library Fetching ---
    async function fetchLibrary() {
        const container = document.getElementById('local-library-list');
        if (!container) return;

        container.innerHTML = `<div class="empty-state"><i class="fas fa-spinner fa-spin"></i> Loading...</div>`;

        try {
            const res = await fetch('/api/downloads?status=downloaded');
            const data = await res.json();
            
            if (data.downloads.length === 0) {
                container.innerHTML = `<div class="empty-state"><i class="fas fa-box-open"></i> Library is empty.</div>`;
                return;
            }

            container.innerHTML = data.downloads.map(d => {
                const icon = d.intent === 'a' ? '<i class="fas fa-music"></i>' : '<i class="fas fa-video"></i>';
                const sizeMB = d.current_filesize ? (d.current_filesize / 1024 / 1024).toFixed(1) : 'Unknown';
                // Use custom thumb if downloaded, fallback to YouTube HQ default
                const thumbUrl = d.thumb_path ? `/api/thumb/${d.video_id}` : `https://i.ytimg.com/vi/${d.video_id}/hqdefault.jpg`;

                return `
                <div class="lib-item">
                    <div class="lib-thumb" style="background-image: url('${thumbUrl}')"></div>
                    <div class="lib-info">
                        <div class="lib-title">${d.title || d.video_id}</div>
                        <div class="lib-meta">
                            ${icon} ${d.channel_name || 'Local'} • ${d.resolution} • ${sizeMB} MB
                        </div>
                    </div>
                    <div class="lib-actions">
                        <button class="play-btn" onclick="playLocalFile('${d.video_id}', '${d.intent}')" title="Play">
                            <i class="fas fa-play"></i>
                        </button>
                        <button class="del-btn" onclick="deleteLocalFile(${d.id})" title="Delete">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </div>`;
            }).join('');
        } catch (err) {
            container.innerHTML = `<div class="empty-state" style="color:#f38ba8;"><i class="fas fa-exclamation-triangle"></i> Error loading library.</div>`;
        }
    }

    // --- Global Helpers for inline onclick events ---
    window.playLocalFile = function(videoId, intent) {
        if (window.Player) {
            // Tell the player exactly what format this local file is
            window.Player.intent = intent;
            window.Player.updateIntentUI();
            window.Player.loadTrack(videoId);
        } else {
            console.error("Global Player not initialized!");
        }
    };

    window.deleteLocalFile = async function(id) {
        if (!confirm("Delete this file permanently from disk?")) return;
        try {
            await fetch(`/api/downloads/${id}`, { method: 'DELETE' });
            fetchLibrary(); // Refresh the UI
        } catch (err) {
            console.error(err);
        }
    };

    // --- SPA Lifecycle Bindings ---
    document.addEventListener('downloads:mount', () => {
        // Clear old timers
        if (pollTimer) clearTimeout(pollTimer);
        
        // Initialize views
        fetchActiveDownloads();
        fetchLibrary();

        // Bind refresh button
        const refreshBtn = document.getElementById('refresh-lib-btn');
        if (refreshBtn) refreshBtn.onclick = fetchLibrary;
    });

    document.addEventListener('downloads:refresh', () => {
        fetchLibrary();
    });

})();