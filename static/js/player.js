// static/js/player.js

const Player = {
    media: document.getElementById('global-media'),
    videoWrapper: document.getElementById('video-wrapper'),
    
    // UI Elements
    btnPlay: document.getElementById('btn-play'),
    btnNext: document.getElementById('btn-next'),
    btnPrev: document.getElementById('btn-prev'),
    btnToggleAV: document.getElementById('btn-toggle-av'),
    
    titleEl: document.getElementById('player-title'),
    channelEl: document.getElementById('player-channel'),
    thumbEl: document.getElementById('player-thumb'),
    
    // Seek & Volume
    seekBar: document.getElementById('seek-bar'),
    timeCurrent: document.getElementById('time-current'),
    timeTotal: document.getElementById('time-total'),
    volumeBar: document.getElementById('volume-bar'),

    // State
    currentVideoId: null,
    intent: 'a', // 'a' for audio, 'v' for video
    isLocal: false, // NEW: Tracks if we are playing from the permanent library
    isDraggingSeek: false,

    init() {
        this.btnPlay.addEventListener('click', () => this.togglePlay());
        this.btnNext.addEventListener('click', () => this.playNext());
        this.btnToggleAV.addEventListener('click', () => this.toggleIntent());

        this.media.addEventListener('play', () => this.updatePlayState(true));
        this.media.addEventListener('pause', () => this.updatePlayState(false));
        this.media.addEventListener('ended', () => this.playNext());
        this.media.addEventListener('timeupdate', () => this.updateTime());
        this.media.addEventListener('loadedmetadata', () => {
            this.timeTotal.textContent = this.formatTime(this.media.duration);
            this.seekBar.max = this.media.duration;
        });

        this.seekBar.addEventListener('mousedown', () => this.isDraggingSeek = true);
        this.seekBar.addEventListener('mouseup', () => {
            this.isDraggingSeek = false;
            this.media.currentTime = this.seekBar.value;
        });
        this.seekBar.addEventListener('input', () => {
            this.timeCurrent.textContent = this.formatTime(this.seekBar.value);
        });

        this.volumeBar.addEventListener('input', () => {
            this.media.volume = this.volumeBar.value / 100;
        });
        this.media.volume = 1.0; 

        this.media.addEventListener('error', (e) => {
            console.error("Media error:", e);
            if (this.intent === 'v' && !this.isLocal) {
                // If streaming video fails, fallback to audio
                this.intent = 'a'; 
                this.updateIntentUI();
                this.loadTrack(this.currentVideoId, false);
            } else {
                this.channelEl.textContent = "Error: File missing or corrupted";
                this.updatePlayState(false);
            }
        });
    },

    formatTime(seconds) {
        if (isNaN(seconds)) return "0:00";
        const m = Math.floor(seconds / 60);
        const s = Math.floor(seconds % 60);
        return `${m}:${s < 10 ? '0' : ''}${s}`;
    },

    toggleIntent() {
        if (this.isLocal) return; // Hard lock: Cannot toggle local files

        this.intent = this.intent === 'a' ? 'v' : 'a';
        this.updateIntentUI();
        
        if (this.currentVideoId) {
            const currentTime = this.media.currentTime;
            const wasPlaying = !this.media.paused;
            
            this.media.src = `/api/stream/${this.intent}/${this.currentVideoId}`;
            this.media.currentTime = currentTime; 
            
            if (wasPlaying) this.media.play();
        }
    },

    updateIntentUI() {
        // 1. Handle Visual State (Audio vs Video)
        if (this.intent === 'v') {
            this.btnToggleAV.innerHTML = '<i class="fas fa-video"></i>';
            this.btnToggleAV.style.color = 'var(--accent)';
            this.videoWrapper.classList.remove('hidden');
        } else {
            this.btnToggleAV.innerHTML = '<i class="fas fa-music"></i>';
            this.btnToggleAV.style.color = 'var(--text-muted)';
            this.videoWrapper.classList.add('hidden');
        }

        // 2. Handle Context Lock (Streaming vs Local File)
        if (this.isLocal) {
            this.btnToggleAV.style.opacity = '0.3';
            this.btnToggleAV.style.cursor = 'not-allowed';
            this.btnToggleAV.title = "Playing local file (Format locked)";
        } else {
            this.btnToggleAV.style.opacity = '1';
            this.btnToggleAV.style.cursor = 'pointer';
            this.btnToggleAV.title = "Toggle Audio/Video Mode";
        }
    },

    togglePlay() {
        if (!this.currentVideoId) {
            this.playNext();
            return;
        }
        if (this.media.paused) this.media.play();
        else this.media.pause();
    },

    updatePlayState(isPlaying) {
        if (isPlaying) {
            this.btnPlay.innerHTML = '<i class="fas fa-pause-circle"></i>';
            if (this.isLocal) {
                // Keep the channel name but append a small indicator
                if (!this.channelEl.textContent.includes("[LOCAL]")) {
                    this.channelEl.textContent = `[LOCAL] ${this.channelEl.textContent}`;
                }
            }
        } else {
            this.btnPlay.innerHTML = '<i class="fas fa-play-circle"></i>';
        }
    },

    updateTime() {
        if (this.isDraggingSeek) return; 
        this.seekBar.value = this.media.currentTime;
        this.timeCurrent.textContent = this.formatTime(this.media.currentTime);
    },

    async playNext() {
        this.btnPlay.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
        
        try {
            const res = await fetch('/api/queue/next', { method: 'POST' });
            if (!res.ok) throw new Error("Queue empty or error");
            const data = await res.json();
            
            if (data.playing_next) {
                // Queue items are always streamed, so isLocal = false
                this.loadTrack(data.playing_next, false);
            } else {
                this.titleEl.textContent = "Queue Empty";
                this.channelEl.textContent = "Add tracks to play";
                this.btnPlay.innerHTML = '<i class="fas fa-play-circle"></i>';
                this.thumbEl.style.backgroundImage = 'none';
            }
        } catch (err) {
            this.channelEl.textContent = "Queue empty";
            this.btnPlay.innerHTML = '<i class="fas fa-play-circle"></i>';
        }
    },

    async loadTrack(videoId, isLocal = false) {
        this.currentVideoId = videoId;
        this.isLocal = isLocal;
        this.seekBar.value = 0;
        
        this.updateIntentUI();
        
        // 1. Fetch UI Metadata
        try {
            const metaRes = await fetch(`/api/meta/${videoId}`);
            if (metaRes.ok) {
                const meta = await metaRes.json();
                this.titleEl.textContent = meta.title || "Unknown Title";
                this.channelEl.textContent = meta.channel_name || "Unknown Channel";
                this.thumbEl.style.backgroundImage = `url('${meta.thumbnail}')`;
            } else {
                throw new Error("Meta missing");
            }
        } catch (e) {
            this.titleEl.textContent = videoId;
            this.channelEl.textContent = this.isLocal ? "Local File" : "Stream";
        }

        // 2. ALWAYS STREAM FROM OUR LOCAL FLASK SERVER
        this.media.src = `/api/stream/${this.intent}/${videoId}`;
        
        try {
            await this.media.play();
        } catch (e) {
            console.log("Autoplay blocked:", e);
            this.updatePlayState(false);
        }
    }
};

window.Player = Player;
document.addEventListener('DOMContentLoaded', () => Player.init());