const ORDER = ['claude', 'codex', 'antigravity'];
const TITLES = {claude: 'Claude', codex: 'ChatGPT · Codex', antigravity: 'Gemini · Antigravity'};
const SYMBOLS = {claude: 'C', codex: '◈', antigravity: '✦'};
const DAY = 864e5;
const GAP_MS = 15 * 60 * 1000;             // 15 dk'dan uzun aralık = panel kapalıydı → çizgi kopar
const DASHES = [[], [5, 3], [2, 2], [8, 3, 2, 3]]; // renge ek ikinci kodlama (renk körlüğü / düşük kontrast)
const charts = {};

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
}
function localTime(iso) {
  return iso ? new Date(iso).toLocaleTimeString('tr-TR', {hour: '2-digit', minute: '2-digit'}) : '—';
}
function countdown(iso) {
  if (!iso) return '';
  const left = new Date(iso).getTime() - Date.now();
  if (left <= 0) return 'sıfırlanıyor';
  const mins = Math.floor(left / 60000), days = Math.floor(mins / 1440), hours = Math.floor((mins % 1440) / 60), rest = mins % 60;
  return days ? `${days} g ${hours} sa` : hours ? `${hours} sa ${rest} dk` : `${rest} dk`;
}
function fmtPct(v) { return Number.isInteger(v) ? String(v) : v.toFixed(1); }
function cssVar(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
function shortGroup(group) {
  // "Gemini Models" → "Gemini", "Claude and GPT models" → "Claude/GPT"
  return String(group || '').replace(/\s+models?$/i, '').replace(/\s+and\s+/gi, '/');
}

/* ---------- Kartlar ---------- */

function windowHtml(r) {
  if (r.used_percent == null) return '';
  const used = Math.max(0, Math.min(100, Number(r.used_percent))), remain = Math.max(0, 100 - used);
  const shade = used >= 80 ? 'critical' : used >= 60 ? 'warn' : '';
  return `<div class="window"><div class="window-line"><span class="window-name">${escapeHtml(r.label)}</span><span class="percent">%${used.toFixed(1)} kullanıldı</span></div>
    <div class="track"><div class="fill ${shade}" style="width:${used}%"></div></div>
    <div class="details"><span>%${remain.toFixed(1)} kaldı</span><span class="reset" data-reset="${escapeHtml(r.resets_at || '')}">${localTime(r.resets_at)}${r.resets_at ? ` · ${countdown(r.resets_at)}` : ''}</span></div></div>`;
}

function buildSkeleton() {
  // İskelet bir kez kurulur; 30 sn'lik yenileme yalnız .card-body'yi değiştirir, grafik tuvali yaşamaya devam eder.
  document.querySelector('#cards').innerHTML = ORDER.map(key => `
    <article class="card" id="card-${key}">
      <div class="card-head"><div class="provider"><span class="symbol">${SYMBOLS[key]}</span><h2>${TITLES[key]}</h2></div><span class="badge">Plan —</span></div>
      <div class="card-body"><div class="percent">Veri bekleniyor…</div></div>
      <figure class="mini">
        <figcaption>Son 7 gün</figcaption>
        <div class="mini-wrap"><canvas aria-label="${TITLES[key]} son yedi günlük kullanım grafiği" role="img"></canvas><p class="mini-empty" hidden>Henüz geçmiş yok</p></div>
        <ul class="mini-legend"></ul>
      </figure>
    </article>`).join('');
}

function renderCards(sources) {
  for (const key of ORDER) {
    const s = sources.find(x => x.source === key) || {source: key, status: 'stale', message: 'Veri bekleniyor', readings: []};
    const readings = s.readings || [];
    let content = '';
    if (key === 'antigravity') {
      const groups = [...new Set(readings.map(r => r.group || 'Modeller'))];
      content = groups.map(g => `<div class="group-name">${escapeHtml(g)}</div>${readings.filter(r => (r.group || 'Modeller') === g).map(windowHtml).join('')}`).join('');
    } else content = readings.map(windowHtml).join('');
    if (s.extra?.breakdown?.length) content += `<div class="breakdown"><div class="breakdown-title">Haftalık kullanım dağılımı</div>${s.extra.breakdown.map(x => `<div class="breakdown-row"><span>${escapeHtml(x.name)}</span><span>%${Number(x.percent_of_limit).toFixed(0)}</span></div>`).join('')}</div>`;
    const notice = s.status === 'ok' ? '' : `<div class="notice ${s.status === 'error' ? 'error' : ''}">${escapeHtml(s.message || 'Veri güncel değil')}<span class="stale-time">Son güncelleme: ${s.updated_at ? new Date(s.updated_at).toLocaleString('tr-TR') : 'henüz yok'}</span></div>`;
    const card = document.querySelector(`#card-${key}`);
    card.querySelector('.badge').textContent = s.plan || 'Plan —';
    card.querySelector('.card-body').innerHTML = notice + (content || (!notice ? '<div class="percent">Henüz kota verisi yok</div>' : ''));
  }
}

/* ---------- Grafikler ---------- */

function isolatedFlags(points) {
  // Önünde ve arkasında GAP_MS içinde komşusu olmayan nokta çizgi oluşturamaz → nokta olarak göster.
  return points.map((p, i) => {
    const prev = points[i - 1], next = points[i + 1];
    return !(prev && p.x - prev.x <= GAP_MS) && !(next && next.x - p.x <= GAP_MS);
  });
}

// Çizgi ucuna güncel değeri yazar (renk tek başına kimlik taşımasın; çakışan etiketleri dikeyde ayırır).
const endLabels = {
  id: 'endLabels',
  afterDatasetsDraw(chart) {
    const {ctx, chartArea} = chart, items = [];
    chart.data.datasets.forEach((ds, i) => {
      const meta = chart.getDatasetMeta(i);
      if (meta.hidden || !ds.data.length) return;
      const last = meta.data[meta.data.length - 1];
      items.push({x: last.x, y: last.y, text: `%${fmtPct(ds.data[ds.data.length - 1].y)}`, color: ds.borderColor});
    });
    items.sort((a, b) => a.y - b.y);
    for (let i = 1; i < items.length; i++) items[i].y = Math.max(items[i].y, items[i - 1].y + 12);
    const overflow = items.length ? items[items.length - 1].y - chartArea.bottom : 0;
    if (overflow > 0) items.forEach(it => { it.y -= overflow; });
    ctx.save();
    ctx.font = '600 10px "Segoe UI", Inter, sans-serif';
    ctx.textBaseline = 'middle';
    for (const it of items) {
      ctx.fillStyle = it.color;
      ctx.fillRect(chartArea.right + 5, it.y - 1, 6, 2);           // renk işareti
      ctx.fillStyle = cssVar('--text');                           // metin, metin renginde
      ctx.fillText(it.text, chartArea.right + 14, Math.max(chartArea.top, it.y));
    }
    ctx.restore();
  },
};

function renderLegend(list, datasets) {
  // Tuvalin dışında, sabit yükseklikte: kartların çizim alanları aynı boyda kalır. Metin DOM ile yazılır (HTML enjeksiyonu yok).
  const NS = 'http://www.w3.org/2000/svg';
  list.replaceChildren(...datasets.map(ds => {
    const li = document.createElement('li');
    const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('width', '18'); svg.setAttribute('height', '6'); svg.setAttribute('aria-hidden', 'true');
    const line = document.createElementNS(NS, 'line');
    Object.entries({x1: 0, y1: 3, x2: 18, y2: 3, stroke: ds.borderColor, 'stroke-width': 2, 'stroke-dasharray': ds.borderDash.join(' ') || 'none'}).forEach(([k, v]) => line.setAttribute(k, v));
    svg.append(line);
    li.append(svg, document.createTextNode(ds.label));
    return li;
  }));
}

function datasetsFor(key, data) {
  const series = Object.entries(data.series || {});
  return series.slice(0, 4).map(([k, pts], i) => {
    const group = k.split('|')[1];
    const label = key === 'antigravity' && group ? `${shortGroup(group)} · ${data.labels[k] || ''}` : (data.labels[k] || '');
    const points = pts.filter(p => p.v != null).map(p => ({x: new Date(p.t).getTime(), y: Math.max(0, Math.min(100, p.v))}));
    const iso = isolatedFlags(points);
    const color = cssVar(`--s${i + 1}`);
    return {
      label, data: points, borderColor: color, backgroundColor: color, borderDash: DASHES[i], borderWidth: 2,
      tension: 0,                                   // düz çizgi: sıfırlanmada eğri %0-100 dışına taşmaz
      spanGaps: GAP_MS,
      pointRadius: ctx => (iso[ctx.dataIndex] ? 3 : 0), pointHoverRadius: 4, pointHitRadius: 8,
    };
  });
}

function range(datasets) {
  const end = Date.now();
  const first = Math.min(...datasets.flatMap(d => d.data.map(p => p.x)), end);
  // Veri 7 günden kısaysa eksen verinin başladığı yerden başlar; aksi halde her şey sağ kenara sıkışır.
  const start = Math.max(end - 7 * DAY, first - Math.max((end - first) * 0.03, 10 * 60 * 1000));
  return {start, end};
}

function tickFormat(start, end) {
  // 12 saatten kısa: yalnız saat. Daha uzun: gün de yazılır (aksi halde "18:24 → 18:05" hangi gün belli olmaz).
  const span = end - start;
  const opts = span <= 12 * 3600 * 1000 ? {hour: '2-digit', minute: '2-digit'}
    : span <= 3 * DAY ? {day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit'}
    : {day: '2-digit', month: 'short'};
  return v => new Date(v).toLocaleString('tr-TR', opts);
}

function drawChart(key, data) {
  const card = document.querySelector(`#card-${key}`);
  const canvas = card.querySelector('canvas'), empty = card.querySelector('.mini-empty');
  const datasets = datasetsFor(key, data);
  const hasData = datasets.some(d => d.data.length);
  canvas.hidden = !hasData; empty.hidden = hasData;
  if (!hasData) { charts[key]?.destroy(); delete charts[key]; card.querySelector('.mini-legend').replaceChildren(); return; }
  const {start, end} = range(datasets);
  const text = cssVar('--muted'), grid = cssVar('--line');
  const full = v => new Date(v).toLocaleString('tr-TR', {day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit'});
  const options = {
    responsive: true, maintainAspectRatio: false, parsing: false, animation: false,
    layout: {padding: {right: 42, top: 4}},
    interaction: {mode: 'index', intersect: false},
    plugins: {
      legend: {display: false},
      tooltip: {callbacks: {title: items => (items.length ? full(items[0].parsed.x) : ''), label: it => ` ${it.dataset.label}: %${fmtPct(it.parsed.y)}`}},
    },
    scales: {
      x: {type: 'linear', min: start, max: end, grid: {display: false}, border: {color: grid},
          ticks: {maxTicksLimit: 4, color: text, font: {size: 10}, callback: tickFormat(start, end)}},
      y: {min: 0, max: 100, grid: {color: grid}, border: {display: false},
          ticks: {stepSize: 50, color: text, font: {size: 10}, callback: v => `%${v}`}},
    },
  };
  renderLegend(card.querySelector('.mini-legend'), datasets);
  if (charts[key]) { charts[key].data.datasets = datasets; charts[key].options = options; charts[key].update('none'); }
  else charts[key] = new Chart(canvas, {type: 'line', data: {datasets}, options, plugins: [endLabels]});
}

/* ---------- Yenileme ---------- */

let lastHistory = {};
async function refreshStatus() {
  try {
    const data = await fetch('/api/status').then(r => r.json());
    renderCards(data.sources || []);
    document.querySelector('#updated').textContent = `Güncellendi · ${new Date().toLocaleTimeString('tr-TR', {hour: '2-digit', minute: '2-digit'})}`;
  } catch { document.querySelector('#updated').textContent = 'Sunucuya ulaşılamıyor'; }
}
async function refreshHistory() {
  for (const key of ORDER) {
    try {
      lastHistory[key] = await fetch(`/api/history?source=${key}&days=7`).then(r => r.json());
      drawChart(key, lastHistory[key]);
    } catch { /* sonraki yenilemede tekrar denenir */ }
  }
}

buildSkeleton();
refreshStatus(); refreshHistory();
setInterval(refreshStatus, 30000);
setInterval(refreshHistory, 120000);
setInterval(() => document.querySelectorAll('.reset').forEach(el => { const iso = el.dataset.reset; if (iso) el.textContent = `${localTime(iso)} · ${countdown(iso)}`; }), 30000);
// Tema değişince grafik renkleri yeni temanın değerleriyle yeniden çizilir.
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => ORDER.forEach(k => lastHistory[k] && drawChart(k, lastHistory[k])));
