// static/js/search.js
(() => {
    let currentQuery = '';
    let selectedFormat = null;
    let selectedIntent = null;
    let ctxVid = null;
    let ctxTitle = null;

    // Helper to format YouTube duration
    function formatTime(seconds) {
        if (!seconds) return '';
        const m = Math.floor(seconds / 60);
        const s = Math.floor(seconds % 60);
        return `${m}:${s < 10 ? '0' : ''}${s}`;
    }

    async function performSearch(query, isLoadMore = false) {
        if (!query) return;
        const statusDiv = document.getElementById('search-status');
        const grid = document.getElementById('search-results-grid');
        const loadMoreBtn = document.getElementById('load-more-btn');

        // --- SPA SAFETY CHECK ---
        if (!grid || !statusDiv) {
            console.warn("DOM not ready for search yet.");
            return; 
        }
        
        statusDiv.classList.remove('hidden');
        if (!isLoadMore) { grid.innerHTML = ''; loadMoreBtn.classList.add('hidden'); }

        try {
            const res = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
            const data = await res.json();
            currentQuery = query;
            
            if (!isLoadMore) {
                sessionStorage.setItem('ytm_search_query', query);
                sessionStorage.setItem('ytm_search_results', JSON.stringify(data.results));
                sessionStorage.setItem('ytm_search_has_more', data.has_more);
            } else {
                const oldRes = JSON.parse(sessionStorage.getItem('ytm_search_results') || '[]');
                sessionStorage.setItem('ytm_search_results', JSON.stringify([...oldRes, ...data.results]));
                sessionStorage.setItem('ytm_search_has_more', data.has_more);
            }

            renderResults(data.results, isLoadMore);
            if (data.has_more) loadMoreBtn.classList.remove('hidden');
            else loadMoreBtn.classList.add('hidden');

        } catch (err) {
            console.error(err);
            statusDiv.innerHTML = `<i class="fas fa-exclamation-triangle" style="color:#f38ba8;"></i> Error`;
        } finally {
            statusDiv.classList.add('hidden');
        }
    }

function renderResults(results, append = false) {
        const grid = document.getElementById('search-results-grid');
        if (!grid) return;

        let html = results.map((r, index) => {
            const safeTitle = (r.title || r.video_id).replace(/"/g, '&quot;');
            const duration = formatTime(r.duration);
            const thumbUrl = r.thumbnail || `https://i.ytimg.com/vi/${r.video_id}/hqdefault.jpg`;
            
            // Waterfall animation delay: each card waits 50ms longer than the previous one
            const delay = index * 0.05; 

            return `
            <div class="result-card" data-vid="${r.video_id}" style="animation-delay: ${delay}s">
                <div class="card-thumb" style="background-image: url('${thumbUrl}')">
                    <div class="play-overlay" id="overlay-${r.video_id}">
                        <div class="play-btn-circle"><i class="fas fa-play" style="margin-left: 3px;"></i></div>
                    </div>
                </div>
                <div class="card-info">
                    <div class="card-title" title="${safeTitle}">${r.title || r.video_id}</div>
                    <div class="card-meta">
                        ${duration ? `<span class="duration-pill">${duration}</span>` : ''}
                        <span class="channel-name">${r.channel_name || 'Unknown Artist'}</span>
                    </div>
                    <div class="card-actions">
                        <button class="menu-btn" data-vid="${r.video_id}" data-title="${safeTitle}">
                            <i class="fas fa-ellipsis-v"></i>
                        </button>
                    </div>
                </div>
            </div>`;
        }).join('');
        
        if (append) grid.insertAdjacentHTML('beforeend', html);
        else grid.innerHTML = html;
    }

    // --- INSTANT PLAY LOGIC ---
    async function playInstantly(vid) {
        const overlay = document.getElementById(`overlay-${vid}`);
        if (overlay) overlay.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';

        try {
            // 1. Tell backend to start caching
            await fetch('/api/cache', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ video_id: vid, format_id: 'bestaudio/best' })
            });

            // 2. POLL THE SERVER: Wait for the file to finish downloading
            let isReady = false;
            for (let i = 0; i < 20; i++) { // Check once a second for up to 20 seconds
                await new Promise(r => setTimeout(r, 1000)); 
                
                // Use a HEAD request (doesn't download the file, just checks if it exists)
                const check = await fetch(`/api/stream/a/${vid}`, { method: 'HEAD' });
                if (check.ok) {
                    isReady = true;
                    break;
                }
            }

            if (!isReady) throw new Error("Timeout waiting for yt-dlp to finish caching.");

            // 3. File is ready! Send it to the player.
            if (window.Player) {
                window.Player.intent = 'a';
                window.Player.updateIntentUI();
                await window.Player.loadTrack(vid, false);
            }
        } catch (err) {
            console.error(err);
            if (window.Player) {
                window.Player.titleEl.textContent = "Cache Failed";
                window.Player.channelEl.textContent = "Check terminal logs";
            }
        } finally {
            // Reset card UI
            if (overlay) overlay.innerHTML = '<div class="play-btn-circle"><i class="fas fa-play" style="margin-left: 3px;"></i></div>';
        }
    }

    // --- CONTEXT MENU LOGIC ---
    const ctxMenu = document.getElementById('context-menu');

    function openContextMenu(e, vid, title) {
        ctxVid = vid;
        ctxTitle = title;
        
        // Position menu at cursor
        ctxMenu.style.top = `${e.clientY}px`;
        ctxMenu.style.left = `${e.clientX - 180}px`; // Offset to left
        ctxMenu.classList.remove('hidden');
    }

    // Close menu if clicked outside
    document.addEventListener('click', (e) => {
        if (!e.target.closest('#context-menu') && !e.target.closest('.menu-btn')) {
            ctxMenu.classList.add('hidden');
        }
    });

    document.getElementById('ctx-download').addEventListener('click', () => {
        ctxMenu.classList.add('hidden');
        openFormatModal(ctxVid, ctxTitle);
    });

    // --- EVENT DELEGATION FOR GRID ---
    document.getElementById('search-results-grid').addEventListener('click', (e) => {
        const menuBtn = e.target.closest('.menu-btn');
        const card = e.target.closest('.result-card');

        if (menuBtn) {
            e.stopPropagation(); // Stop card click
            openContextMenu(e, menuBtn.getAttribute('data-vid'), menuBtn.getAttribute('data-title'));
        } else if (card) {
            playInstantly(card.getAttribute('data-vid'));
        }
    });

    // --- FORMAT MODAL LOGIC (Library Only Now) ---
    async function openFormatModal(vid, title) {
        const modal = document.getElementById('format-modal');
        const loader = document.getElementById('modal-loader');
        const body = document.getElementById('modal-body');
        
        document.getElementById('modal-title').textContent = title;
        selectedFormat = null;
        selectedIntent = null;
        
        modal.classList.remove('hidden');
        loader.classList.remove('hidden');
        body.classList.add('hidden');
        document.getElementById('modal-actions').classList.add('hidden');

        try {
            const res = await fetch(`/api/formats/${vid}`);
            const data = await res.json();
            
            document.getElementById('audio-formats-list').innerHTML = data.audio.map(f => `
                <div class="format-item" data-fmt="${f.format_id}" data-intent="a">
                    <span>${f.bitrate || '?'}kbps (${f.exts.join(', ')})</span>
                    <span>${f.filesize_human}</span>
                </div>
            `).join('');

            document.getElementById('video-formats-list').innerHTML = data.video.map(f => `
                <div class="format-item" data-fmt="${f.format_id}" data-intent="v">
                    <span>${f.height || '?'}p (${f.exts.join(', ')})</span>
                    <span>${f.filesize_human}</span>
                </div>
            `).join('');

            document.getElementById('btn-save-lib').disabled = true;

            loader.classList.add('hidden');
            body.classList.remove('hidden');
            document.getElementById('modal-actions').classList.remove('hidden');
        } catch (err) {
            loader.innerHTML = `<div style="padding: 20px; color:#f38ba8;">Error fetching formats.</div>`;
        }
    }

    document.getElementById('audio-formats-list').addEventListener('click', handleFormatSelection);
    document.getElementById('video-formats-list').addEventListener('click', handleFormatSelection);

    function handleFormatSelection(e) {
        const item = e.target.closest('.format-item');
        if (item) {
            document.querySelectorAll('.format-item').forEach(i => i.classList.remove('selected'));
            item.classList.add('selected');
            selectedFormat = item.getAttribute('data-fmt');
            selectedIntent = item.getAttribute('data-intent');
            document.getElementById('btn-save-lib').disabled = false;
        }
    }

    document.getElementById('close-modal-btn').addEventListener('click', () => {
        document.getElementById('format-modal').classList.add('hidden');
    });

    document.getElementById('btn-save-lib').addEventListener('click', async (e) => {
        if (!selectedFormat) return;
        const btn = e.currentTarget;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Queuing...';
        await fetch('/api/download', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ video_id: ctxVid, intent: selectedIntent, format_id: selectedFormat })
        });
        document.getElementById('format-modal').classList.add('hidden');
        btn.innerHTML = '<i class="fas fa-download"></i> Save to Library';
    });

    // --- SPA LIFECYCLE ---
    document.addEventListener('search:mount', () => {
        const input = document.getElementById('search-input');
        const searchBtn = document.getElementById('search-btn');
        const loadMoreBtn = document.getElementById('load-more-btn');

        const savedQuery = sessionStorage.getItem('ytm_search_query');
        const savedResults = JSON.parse(sessionStorage.getItem('ytm_search_results'));
        if (savedQuery && savedResults) {
            input.value = savedQuery;
            currentQuery = savedQuery;
            renderResults(savedResults, false);
            if (sessionStorage.getItem('ytm_search_has_more') === 'true') {
                loadMoreBtn.classList.remove('hidden');
            }
        }

        searchBtn.onclick = () => performSearch(input.value);
        input.onkeypress = (e) => { if (e.key === 'Enter') performSearch(input.value); };
        loadMoreBtn.onclick = () => performSearch(currentQuery, true);
        
        if (!input.value) input.focus();
    });

    document.addEventListener('search:refresh', () => {
        const input = document.getElementById('search-input');
        if (input.value) performSearch(input.value);
    });

})();