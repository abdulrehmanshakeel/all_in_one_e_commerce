let ws = null;
let currentSellerFilter = 'all';
let currentSearch = '';
let productItems = [];

const connectionStatus = document.getElementById('connectionStatus');
const statusLabel = connectionStatus.querySelector('.status-label');
const productGrid = document.getElementById('productGrid');
const feedCount = document.getElementById('feedCount');
const tickerContent = document.getElementById('tickerContent');
const statTotal = document.getElementById('statTotal');
const statMarketplace = document.getElementById('statMarketplace');
const statClients = document.getElementById('statClients');
const statCrawlerStatus = document.getElementById('statCrawlerStatus');

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.innerText = text;
    return div.innerHTML;
}

function createProductCardHtml(item, isNew = false) {
    const mediaHtml = item.image_url ? `
        <div class="card-media">
            <img src="${escapeHtml(item.image_url)}" alt="product" loading="lazy" onerror="this.style.display='none'">
        </div>
    ` : '';
    const mpBadge = (item.is_marketplace || '').toLowerCase() === 'yes'
        ? `<span class="source-badge badge-ary-news">Marketplace</span>`
        : `<span class="source-badge badge-dawn">Walmart Direct</span>`;

    return `
        <div class="news-card ${isNew ? 'just-arrived' : ''}" id="card-${item.id}">
            <div class="card-top">
                ${mpBadge}
                <span class="card-category">${escapeHtml(item.availability || 'In stock')}</span>
                <span class="card-time">${escapeHtml(item.rating || 'N/A')} ★ (${escapeHtml(item.reviews || '0')})</span>
            </div>
            ${mediaHtml}
            <h3 class="card-title">
                <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)}</a>
            </h3>
            <p class="card-summary"><strong>${escapeHtml(item.price)}</strong> • Seller: ${escapeHtml(item.seller || 'Walmart.com')} • ${escapeHtml(item.fulfillment_badges || '')}</p>
            <div class="card-footer">
                <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer" class="read-link">View on Walmart &rarr;</a>
                <span class="card-time">${item.original_price !== 'N/A' ? 'Was ' + escapeHtml(item.original_price) : ''}</span>
            </div>
        </div>
    `;
}

function renderGrid() {
    let filtered = productItems;
    if (currentSellerFilter === 'direct') {
        filtered = filtered.filter(i => (i.is_marketplace || '').toLowerCase() !== 'yes');
    } else if (currentSellerFilter === 'marketplace') {
        filtered = filtered.filter(i => (i.is_marketplace || '').toLowerCase() === 'yes');
    }
    if (currentSearch) {
        const q = currentSearch.toLowerCase();
        filtered = filtered.filter(i =>
            (i.title || '').toLowerCase().includes(q) ||
            (i.seller || '').toLowerCase().includes(q) ||
            (i.fulfillment_badges || '').toLowerCase().includes(q)
        );
    }

    feedCount.innerText = `${filtered.length} items`;
    if (filtered.length === 0) {
        productGrid.innerHTML = `<div class="loading-placeholder">No products found matching filters.</div>`;
        return;
    }
    productGrid.innerHTML = filtered.slice(0, 60).map(item => createProductCardHtml(item)).join('');
}

function setSellerFilter(type, btn) {
    currentSellerFilter = type;
    document.querySelectorAll('#sellerFilters .filter-pill').forEach(p => p.classList.remove('active'));
    if (btn) btn.classList.add('active');
    renderGrid();
}

function handleSearch() {
    currentSearch = document.getElementById('searchInput').value.trim();
    renderGrid();
}

async function loadProductsFromApi() {
    try {
        const res = await fetch('/api/products?limit=60');
        const json = await res.json();
        productItems = json.data || [];
        if (productItems.length > 0) {
            tickerContent.innerText = `${productItems[0].title} — ${productItems[0].price} (${productItems[0].seller})`;
        }
        renderGrid();
    } catch (e) {
        productGrid.innerHTML = `<div class="loading-placeholder">Failed to load catalog.</div>`;
    }
}

async function loadStats() {
    try {
        const res = await fetch('/api/stats');
        const json = await res.json();
        statTotal.innerText = json.total_products ?? '--';
        statMarketplace.innerText = json.marketplace_sellers_count ?? '--';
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
            body: JSON.stringify({ query: q, category: 'Electronics', marketplace_only: currentSellerFilter === 'marketplace', limit: 15 })
        });
        await loadProductsFromApi();
        await loadStats();
    } finally {
        btn.disabled = false;
        statCrawlerStatus.innerText = 'Ready';
    }
}

function connectWs() {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    ws = new WebSocket(`${proto}://${location.host}/ws/products`);
    ws.onopen = () => {
        statusLabel.innerText = 'Live Connected';
        connectionStatus.classList.add('connected');
    };
    ws.onmessage = (evt) => {
        try {
            const msg = JSON.parse(evt.data);
            if (msg.event === 'connected' && Array.isArray(msg.initial_data)) {
                if (productItems.length === 0) {
                    productItems = msg.initial_data;
                    renderGrid();
                }
            } else if (msg.event === 'new_product' && msg.data) {
                if (!productItems.some(i => i.id === msg.data.id)) {
                    productItems.unshift(msg.data);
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

loadProductsFromApi();
loadStats();
connectWs();
