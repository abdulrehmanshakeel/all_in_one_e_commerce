async function loadStats() {
  try {
    const res = await fetch('/api/stats');
    const json = await res.json();
    const d = json.data || {};
    const bar = document.getElementById('stats-bar');
    bar.innerHTML = `
      <span class="badge">Total Indexed: ${d.total_products || 0}</span>
      <span class="badge">Platforms: ${d.platform_count || 0}</span>
      <span class="badge">Updated: ${d.last_scraped_at || 'N/A'}</span>
    `;
  } catch (e) {
    console.error(e);
  }
}

async function loadProducts() {
  const plat = document.getElementById('platform-filter').value;
  const q = document.getElementById('search-input').value.trim();
  const params = new URLSearchParams({ limit: '48' });
  if (plat && plat !== 'All') params.set('platform', plat);
  if (q) params.set('search', q);

  try {
    const res = await fetch('/api/products?' + params.toString());
    const json = await res.json();
    const grid = document.getElementById('results-grid');
    const items = json.data || [];
    if (!items.length) {
      grid.innerHTML = '<p>No matching products found.</p>';
      return;
    }
    grid.innerHTML = items.map(item => `
      <article class="card">
        <div class="meta">
          <span class="source-tag">${item.platform}</span>
          <span>${item.price || 'N/A'}</span>
        </div>
        <h3><a href="${item.url}" target="_blank" rel="noopener">${item.title}</a></h3>
        <p class="summary">Seller: ${item.seller_or_brand || 'N/A'} | Rating: ${item.rating || 'N/A'} | Location: ${item.location || 'N/A'}</p>
        <div class="footer">${item.badges_or_specs || ''}</div>
      </article>
    `).join('');
  } catch (e) {
    console.error(e);
  }
}

function triggerExport(fmt) {
  const plat = document.getElementById('platform-filter').value;
  const q = document.getElementById('search-input').value.trim();
  const params = new URLSearchParams({ format: fmt, limit: '200' });
  if (plat && plat !== 'All') params.set('platform', plat);
  if (q) params.set('search', q);
  window.location.href = '/export?' + params.toString();
}

document.getElementById('search-btn').addEventListener('click', loadProducts);
document.getElementById('platform-filter').addEventListener('change', loadProducts);
document.getElementById('export-excel-btn').addEventListener('click', () => triggerExport('excel'));
document.getElementById('export-csv-btn').addEventListener('click', () => triggerExport('csv'));

loadStats();
loadProducts();
