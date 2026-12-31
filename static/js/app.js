// static/js/app.js

const App = {
    contentDiv: document.getElementById('app-content'),
    loader: document.getElementById('loader'),
    titleDiv: document.getElementById('current-page-title'),
    refreshBtn: document.getElementById('manual-refresh-btn'),
    
    loadedAssets: { css: new Set(), js: new Set() },
    currentPage: null,

    init() {
        window.addEventListener('hashchange', () => this.route());
        this.refreshBtn.addEventListener('click', () => this.refreshCurrentPage());
        
        let initialView = window.location.hash.replace('#', '') || 'search';
        window.location.hash = initialView;
        this.route(); 
    },

    async route() {
        const page = window.location.hash.replace('#', '') || 'search';
        if (this.currentPage === page) return;

        this.currentPage = page;
        sessionStorage.setItem('lastView', page);
        this.titleDiv.textContent = page.charAt(0).toUpperCase() + page.slice(1);

        // Hide old content, show loader
        this.contentDiv.classList.remove('visible');
        this.contentDiv.classList.add('hidden');
        this.loader.classList.add('active');

        try {
            // 1. Fetch HTML
            const res = await fetch(`/pages/${page}`);
            if (!res.ok) throw new Error(`404: Page '${page}' not found in templates/pages/`);
            const html = await res.text();
            
            // 2. Inject DOM
            this.contentDiv.innerHTML = html;

            // 3. Load CSS & JS synchronously (crucial fix for brittleness)
            await this.loadAsset('css', `/static/css/${page}.css`);
            await this.loadAsset('js', `/static/js/${page}.js`);

            // 4. Delay slightly to ensure browser parsed the injected JS
            setTimeout(() => {
                document.dispatchEvent(new CustomEvent(`${page}:mount`));
                this.loader.classList.remove('active');
                this.contentDiv.classList.remove('hidden');
                this.contentDiv.classList.add('visible');
            }, 50);

        } catch (err) {
            console.error("SPA Routing Error:", err);
            this.contentDiv.innerHTML = `<section class="error"><h2 style="color:#f38ba8;">${err.message}</h2></section>`;
            this.loader.classList.remove('active');
            this.contentDiv.classList.remove('hidden');
            this.contentDiv.classList.add('visible');
        }
    },

    async loadAsset(type, url) {
        if (this.loadedAssets[type].has(url)) return Promise.resolve();

        return new Promise((resolve, reject) => {
            let element;
            if (type === 'css') {
                element = document.createElement('link');
                element.rel = 'stylesheet';
                element.href = url;
            } else if (type === 'js') {
                element = document.createElement('script');
                element.src = url;
            }

            element.onload = () => {
                this.loadedAssets[type].add(url);
                resolve();
            };
            element.onerror = () => {
                console.warn(`Asset missing: ${url} (Ignoring if not created yet)`);
                resolve(); // Don't crash the whole app if a CSS file is missing
            };

            document.head.appendChild(element);
        });
    },

    refreshCurrentPage() {
        if (this.currentPage) {
            document.dispatchEvent(new CustomEvent(`${this.currentPage}:refresh`));
        }
    }
};

document.addEventListener('DOMContentLoaded', () => App.init());