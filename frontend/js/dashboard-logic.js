/**
 * DRS 003 — Dashboard Logic (VERSION CORRIGÉE)
 * Managed Data & API interactions
 */
let currentFilter = 'all';
let currentDomain = 'all';
let autoRefresh = null;

// On load
document.addEventListener('DOMContentLoaded', () => {
    loadTheme();
    initClock();
    checkDbStatus();
    loadAllData();
    
    // Auto-refresh every 30 seconds (was 5 minutes)
    autoRefresh = setInterval(loadAllData, 30000);
});

function initClock() {
    const el = document.getElementById('navTime');
    if (!el) return;
    const update = () => {
        el.textContent = new Date().toLocaleString('fr-FR', {
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit'
        });
    };
    update();
    setInterval(update, 1000);
}

async function checkDbStatus() {
    const dot = document.getElementById('connDot');
    const txt = document.getElementById('connTxt');
    const badge = document.getElementById('dbBadge');
    
    try {
        const r = await fetch('/api/status');
        const d = await r.json();
        
        if (d.status === 'ok') {
            dot.className = 'conn-dot ok';
            txt.textContent = `Connecté : ${d.host} / ${d.database}`;
            if (badge) {
                badge.className = 'hbadge hb-live';
                badge.textContent = 'MySQL : Connecté';
            }
        } else {
            dot.className = 'conn-dot err';
            txt.textContent = "Erreur de connexion MySQL";
            if (badge) {
                badge.className = 'hbadge badge-ko';
                badge.textContent = 'Déconnecté';
            }
        }
    } catch (e) {
        dot.className = 'conn-dot err';
        txt.textContent = "Serveur Backend hors ligne";
    }
}

// ── FILTERS ──────────────────────────────────────────────
function setFilter(status) {
    currentFilter = status;
    document.querySelectorAll('.tg').forEach(b => b.classList.remove('active'));
    document.getElementById('f' + status.charAt(0).toUpperCase() + status.slice(1)).classList.add('active');
    loadAllData();
}

function setDomain(domain, btn) {
    currentDomain = domain;
    document.querySelectorAll('.db-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    
    const b1 = document.getElementById('badgeDom');
    const b2 = document.getElementById('badgeDom2');
    if (b1) b1.textContent = domain === 'all' ? 'Tous' : domain;
    if (b2) b2.textContent = domain === 'all' ? 'Tous' : domain;
    
    loadAllData();
}

// ── DATA LOADING ──────────────────────────────────────────
async function loadAllData() {
    const lb = document.getElementById('loadingBar');
    if (lb) lb.classList.add('show');
    
    const params = `?domain=${currentDomain}&status=${currentFilter}`;
    
    try {
        const [stats, top10, bagots, weekly, severity, history] = await Promise.all([
            fetch('/api/stats' + params).then(r => r.json()),
            fetch('/api/top10' + params).then(r => r.json()),
            fetch('/api/bagots' + params).then(r => r.json()),
            fetch('/api/weekly' + params).then(r => r.json()),
            fetch('/api/severity' + params).then(r => r.json()),
            fetch('/api/history').then(r => r.json())
        ]);
        
        updateKPIs(stats);
        renderTop10(top10.sites || []);
        renderBagots(bagots.bagots || []);
        renderWeeklyChart(weekly.weekly || {});
        renderSeverityChart(severity.severity || {});
        renderDonutChart(stats);
        renderRateChart(stats);
        renderStatusChart(stats);
        renderHistory(history);
        
        document.getElementById('lastUpd').textContent = `Dernière mise à jour : ${new Date().toLocaleTimeString()}`;
        document.getElementById('filterBadge').className = (currentFilter !== 'all' || currentDomain !== 'all') ? 'filter-active-badge show' : 'filter-active-badge';
        document.getElementById('filterBadge').textContent = `${currentDomain} / ${currentFilter}`;
        
    } catch (e) {
        console.error("Data load failed:", e);
        showToast("Erreur lors de la récupération des données");
    } finally {
        if (lb) lb.classList.remove('show');
    }
}

function updateKPIs(d) {
    if (!d || d.error) return;
    
    const animate = (id, val) => {
        const el = document.getElementById(id);
        if (!el) return;
        el.textContent = val.toLocaleString();
        el.classList.add('loaded');
    };
    
    animate('kTotal', d.total || 0);
    animate('kCleared', d.cleared || 0);
    animate('kUncleared', d.uncleared || 0);
    
    const rateEl = document.getElementById('kRate');
    if (rateEl) {
        rateEl.textContent = (d.rate || 0) + '%';
        rateEl.style.color = d.rate > 80 ? 'var(--green)' : d.rate > 50 ? 'var(--yellow)' : 'var(--red)';
    }
    
    const ts = new Date().toLocaleTimeString();
    ['kTotalTs', 'kClearedTs', 'kUnclearedTs', 'kRateTs'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.textContent = 'Mis à jour à ' + ts;
    });
}

// ── CHARTS ────────────────────────────────────────────────
window.charts = {};

function initChart(id, type, data, options = {}) {
    const ctx = document.getElementById(id);
    if (!ctx) return null;
    if (window.charts[id]) window.charts[id].destroy();
    
    const colors = getThemeColors();
    const defaults = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: { labels: { color: colors.text, font: { size: 10, weight: '600' } } },
            tooltip: {
                backgroundColor: colors.surface,
                titleColor: colors.text,
                bodyColor: colors.text,
                borderColor: colors.grid,
                borderWidth: 1
            }
        },
        scales: type !== 'doughnut' && type !== 'pie' ? {
            x: { grid: { color: colors.grid }, ticks: { color: colors.text, font: { size: 9 } } },
            y: { grid: { color: colors.grid }, ticks: { color: colors.text, font: { size: 9 } } }
        } : {}
    };
    
    const finalOps = { ...defaults, ...options };
    if (options.plugins) finalOps.plugins = { ...defaults.plugins, ...options.plugins };
    if (options.scales) finalOps.scales = { ...defaults.scales, ...options.scales };
    
    window.charts[id] = new Chart(ctx, { type, data, options: finalOps });
    return window.charts[id];
}

function renderWeeklyChart(data) {
    if (!data || typeof data !== 'object') return;
    
    const weeks = [];
    const cleared = [];
    const uncleared = [];
    
    Object.values(data).forEach(domainData => {
        if (Array.isArray(domainData)) {
            domainData.forEach(item => {
                const week = item.day;
                const existing = weeks.findIndex(w => w === week);
                if (existing === -1) {
                    weeks.push(week);
                    cleared.push(item.total || 0);
                    uncleared.push(0);
                } else {
                    cleared[existing] += item.total || 0;
                }
            });
        }
    });
    
    initChart('cWeekly', 'bar', {
        labels: weeks.slice(0, 8),
        datasets: [
            { label: 'Cleared', data: cleared.slice(0, 8), backgroundColor: 'rgba(52,199,89,0.7)', borderRadius: 4 },
            { label: 'Uncleared', data: uncleared.slice(0, 8), backgroundColor: 'rgba(255,59,48,0.7)', borderRadius: 4 }
        ]
    }, { scales: { x: { stacked: true }, y: { stacked: true } } });
}

function renderSeverityChart(data) {
    if (!data || typeof data !== 'object') return;
    
    const domains = Object.keys(data);
    const critical = domains.map(d => data[d]?.critical || data[d]?.Critical || 0);
    const major = domains.map(d => data[d]?.major || data[d]?.Major || 0);
    const minor = domains.map(d => data[d]?.minor || data[d]?.Minor || 0);
    
    initChart('cSeverity', 'line', {
        labels: domains,
        datasets: [
            { label: 'Critique', data: critical, borderColor: '#ff3b30', tension: 0.3, fill: false },
            { label: 'Majeur', data: major, borderColor: '#FF7900', tension: 0.3, fill: false },
            { label: 'Mineur', data: minor, borderColor: '#ff9f0a', tension: 0.3, fill: false }
        ]
    });
}

function renderDonutChart(stats) {
    if (!stats || !stats.domains) return;
    
    const domains = Object.keys(stats.domains);
    const totals = domains.map(d => stats.domains[d].total);
    
    initChart('cDonut', 'doughnut', {
        labels: domains,
        datasets: [{
            data: totals,
            backgroundColor: ['#FF7900', '#0a84ff', '#34c759', '#ff9f0a', '#bf5af2'],
            borderWidth: 0
        }]
    }, { cutout: '70%' });
}

function renderRateChart(stats) {
    if (!stats || !stats.domains) return;
    
    const domains = Object.keys(stats.domains);
    const rates = domains.map(d => stats.domains[d].rate);
    
    initChart('cRate', 'polarArea', {
        labels: domains,
        datasets: [{
            data: rates,
            backgroundColor: ['rgba(255,121,0,0.5)', 'rgba(10,132,255,0.5)', 'rgba(52,199,89,0.5)', 'rgba(255,159,10,0.5)', 'rgba(191,90,242,0.5)']
        }]
    });
}

function renderStatusChart(stats) {
    if (!stats || !stats.domains) return;
    
    const domains = Object.keys(stats.domains);
    const cleared = domains.map(d => stats.domains[d].cleared);
    const uncleared = domains.map(d => stats.domains[d].uncleared);
    
    initChart('cStatus', 'bar', {
        labels: domains,
        datasets: [
            { label: 'Cleared', data: cleared, backgroundColor: '#34c759' },
            { label: 'Uncleared', data: uncleared, backgroundColor: '#ff3b30' }
        ]
    }, { indexAxis: 'y' });
}

function renderTop10(data) {
    const body = document.getElementById('top10Body');
    if (!body) return;
    body.innerHTML = '';
    
    if (!data || data.length === 0) {
        body.innerHTML = '<tr class="empty-row"><td colspan="4">Aucune donnée trouvée</td></tr>';
        return;
    }
    
    const max = data[0].total || data[0].count || 1;
    data.forEach((r, i) => {
        const count = r.total || r.count || 0;
        const pct = Math.round((count / max) * 100);
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td><div class="rank ${i < 3 ? 'r' + (i + 1) : ''}">${i + 1}</div></td>
            <td style="font-weight:600">${escapeHtml(r.site || r.name || 'N/A')}</td>
            <td><span class="cpill">${count.toLocaleString()}</span></td>
            <td>
                <div style="display:flex;align-items:center;gap:8px">
                    <div style="flex:1;height:4px;background:var(--surface2);border-radius:2px;overflow:hidden">
                        <div style="width:${pct}%;height:100%;background:var(--orange)"></div>
                    </div>
                    <span style="font-size:10px;color:var(--muted);width:24px">${pct}%</span>
                </div>
            </td>
        `;
        body.appendChild(tr);
    });
}

function renderBagots(data) {
    const body = document.getElementById('bagotBody');
    if (!body) return;
    body.innerHTML = '';
    
    if (!data || data.length === 0) {
        body.innerHTML = '<tr class="empty-row"><td colspan="4">Aucun bagot détecté</td></tr>';
        return;
    }
    
    const max = data[0].occurrences || data[0].count || 1;
    data.forEach((r, i) => {
        const count = r.occurrences || r.count || 0;
        const pct = Math.round((count / max) * 100);
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td><div class="rank ${i < 3 ? 'r' + (i + 1) : ''}">${i + 1}</div></td>
            <td style="font-weight:600">${escapeHtml(r.site || 'N/A')}</td>
            <td><span class="cpill" style="background:rgba(10,132,255,0.1);color:var(--blue)">${count.toLocaleString()}</span></td>
            <td>
                <div style="display:flex;align-items:center;gap:8px">
                    <div style="flex:1;height:4px;background:var(--surface2);border-radius:2px;overflow:hidden">
                        <div style="width:${pct}%;height:100%;background:var(--blue)"></div>
                    </div>
                    <span style="font-size:10px;color:var(--muted);width:24px">${pct}%</span>
                </div>
            </td>
        `;
        body.appendChild(tr);
    });
    
    initChart('cBagots', 'bar', {
        labels: data.map(r => r.site),
        datasets: [{ label: 'Occurrences', data: data.map(r => r.occurrences || r.count), backgroundColor: 'rgba(10,132,255,0.6)', borderRadius: 4 }]
    }, { indexAxis: 'y' });
}

// ── IMPORT ───────────────────────────────────────────────
function onFileSelect(input) {
    const label = document.getElementById('fileLabel');
    if (input.files && input.files[0]) {
        label.textContent = input.files[0].name;
        label.style.color = 'var(--orange)';
    } else {
        label.textContent = "Aucun fichier sélectionné";
        label.style.color = 'var(--muted)';
    }
}

async function doClassify() {
    const file = document.getElementById('fileInput').files[0];
    if (!file) return showToast("Veuillez choisir un fichier");
    
    const formData = new FormData();
    formData.append('file', file);
    
    const res = document.getElementById('importResult');
    const pb = document.getElementById('pb');
    const pf = document.getElementById('pf');
    
    res.textContent = "Classification en cours...";
    pb.classList.add('show');
    pf.style.width = '30%';
    
    try {
        const r = await fetch('/api/classify', { method: 'POST', body: formData });
        const text = await r.text();
        let d;
        try {
            d = JSON.parse(text);
        } catch (je) {
            console.error("Non-JSON response:", text);
            throw new Error("Réponse non JSON reçue du serveur.");
        }
        
        pf.style.width = '100%';
        
        if (d.status === 'ok') {
            res.style.color = 'var(--green)';
            res.innerHTML = `Classification OK : <b>${d.rows_inserted}</b> alarmes importées.<br><small>${d.message}</small>`;
            loadAllData();
        } else {
            res.style.color = 'var(--red)';
            res.textContent = "Erreur : " + (d.error || d.message);
        }
    } catch (e) {
        res.style.color = 'var(--red)';
        res.textContent = "Erreur serveur : " + e.message;
    } finally {
        setTimeout(() => pb.classList.remove('show'), 4000);
    }
}

async function doImport() {
    const file = document.getElementById('fileInput').files[0];
    const domain = document.getElementById('domainSel').value;
    if (!file) return showToast("Veuillez choisir un fichier");
    
    const formData = new FormData();
    formData.append('file', file);
    formData.append('domain', domain);
    
    const res = document.getElementById('importResult');
    const pb = document.getElementById('pb');
    const pf = document.getElementById('pf');
    
    res.textContent = "Importation...";
    pb.classList.add('show');
    pf.style.width = '50%';
    
    try {
        const r = await fetch('/api/import', { method: 'POST', body: formData });
        const d = await r.json();
        
        pf.style.width = '100%';
        
        if (d.status === 'ok' || d.status === 'partial') {
            res.style.color = 'var(--green)';
            res.textContent = d.message;
            loadAllData();
        } else {
            res.style.color = 'var(--red)';
            res.textContent = "Erreur : " + d.error;
        }
    } catch (e) {
        res.style.color = 'var(--red)';
        res.textContent = "Erreur serveur : " + e.message;
    } finally {
        setTimeout(() => pb.classList.remove('show'), 4000);
    }
}

async function doTrain() {
    const file = document.getElementById('fileInput').files[0];
    const domain = document.getElementById('trainDomainSel').value;
    if (!file) return showToast("Choisissez un fichier de référence");
    
    const formData = new FormData();
    formData.append('file', file);
    formData.append('domain', domain);
    
    const res = document.getElementById('importResult');
    res.textContent = "Enrichissement du modèle...";
    
    try {
        const r = await fetch('/api/train', { method: 'POST', body: formData });
        const d = await r.json();
        if (d.status === 'ok') {
            res.style.color = 'var(--blue)';
            res.textContent = d.message;
        } else {
            res.style.color = 'var(--red)';
            res.textContent = d.error;
        }
    } catch (e) {
        res.textContent = "Erreur : " + e.message;
    }
}

// ── HISTORY ──────────────────────────────────────────────
function renderHistory(data) {
    const body = document.getElementById('histBody');
    if (!body) return;
    body.innerHTML = '';
    
    if (!Array.isArray(data) || data.length === 0) {
        body.innerHTML = '<tr><td colspan="7" style="text-align:center;padding:12px;color:var(--muted)">Aucun historique</td></tr>';
        return;
    }
    
    data.forEach(h => {
        const tr = document.createElement('tr');
        const st = h.status === 'ok' ? 'badge-ok' : h.status === 'partial' ? 'badge-or' : 'badge-ko';
        tr.innerHTML = `
            <td style="padding:6px 8px">${h.id}</td>
            <td style="padding:6px 8px"><b>${escapeHtml(h.file_name)}</b></td>
            <td style="padding:6px 8px"><span class="badge badge-mu">${escapeHtml(h.domain)}</span></td>
            <td style="padding:6px 8px">${h.rows_inserted} / ${h.rows_read}</td>
            <td style="padding:6px 8px"><span class="badge ${st}">${h.status}</span></td>
            <td style="padding:6px 8px;font-size:10px">${h.imported_at}</td>
            <td style="padding:6px 8px"><button class="btn btn-ghost btn-sm" onclick="deleteHistory(${h.id})">Suppr.</button></td>
        `;
        body.appendChild(tr);
    });
}

async function deleteHistory(id) {
    if (!confirm("Supprimer cette entrée de l'historique ?")) return;
    try {
        await fetch(`/api/history/${id}`, { method: 'DELETE' });
        loadAllData();
    } catch (e) {
        showToast("Erreur suppression");
    }
}

// ── UTILS ────────────────────────────────────────────────
function showToast(msg) {
    const t = document.getElementById('toast') || createToastEl();
    t.textContent = msg;
    t.classList.add('show');
    setTimeout(() => t.classList.remove('show'), 3000);
}

function createToastEl() {
    const t = document.createElement('div');
    t.id = 'toast';
    t.className = 'toast-notification';
    document.body.appendChild(t);
    return t;
}

function toggleZoom(el) {
    const bg = document.querySelector('.zoom-bg') || createZoomBg();
    if (el.classList.contains('zoomed')) {
        el.classList.remove('zoomed');
        bg.classList.remove('show');
    } else {
        document.querySelectorAll('.cb.zoomed').forEach(c => c.classList.remove('zoomed'));
        el.classList.add('zoomed');
        bg.classList.add('show');
    }
}

function createZoomBg() {
    const bg = document.createElement('div');
    bg.className = 'zoom-bg';
    bg.onclick = () => {
        document.querySelectorAll('.cb.zoomed').forEach(c => c.classList.remove('zoomed'));
        bg.classList.remove('show');
    };
    document.body.appendChild(bg);
    return bg;
}

function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function getThemeColors() {
    const isDark = document.documentElement.classList.contains('dark') || document.body.classList.contains('dark-mode');
    return {
        text: isDark ? '#e5e7eb' : '#1f2937',
        surface: isDark ? '#1f2937' : '#ffffff',
        grid: isDark ? '#374151' : '#e5e7eb'
    };
}

function loadTheme() {
    const saved = localStorage.getItem('dashboard_theme');
    if (saved === 'dark') {
        document.documentElement.classList.add('dark');
    }
}

// ── MAINTENANCE / CLEAR ───────────────────────────────────
function showClearModal() {
    document.getElementById('clearModal').classList.add('show');
}

function closeClearModal() {
    document.getElementById('clearModal').classList.remove('show');
}

function confirmClear() {
    closeClearModal();
    document.getElementById('authModal').classList.add('show');
}

function closeAuthModal() {
    document.getElementById('authModal').classList.remove('show');
    document.getElementById('authPassword').value = '';
    document.getElementById('authError').textContent = '';
}

async function confirmAuth() {
    const pwd = document.getElementById('authPassword').value;
    const dom = document.getElementById('clearDomSel').value;
    
    if (pwd !== 'admin') {
        document.getElementById('authError').textContent = "Mot de passe incorrect";
        return;
    }
    
    try {
        const r = await fetch(`/api/clear`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ domain: dom })
        });
        const d = await r.json();
        if (d.status === 'ok') {
            showToast("Données supprimées");
            closeAuthModal();
            loadAllData();
        } else {
            showToast("Erreur : " + d.error);
        }
    } catch (e) {
        showToast("Erreur serveur");
    }
}

// ── NETTOYAGE ────────────────────────────────────────────
window.addEventListener('beforeunload', () => {
    if (autoRefresh) {
        clearInterval(autoRefresh);
        autoRefresh = null;
    }
});