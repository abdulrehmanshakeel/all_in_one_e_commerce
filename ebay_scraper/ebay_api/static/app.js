let ws = null;
let currentCondition = 'all';
let currentSearch = '';
let listingItems = [];

const connectionStatus = document.getElementById('connectionStatus');
const statusLabel = connectionStatus.querySelector('.status-label');
const listingGrid = document.getElementById('listingGrid');
const feedCount = document.getElementById('feedCount');
const tickerContent = document.getElementById('tickerContent');
const statTotal = document.getElementById('statTotal');
const statConditions = document.getElementById('statConditions');
const statClients = document.getElementById('statClients');
const statCrawlerStatus = document.getElementById('statCrawlerStatus');

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.innerText = text;
    return div.innerHTML;
}

function createListingCardHtml(item, isNew = false) {
    const mediaHtml = item.image_url ? `
        <div class="card-media">
            <img src="${escapeHtml(item.image_url)}" alt="listing" loading="lazy" onerror="this.style.display='none'">
        </div>
    ` : '';

    return `
        <div class="news-card ${isNew ? 'just-arrived' : ''}" id="card-${item.id}">
            <div class="card-top">
                <span class="source-badge badge-dawn">${escapeHtml(item.condition || 'Listing')}</span>
                <span class="card-category">${escapeHtml(item.buying_format || 'Buy It Now')}</span>
                <span class="card-time">${escapeHtml(item.location || '')}</span>
            </div>
            ${mediaHtml}
            <h3 class="card-title">
                <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a>
            </h3>
            <p class="card-summary"><strong>${escapeHtml(item.price)}</strong> • ${escapeHtml(item.shipping || '')} • Seller: ${escapeHtml(item.seller || 'N/A')} ${escapeHtml(item.seller_rating || '')}</p>
            <div class="card-footer">
                <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer" class="read-link">View on eBay &rarr;</a>
                <span class="card-time">${escapeHtml(item.watchers_or_sold || item.specs || '')}</span>
            </div>
        </div>
    `;
}

function renderGrid() {
    let filtered = listingItems;
    if (currentCondition !== 'all') {
        filtered = filtered.filter(i => (i.condition || '').toLowerCase().includes(currentCondition.toLowerCase()));
    }
    if (currentSearch) {
        const q = currentSearch.toLowerCase();
        filtered = filtered.filter(i =>
            (i.title || '').toLowerCase().includes(q) ||
            (i.seller || '').toLowerCase().includes(q) ||
            (i.location || '').toLowerCase().includes(q) ||
            (i.specs || '').toLowerCase().includes(q)
        );
    }

    feedCount.innerText = `${filtered.length} items`;
    if (filtered.length === 0) {
        listingGrid.innerHTML = `<div class="loading-placeholder">No listings found matching filters.</div>`;
        return;
    }
    listingGrid.innerHTML = filtered.slice(0, 60).map(item => createListingCardHtml(item)).join('');
}

function setConditionFilter(cond, btn) {
    currentCondition = cond;
    document.querySelectorAll('#conditionFilters .filter-pill').forEach(p => p.classList.remove('active'));
    if (btn) btn.classList.add('active');
    renderGrid();
}

function handleSearch() {
    currentSearch = document.getElementById('searchInput').value.trim();
    renderGrid();
}

async function loadListingsFromApi() {
    try {
        const res = await fetch('/api/listings?limit=60');
        const json = await res.json();
        listingItems = json.data || [];
        if (listingItems.length > 0) {
            tickerContent.innerText = `${listingItems[0].title} — ${listingItems[0].price} (${listingItems[0].condition})`;
        }
        renderGrid();
    } catch (e) {
        listingGrid.innerHTML = `<div class="loading-placeholder">Failed to load catalog.</div>`;
    }
}

async function loadStats() {
    try {
        const res = await fetch('/api/stats');
        const json = await res.json();
        statTotal.innerText = json.total_listings ?? '--';
        statConditions.innerText = json.conditions ? Object.keys(json.conditions).length : '--';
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
            body: JSON.stringify({ query: q, condition: 'all', limit: 15 })
        });
        await loadListingsFromApi();
        await loadStats();
    } finally {
        btn.disabled = false;
        statCrawlerStatus.innerText = 'Ready';
    }
}

function connectWs() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    ws = new WebSocket(`${proto}://${location.host}/ws/listings`);
    ws.onopen = () => {
        statusLabel.innerText = 'Live Connected';
        connectionStatus.classList.add('connected');
    };
    ws.onmessage = (evt) => {
        try {
            const msg = JSON.parse(evt.data);
            if (msg.event === 'connected' && Array.isArray(msg.initial_data)) {
                if (listingItems.length === 0) {
                    listingItems = msg.initial_data;
                    renderGrid();
                }
            } else if (msg.event === 'new_listing' && msg.data) {
                if (!listingItems.some(i => i.id === msg.data.id)) {
                    listingItems.unshift(msg.data);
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

loadListingsFromApi();
loadStats();
connectWs();
