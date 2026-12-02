let ws = null;
let currentCity = 'all';
let currentSearch = '';
let adItems = [];

const connectionStatus = document.getElementById('connectionStatus');
const statusLabel = connectionStatus.querySelector('.status-label');
const adGrid = document.getElementById('adGrid');
const feedCount = document.getElementById('feedCount');
const tickerContent = document.getElementById('tickerContent');
const statTotal = document.getElementById('statTotal');
const statFeatured = document.getElementById('statFeatured');
const statClients = document.getElementById('statClients');
const statCrawlerStatus = document.getElementById('statCrawlerStatus');

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.innerText = text;
    return div.innerHTML;
}

function createAdCardHtml(item, isNew = false) {
    const mediaHtml = item.image_url ? `
        <div class="card-media">
            <img src="${escapeHtml(item.image_url)}" alt="ad" loading="lazy" onerror="this.style.display='none'">
        </div>
    ` : '';
    const featBadge = (item.featured || '').toLowerCase() === 'yes' ? '<span class="source-badge badge-dawn">Featured</span>' : '';

    return `
        <div class="news-card ${isNew ? 'just-arrived' : ''}" id="card-${item.id}">
            <div class="card-top">
                <span class="source-badge badge-reuters">${escapeHtml(item.location || 'Pakistan')}</span>
                ${featBadge}
                <span class="card-time">${escapeHtml(item.posted_at || '')}</span>
            </div>
            ${mediaHtml}
            <h3 class="card-title">
                <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a>
            </h3>
            <p class="card-summary"><strong>${escapeHtml(item.price)}</strong> • ${escapeHtml(item.specs !== 'N/A' ? item.specs : item.category)}</p>
            <div class="card-footer">
                <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer" class="read-link">View Ad on OLX &rarr;</a>
                <span class="card-time">#${escapeHtml(item.ad_id || '')}</span>
            </div>
        </div>
    `;
}

function renderGrid() {
    let filtered = adItems;
    if (currentCity !== 'all') {
        filtered = filtered.filter(i => (i.location || '').toLowerCase().includes(currentCity.toLowerCase()));
    }
    if (currentSearch) {
        const q = currentSearch.toLowerCase();
        filtered = filtered.filter(i =>
            (i.title || '').toLowerCase().includes(q) ||
            (i.location || '').toLowerCase().includes(q) ||
            (i.price || '').toLowerCase().includes(q)
        );
    }

    feedCount.innerText = `${filtered.length} ads`;
    if (filtered.length === 0) {
        adGrid.innerHTML = `<div class="loading-placeholder">No ads found matching filters.</div>`;
        return;
    }
    adGrid.innerHTML = filtered.slice(0, 60).map(item => createAdCardHtml(item)).join('');
}

function setCityFilter(city, btn) {
    currentCity = city;
    document.querySelectorAll('#cityFilters .filter-pill').forEach(p => p.classList.remove('active'));
    if (btn) btn.classList.add('active');
    renderGrid();
}

function handleSearch() {
    currentSearch = document.getElementById('searchInput').value.trim();
    renderGrid();
}

async function loadAdsFromApi() {
    try {
        const res = await fetch('/api/ads?limit=60');
        const json = await res.json();
        adItems = json.data || [];
        if (adItems.length > 0) {
            tickerContent.innerText = `${adItems[0].title} — ${adItems[0].price} (${adItems[0].location})`;
        }
        renderGrid();
    } catch (e) {
        adGrid.innerHTML = `<div class="loading-placeholder">Failed to load ads.</div>`;
    }
}

async function loadStats() {
    try {
        const res = await fetch('/api/stats');
        const json = await res.json();
        statTotal.innerText = json.total_ads ?? '--';
        statFeatured.innerText = json.featured_ads_count ?? '--';
        statClients.innerText = json.active_websockets ?? '0';
        statCrawlerStatus.innerText = json.scheduler_status || 'Ready';
    } catch {}
}

async function triggerScrape() {
    const q = document.getElementById('searchInput').value.trim() || 'laptops';
    const btn = document.getElementById('scrapeBtn');
    btn.disabled = true;
    statCrawlerStatus.innerText = 'Scraping...';
    try {
        await fetch('/api/scrape', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: q, category: 'Electronics & Computers', limit: 15 })
        });
        await loadAdsFromApi();
        await loadStats();
    } finally {
        btn.disabled = false;
        statCrawlerStatus.innerText = 'Ready';
    }
}

function connectWs() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    ws = new WebSocket(`${proto}://${location.host}/ws/ads`);
    ws.onopen = () => {
        statusLabel.innerText = 'Live Connected';
        connectionStatus.classList.add('connected');
    };
    ws.onmessage = (evt) => {
        try {
            const msg = JSON.parse(evt.data);
            if (msg.event === 'connected' && Array.isArray(msg.initial_data)) {
                if (adItems.length === 0) {
                    adItems = msg.initial_data;
                    renderGrid();
                }
            } else if (msg.event === 'new_ad' && msg.data) {
                if (!adItems.some(i => i.id === msg.data.id)) {
                    adItems.unshift(msg.data);
                    tickerContent.innerText = `NEW: ${msg.data.title} — ${msg.data.price}`;
                    renderGrid();
                }
            }
        } catch {}
    };
    ws.onclose = () => {
        statusLabel.innerText = 'Reconnecting...';
        connectionStatus.classList.remove('connected');
        setTimeout(connectWs, 4000);
    };
}

loadAdsFromApi();
loadStats();
connectWs();
