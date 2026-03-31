/**
 * dashboard-logic.js — DRS · Dashboard Vue Globale
 * Version complète - Alignée sur l'architecture DRS 003 (Flask + MongoDB)
 */

'use strict';

// ── CONFIGURATION GLOBALE ────────────────────────────────────────
const API_BASE = '/api';

let currentFilter = 'all';
let currentDomain = 'all';
let autoRefresh   = null;
let _historyAll   = [];
let _historyFilter = 'all';
let _confirmCallback = null;

// ── INITIALISATION ───────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    initClock();
    checkBackendStatus();
    loadAllData();
    loadHistory();
    initUploadArea();

    // Rafraîchissement automatique
    autoRefresh = setInterval(() => {
        loadAllData();
        loadHistory();
    }, 30000);
});

window.addEventListener('beforeunload', () => {
    if (autoRefresh) clearInterval(autoRefresh);
});

// ── HORLOGE ──────────────────────────────────────────────────────
function initClock() {
    const el = document.getElementById('navTime');
    if (!el) return;
    const update = () => {
        el.textContent = new Date().toLocaleTimeString('fr-FR', {
            hour: '2-digit', minute: '2-digit', second: '2-digit'
        });
    };
    update();
    setInterval(update, 1000);
}

// ── STATUT BACKEND ───────────────────────────────────────────────
async function checkBackendStatus() {
    const dot = document.getElementById('apiDot');
    const txt = document.getElementById('apiText');

    if (dot) dot.className = 'api-dot spin';
    if (txt) txt.textContent = 'Connexion au backend...';

    try {
        const r = await fetch(`${API_BASE}/status`, { signal: AbortSignal.timeout(5000) });
        const data = await r.json();

        if (dot) dot.className = 'api-dot ok';
        if (txt) txt.textContent = `Backend connecté - MongoDB opérationnel`;
    } catch (e) {
        if (dot) dot.className = 'api-dot err';
        if (txt) txt.textContent = 'Backend inaccessible - Lancez python app.py';
        console.error('Backend status error:', e);
    }
}

// ── CHARGEMENT DONNÉES ───────────────────────────────────────────
async function loadAllData() {
    const dot = document.getElementById('apiDot');
    const txt = document.getElementById('apiText');

    if (dot) dot.className = 'api-dot spin';
    if (txt) txt.textContent = 'Chargement des données...';

    const params = `?domain=${currentDomain}&status=${currentFilter}`;

    try {
        const statsResp = await fetch(`${API_BASE}/stats${params}`, { signal: AbortSignal.timeout(10000) });
        const stats = await statsResp.json();
        if (stats.error) throw new Error(stats.error);

        const [weeklyResp, severityResp] = await Promise.allSettled([
            fetch(`${API_BASE}/weekly${params}`,   { signal: AbortSignal.timeout(5000) }),
            fetch(`${API_BASE}/severity${params}`, { signal: AbortSignal.timeout(5000) })
        ]);

        const weekly   = weeklyResp.status   === 'fulfilled' ? await weeklyResp.value.json().catch(() => ({})) : {};
        const severity = severityResp.status === 'fulfilled' ? await severityResp.value.json().catch(() => ({})) : {};

        updateKPIs(stats);
        renderSummaryTable(stats.domains || []);
        renderCharts(stats, weekly, severity);

        if (dot) dot.className = 'api-dot ok';
        if (txt) txt.textContent = `Données chargées — ${fmt(stats.total || 0)} alarmes — ${new Date().toLocaleTimeString('fr-FR')}`;
    } catch (e) {
        if (dot) dot.className = 'api-dot err';
        if (txt) txt.textContent = `Erreur : ${e.message}`;
        console.error('loadAllData error:', e);
    }
}

// ── KPI ──────────────────────────────────────────────────────────
function updateKPIs(d) {
    if (!d || d.error) return;

    set('statTotal',       fmt(d.total || 0));
    set('statCleared',     fmt(d.cleared || 0));
    set('statUncleared',   fmt(d.uncleared || 0));
    set('statRate',        `${d.rate || 0}%`);
    set('statClearedPct',  `${d.rate || 0}% du total`);
    set('statUnclearedPct', `${(100 - (d.rate || 0)).toFixed(1)}% du total`);
    set('statDomains',     `${d.domains ? d.domains.length : 0} domaines`);
}

// ── FILTRES ──────────────────────────────────────────────────────
function setFilter(status) {
    currentFilter = status;
    document.querySelectorAll('.tg').forEach(b => b.classList.remove('active'));
    const btn = document.getElementById(`f${status.charAt(0).toUpperCase() + status.slice(1)}`);
    if (btn) btn.classList.add('active');
    loadAllData();
}

function setDomain(domain, btn) {
    currentDomain = domain;
    document.querySelectorAll('.db-btn').forEach(b => b.classList.remove('active'));
    if (btn) btn.classList.add('active');
    loadAllData();
}

// ── PALETTE COULEURS ─────────────────────────────────────────────
const PALETTE = {
    VSWR:             '#ff6600',
    Clock:            '#3b82f6',
    RTWP:             '#10b981',
    ENV:              '#f59e0b',
    'Impact Service': '#a855f7',
};

function domColor(name) {
    return PALETTE[name] || '#64748b';
}

// ── GESTION DES GRAPHICS ─────────────────────────────────────────
window.charts = window.charts || {};

function destroyChart(id) {
    if (window.charts[id]) {
        try { window.charts[id].destroy(); } catch (e) {}
        delete window.charts[id];
    }
}

function initChart(id, type, data, options = {}) {
    const ctx = document.getElementById(id);
    if (!ctx) return null;

    destroyChart(id);

    const defaults = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: { labels: { color: '#e8eaf0', font: { size: 10 } }, position: 'bottom' }
        }
    };

    const finalOpts = { ...defaults, ...options };
    if (options.plugins) finalOpts.plugins = { ...defaults.plugins, ...options.plugins };
    if (options.scales)  finalOpts.scales  = { ...defaults.scales,  ...options.scales };

    window.charts[id] = new Chart(ctx, { type: type, data: data, options: finalOpts });
    return window.charts[id];
}

function renderCharts(stats, weekly, severity) {
    const domains = stats.domains || [];
    const labels  = domains.map(d => d.domain);
    const totals  = domains.map(d => d.total);
    const cleared = domains.map(d => d.cleared);
    const unclrd  = domains.map(d => d.uncleared);
    const rates   = domains.map(d => d.rate);
    const colors  = domains.map(d => domColor(d.domain));

    // Chart 1 : Volume par domaine
    initChart('chartDomaineTotal', 'doughnut', {
        labels: labels,
        datasets: [{ data: totals, backgroundColor: colors, borderWidth: 2, borderColor: '#1a1d2e' }]
    });

    // Chart 2 : Effacées vs Non effacées
    initChart('chartDomaineStatut', 'bar', {
        labels: labels,
        datasets: [
            { label: 'Effacées',     data: cleared, backgroundColor: '#10b981', borderRadius: 4 },
            { label: 'Non effacées', data: unclrd,  backgroundColor: '#ef4444', borderRadius: 4 }
        ]
    }, { scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } } });

    // Chart 3 : Taux d'effacement
    initChart('chartTaux', 'bar', {
        labels: labels,
        datasets: [{ label: "Taux d'effacement (%)", data: rates, backgroundColor: colors, borderRadius: 6 }]
    }, {
        indexAxis: 'y',
        scales: {
            x: { beginAtZero: true, max: 100, ticks: { callback: v => v + '%' } },
            y: { grid: { display: false } }
        },
        plugins: { legend: { display: false } }
    });

    // Chart 4 : Bilan global
    const clearedAll = cleared.reduce((a, b) => a + b, 0);
    const unclrdAll  = unclrd.reduce((a, b) => a + b, 0);
    initChart('chartGlobal', 'doughnut', {
        labels: ['Effacées', 'Non effacées'],
        datasets: [{ data: [clearedAll, unclrdAll], backgroundColor: ['#10b981', '#ef4444'], borderWidth: 2, borderColor: '#1a1d2e' }]
    });

    // Chart 5 : Comparaison groupée
    initChart('chartCompar', 'bar', {
        labels: labels,
        datasets: [
            { label: 'Effacées',     data: cleared, backgroundColor: '#10b981cc', borderRadius: 4 },
            { label: 'Non effacées', data: unclrd,  backgroundColor: '#ef4444cc', borderRadius: 4 }
        ]
    });

    // Charts optionnels
    renderWeeklyChart(weekly.weekly || weekly);
    renderSeverityChart(severity.severity || severity);
}

function renderWeeklyChart(data) {
    if (!data || typeof data !== 'object' || Object.keys(data).length === 0) return;
    // À adapter selon la structure renvoyée par le backend
    console.warn('renderWeeklyChart : données non encore implémentées côté backend');
}

function renderSeverityChart(data) {
    if (!data || typeof data !== 'object' || Object.keys(data).length === 0) return;
    // À adapter selon la structure renvoyée par le backend
    console.warn('renderSeverityChart : données non encore implémentées côté backend');
}

// ── TABLEAU RÉCAPITULATIF ────────────────────────────────────────
const DOMAIN_PAGES = {
    VSWR:             'vswr.html',
    Clock:            'clock.html',
    RTWP:             'rtwp.html',
    ENV:              'env_alarms.html',
    'Impact Service': 'impact_service.html',
};

function renderSummaryTable(domains) {
    const tbody = document.getElementById('summaryTable');
    if (!tbody) return;

    if (!domains || domains.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" style="text-align:center;color:var(--muted);padding:2rem">Aucune donnée disponible</td></tr>';
        return;
    }

    tbody.innerHTML = domains.map(d => {
        const color = domColor(d.domain);
        const page  = DOMAIN_PAGES[d.domain] || '#';
        const badge = d.uncleared > 0
            ? '<span class="badge badge-uncleared">Actif</span>'
            : '<span class="badge badge-cleared">OK</span>';

        return `<tr>
            <td>
                <span style="display:inline-flex;align-items:center;gap:6px">
                    <span style="width:10px;height:10px;border-radius:50%;background:${color};display:inline-block"></span>
                    <strong>${escapeHtml(d.domain)}</strong>
                </span>
            </td>
            <td><code style="font-size:.78rem;color:var(--muted)">${escapeHtml(d.table || '')}</code></td>
            <td>${fmt(d.total)}</td>
            <td style="color:var(--green)">${fmt(d.cleared)}</td>
            <td style="color:var(--red)">${fmt(d.uncleared)}</td>
            <td><span class="pct${d.rate < 50 ? ' bad' : ''}">${d.rate}%</span></td>
            <td>${badge}</td>
            <td><a href="${page}" style="color:var(--orange);font-size:.75rem;text-decoration:none">Voir &rarr;</a></td>
        </tr>`;
    }).join('');
}

// ── UPLOAD ───────────────────────────────────────────────────────
function initUploadArea() {
    const area  = document.getElementById('uploadArea');
    const input = document.getElementById('fileInput');
    if (!area || !input) return;

    area.addEventListener('dragover',  e => { e.preventDefault(); area.classList.add('drag-over'); });
    area.addEventListener('dragleave', () => area.classList.remove('drag-over'));
    area.addEventListener('drop', e => {
        e.preventDefault();
        area.classList.remove('drag-over');
        if (e.dataTransfer.files[0]) previewFile(e.dataTransfer.files[0]);
    });
    area.addEventListener('click', () => input.click());
    input.addEventListener('change', () => {
        if (input.files[0]) previewFile(input.files[0]);
    });
}

function previewFile(file) {
    const sec = document.getElementById('filePreviewSection');
    const fn  = document.getElementById('previewFileName');
    const mt  = document.getElementById('previewMeta');

    if (sec) sec.style.display = 'block';
    if (fn)  fn.textContent = file.name;
    if (mt)  mt.textContent = (file.size / 1024).toFixed(1) + ' Ko';

    const ext = file.name.split('.').pop().toLowerCase();
    if (ext === 'csv') {
        const reader = new FileReader();
        reader.onload = e => renderPreviewTable(e.target.result.split('\n').map(r => r.split(',')));
        reader.readAsText(file);
    } else if (ext === 'xlsx' || ext === 'xls') {
        const reader = new FileReader();
        reader.onload = e => {
            const wb = XLSX.read(e.target.result, { type: 'array' });
            const ws = wb.Sheets[wb.SheetNames[0]];
            const rows = XLSX.utils.sheet_to_json(ws, { header: 1 });
            renderPreviewTable(rows);
        };
        reader.readAsArrayBuffer(file);
    }
}

function renderPreviewTable(rows) {
    const MAX = 6;
    const table = document.getElementById('previewTable');
    const footer = document.getElementById('previewFooter');
    if (!table) return;

    const head = rows[0] || [];
    const body = rows.slice(1, MAX + 1);

    table.innerHTML =
        '<thead><tr>' + head.map(h => `<th>${escapeHtml(String(h || ''))}</th>`).join('') + '</tr></thead>' +
        '<tbody>' + body.map(r => {
            return '<tr>' + head.map((_, i) => `<td>${escapeHtml(String(r[i] !== undefined ? r[i] : ''))}</td>`).join('') + '</tr>';
        }).join('') + '</tbody>';

    if (footer) footer.textContent = `${rows.length - 1} ligne(s) - ${head.length} colonne(s)`;
}

function clearPreview() {
    const sec = document.getElementById('filePreviewSection');
    const inp = document.getElementById('fileInput');
    if (sec) sec.style.display = 'none';
    if (inp) inp.value = '';
}

async function uploadFile() {
    const input = document.getElementById('fileInput');
    const domain = document.getElementById('domainSelect') ? document.getElementById('domainSelect').value : null;
    const btn = document.getElementById('btnImport');

    if (!input || !input.files[0]) { showToast('Choisissez un fichier'); return; }
    if (!domain) { showToast('Choisissez un domaine'); return; }

    const fd = new FormData();
    fd.append('file', input.files[0]);
    fd.append('domain', domain);

    const pb = document.getElementById('progressBar');
    const pf = document.getElementById('progressFill');
    if (pb) pb.style.display = 'block';
    if (pf) pf.style.width = '0%';
    if (btn) btn.disabled = true;
    hideResult();

    try {
        const r = await fetch(`${API_BASE}/import`, { method: 'POST', body: fd, signal: AbortSignal.timeout(60000) });
        const d = await r.json();
        if (d.error) throw new Error(d.error);

        showResult('ok', `Import réussi - ${domain}`, `${fmt(d.inserted || d.rows_inserted || 0)} ligne(s) insérée(s)`);
        showToast(`Import ${domain} terminé`);
        clearPreview();
        loadHistory();
        loadAllData();
    } catch (e) {
        showResult('err', "Erreur d'import", e.message);
        showToast('Erreur : ' + e.message);
    } finally {
        if (btn) btn.disabled = false;
        setTimeout(() => {
            if (pb) pb.style.display = 'none';
            if (pf) pf.style.width = '0%';
        }, 1500);
    }
}

// ── HISTORIQUE ───────────────────────────────────────────────────
async function loadHistory() {
    const tbody = document.getElementById('historyBody');
    if (tbody) tbody.innerHTML = '<tr><td colspan="10" class="empty-history">Chargement...</td></tr>';

    try {
        const r = await fetch(`${API_BASE}/history`, { signal: AbortSignal.timeout(8000) });
        const d = await r.json();
        if (d.error) throw new Error(d.error);

        _historyAll = Array.isArray(d) ? d : (d.history || []);
        renderHistory();
        renderHistoryStats();
    } catch (e) {
        console.error(e);
        if (tbody) tbody.innerHTML = `<tr><td colspan="10" class="empty-history" style="color:var(--red)">Erreur : ${e.message}</td></tr>`;
    }
}

function filterHistory(filter, btn) {
    _historyFilter = filter;
    document.querySelectorAll('#historyFilters .filter-btn').forEach(b => b.classList.remove('active'));
    if (btn) btn.classList.add('active');
    renderHistory();
}

function renderHistory() {
    const tbody = document.getElementById('historyBody');
    if (!tbody) return;

    const rows = _historyFilter === 'all'
        ? _historyAll
        : _historyAll.filter(h => h.domain === _historyFilter);

    if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="10" class="empty-history">Aucun import pour ce domaine</td></tr>';
        return;
    }

    tbody.innerHTML = rows.map((h, i) => {
        const st = h.status === 'ok' ? '<span class="badge badge-cleared">OK</span>' :
                   h.status === 'partial' ? '<span class="badge" style="background:#f59e0b22;color:#f59e0b">Partiel</span>' :
                   '<span class="badge badge-uncleared">Erreur</span>';

        const dt = h.imported_at ? new Date(h.imported_at) : null;
        const date = dt ? dt.toLocaleDateString('fr-FR') : '-';
        const time = dt ? dt.toLocaleTimeString('fr-FR') : '-';

        return `<tr>
            <td>${rows.length - i}</td>
            <td style="max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(h.filename || h.file_name || '-')}</td>
            <td><span style="color:${domColor(h.domain)};font-weight:600">${escapeHtml(h.domain || '-')}</span></td>
            <td><code style="font-size:.75rem">${escapeHtml(h.table_name || '-')}</code></td>
            <td>${fmt(h.rows_read || 0)}</td>
            <td>${fmt(h.rows_inserted || 0)}</td>
            <td>${st}</td>
            <td>${date}</td>
            <td>${time}</td>
            <td><button class="btn btn-danger btn-sm" onclick="confirmDeleteHistory(${h.id})">Suppr.</button></td>
        </tr>`;
    }).join('');
}

function renderHistoryStats() {
    const total    = _historyAll.length;
    const inserted = _historyAll.reduce((s, h) => s + (h.rows_inserted || 0), 0);
    const partial  = _historyAll.filter(h => h.status === 'partial').length;
    const errors   = _historyAll.filter(h => h.status === 'error').length;

    set('hStatTotal',    total + ' import(s)');
    set('hStatInserted', fmt(inserted) + ' lignes insérées');
    set('hStatPartial',  partial > 0 ? partial + ' partiels' : '');
    set('hStatError',    errors > 0 ? errors + ' erreur(s)' : '');
}

function confirmDeleteHistory(id) {
    openConfirm(
        'Supprimer cette entrée ?',
        "Seule l'entrée d'historique est supprimée. Les données restent intactes.",
        '',
        async () => {
            try {
                await fetch(`${API_BASE}/history/${id}`, { method: 'DELETE', signal: AbortSignal.timeout(5000) });
                showToast('Entrée supprimée');
                loadHistory();
            } catch (e) {
                showToast('Erreur : ' + e.message);
            }
        }
    );
}

function confirmClearAll() {
    openConfirm(
        "Supprimer tout l'historique ?",
        'Toutes les entrées seront effacées. Les données restent intactes.',
        _historyAll.length + ' entrée(s)',
        async () => {
            try {
                await fetch(`${API_BASE}/history`, { method: 'DELETE', signal: AbortSignal.timeout(8000) });
                showToast('Historique effacé');
                _historyAll = [];
                renderHistory();
                renderHistoryStats();
            } catch (e) {
                showToast('Erreur : ' + e.message);
            }
        }
    );
}

// ── CONFIRM DIALOG ───────────────────────────────────────────────
function openConfirm(title, msg, info, callback) {
    set('confirmTitle', title);
    set('confirmMsg',   msg);
    set('confirmInfo',  info);
    _confirmCallback = callback;

    const overlay = document.getElementById('confirmOverlay');
    if (overlay) overlay.style.display = 'flex';
}

function closeConfirm() {
    _confirmCallback = null;
    const overlay = document.getElementById('confirmOverlay');
    if (overlay) overlay.style.display = 'none';
}

// ── UTILITAIRES ──────────────────────────────────────────────────
function set(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
}

function fmt(n) {
    return Number(n).toLocaleString('fr-FR');
}

function showToast(msg) {
    const t = document.getElementById('toast');
    if (!t) return;
    t.textContent = msg;
    t.style.display = 'block';
    setTimeout(() => { t.style.display = 'none'; }, 3500);
}

function escapeHtml(text) {
    if (text == null) return '';
    const div = document.createElement('div');
    div.textContent = String(text);
    return div.innerHTML;
}

function showResult(type, title, detail) {
    const banner = document.getElementById('resultBanner');
    if (!banner) return;
    banner.style.display = 'flex';
    banner.className = 'result-banner result-' + type;
    set('resultTitle', title);
    set('resultDetail', detail);
}

function hideResult() {
    const b = document.getElementById('resultBanner');
    if (b) b.style.display = 'none';
}

// ── EXPOSITION DES FONCTIONS GLOBALES (pour onclick HTML) ────────
window.setFilter           = setFilter;
window.setDomain           = setDomain;
window.uploadFile          = uploadFile;
window.confirmDeleteHistory = confirmDeleteHistory;
window.confirmClearAll     = confirmClearAll;
window.closeConfirm        = closeConfirm;
window.filterHistory       = filterHistory;