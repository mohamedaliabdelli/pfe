/**
 * Logique commune à toutes les pages de domaine (VSWR, Clock, RTWP, ENV, Impact).
 * Initialise les graphiques, charge les données du domaine,
 * affiche les sites sous forme de tableau paginé avec recherche,
 * et gère le panneau de détail des alarmes par site.
 */
fetch(`${window.API_BASE_URL}/dashboard`)

let activeStatus = 'all';
let allSites     = [];
let filteredSites= [];
let currentPage  = 1;
const PAGE_SIZE  = 15;
window.charts = {};
let selectedSite = null;

// ─────────────────────────────────────────────────
async function apiFetch(path, opts={}) {
  const res = await fetch(API + path, {signal:AbortSignal.timeout(15000), ...opts});
  if (!res.ok) { const e = await res.json().catch(()=>({})); throw new Error(e.error||`HTTP ${res.status}`); }
  return res.json();
}

function setLoading(on) {
  document.getElementById('loadingBar').classList.toggle('show', on);
}

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.classList.add('show');
  clearTimeout(window._tt); window._tt = setTimeout(()=>t.classList.remove('show'), 3500);
}

// ─────────────────────────────────────────────────
function setFilter(f) {
  activeStatus = f;
  ['fAll','fCleared','fUncleared'].forEach(id=>document.getElementById(id)?.classList.remove('active'));
  const map = {all:'fAll',cleared:'fCleared',uncleared:'fUncleared'};
  document.getElementById(map[f])?.classList.add('active');
  const badge = document.getElementById('filterBadge');
  if (badge) {
    badge.textContent = f === 'all' ? '' : f === 'cleared' ? '✓ Cleared' : '✗ Uncleared';
    badge.classList.toggle('show', f !== 'all');
  }
  loadAll();
}

// ─────────────────────────────────────────────────
function initCharts() {
  const styles = getComputedStyle(document.body);
  const theme = {
    text: styles.getPropertyValue('--text').trim(),
    grid: styles.getPropertyValue('--border').trim(),
    surface: styles.getPropertyValue('--surface').trim()
  };
  const domColor = getComputedStyle(document.documentElement).getPropertyValue('--domain-color').trim() || '#FF7900';

  const commonOpts = {
  responsive:true,
  maintainAspectRatio:false,
  plugins:{
    legend:{
      labels:{
        color: theme.text,
        font:{family:'Roboto',size:10},
        boxWidth:10,
        padding:8
      }
    },
    tooltip:{
      backgroundColor: theme.surface,
      borderColor: theme.grid,
      borderWidth:1,
      titleColor: theme.text,
      bodyColor: theme.text,
      padding:9,
      cornerRadius:7,
      titleFont:{family:'Roboto',weight:'700',size:11},
      bodyFont:{family:'Roboto',size:10}
    }
  },
  scales:{
    x:{
      grid:{color: theme.grid},
      ticks:{color: theme.text,font:{size:10,family:'Roboto'}}
    },
    y:{
      grid:{color: theme.grid},
      ticks:{color: theme.text,font:{size:10,family:'Roboto'}}
    }
  }
};

  // Doughnut — top sites
  if (document.getElementById('cDonut')) {
    window.charts.donut = new Chart(document.getElementById('cDonut').getContext('2d'), {
      type:'doughnut',
      data:{labels:[],datasets:[{data:[],backgroundColor:
        ['#FF7900','#0a84ff','#34c759','#ff9f0a','#bf5af2','#ff3b30','#06b6d4','#84cc16','#f97316','#ec4899'],
        borderColor:'#1a1a1a',borderWidth:2,hoverOffset:10}]},
      options:{responsive:true,maintainAspectRatio:false,cutout:'58%',
        plugins:{legend:{position:'right',labels:{color:'rgba(255,255,255,.5)',font:{family:'Roboto',size:10},boxWidth:10}},
                 tooltip:commonOpts.plugins.tooltip}}
    });
  }

  // Bar — cleared vs uncleared par site (top 10)
  if (document.getElementById('cBar')) {
    window.charts.bar = new Chart(document.getElementById('cBar').getContext('2d'), {
      type:'bar',
      data:{labels:[],datasets:[
        {label:'Cleared',  data:[],backgroundColor:'rgba(52,199,89,.7)', borderColor:'#34c759',borderWidth:1.5,borderRadius:4,stack:'s'},
        {label:'Uncleared',data:[],backgroundColor:'rgba(255,59,48,.65)',borderColor:'#ff3b30',borderWidth:1.5,borderRadius:4,stack:'s'},
      ]},
      options:{...commonOpts,scales:{
        x:{...commonOpts.scales.x,stacked:true,ticks:{...commonOpts.scales.x.ticks,maxRotation:35,minRotation:20}},
        y:{...commonOpts.scales.y,stacked:true,beginAtZero:true}}}
    });
  }

  // Sévérité
  if (document.getElementById('cSev')) {
    window.charts.sev = new Chart(document.getElementById('cSev').getContext('2d'), {
      type:'bar',
      data:{labels:['Critical','Major','Minor','Warning'],datasets:[
        {data:[0,0,0,0],backgroundColor:['rgba(255,59,48,.8)','rgba(255,121,0,.8)','rgba(255,159,10,.75)','rgba(10,132,255,.7)'],borderRadius:5}
      ]},
      options:{...commonOpts,plugins:{...commonOpts.plugins,legend:{display:false}}}
    });
  }

  // Taux
  if (document.getElementById('cRate')) {
    window.charts.rate = new Chart(document.getElementById('cRate').getContext('2d'), {
      type:'bar',
      data:{labels:[],datasets:[{label:'% Cleared',data:[],
        backgroundColor:`${domColor}bb`,borderColor:domColor,borderWidth:1.5,borderRadius:5,borderSkipped:false}]},
      options:{...commonOpts,indexAxis:'y',
        scales:{x:{...commonOpts.scales.x,max:100},y:commonOpts.scales.y},
        plugins:{...commonOpts.plugins,legend:{display:false}}}
    });
  }
}

// ─────────────────────────────────────────────────
async function loadAll() {
  setLoading(true);
  const p = `?domain=${encodeURIComponent(DOMAIN)}&status=${activeStatus}`;
  try {
    const [statsRes, sevRes, sitesRes] = await Promise.all([
      apiFetch('/api/stats'   + p),
      apiFetch('/api/severity'+ p),
      apiFetch('/api/sites'   + p),
    ]);

    // KPIs
    const d = statsRes.domains?.find(x=>x.domain===DOMAIN) || {total:0,cleared:0,uncleared:0,rate:0};
    animCount('kTotal',     d.total);
    animCount('kCleared',   d.cleared);
    animCount('kUncleared', d.uncleared);
    document.getElementById('kRate').textContent = d.total>0 ? d.rate+'%' : '—';
    document.getElementById('kRate').classList.toggle('loaded', d.total>0);
    ['kTotal','kCleared','kUncleared'].forEach(id=>document.getElementById(id)?.classList.toggle('loaded',d.total>0));
    document.getElementById('lastUpd').textContent = 'Mis à jour : '+new Date().toLocaleTimeString('fr-FR');

    // Sites
    allSites = sitesRes.sites || [];
    currentPage = 1;
    renderSitesTable();
    renderCharts(allSites, sevRes);

  } catch(e) {
    showToast('❌ ' + e.message);
  } finally {
    setLoading(false);
  }
}

function animCount(id, target) {
  const el = document.getElementById(id);
  if (!el) return;
  const start = parseInt(el.textContent.replace(/\D/g,''))||0;
  if (start===target){el.textContent=target.toLocaleString('fr-FR');return;}
  const dur=500,step=12;let t=0;
  const iv=setInterval(()=>{
    t+=step; const p=Math.min(t/dur,1),e=1-Math.pow(1-p,3);
    el.textContent=Math.round(start+(target-start)*e).toLocaleString('fr-FR');
    if(p>=1)clearInterval(iv);
  },step);
}

// ─────────────────────────────────────────────────
function renderCharts(sites, sevData) {
  const top10 = sites.slice(0,10);

  if (window.charts.donut) {
    window.charts.donut.data.labels = top10.map(s=>s.site.length>16?s.site.slice(0,16)+'…':s.site);
    window.charts.donut.data.datasets[0].data = top10.map(s=>s.total);
    window.charts.donut.update('active');
  }

  if (charts.bar) {
    charts.bar.data.labels   = top10.map(s=>s.site.length>16?s.site.slice(0,16)+'…':s.site);
    charts.bar.data.datasets[0].data = top10.map(s=>s.cleared);
    charts.bar.data.datasets[1].data = top10.map(s=>s.uncleared);
    charts.bar.update('active');
  }

  if (charts.sev && sevData && sevData.length) {
    const d = sevData.find(x=>x.domain===DOMAIN) || {critical:0,major:0,minor:0,warning:0};
    charts.sev.data.datasets[0].data = [d.critical,d.major,d.minor,d.warning];
    charts.sev.update('active');
  }

  if (charts.rate) {
    charts.rate.data.labels = top10.map(s=>s.site.length>16?s.site.slice(0,16)+'…':s.site);
    charts.rate.data.datasets[0].data = top10.map(s=>s.rate);
    charts.rate.update('active');
  }
}

// ─────────────────────────────────────────────────
function filterSites() {
  const q = (document.getElementById('siteSearch')?.value || '').toLowerCase().trim();
  filteredSites = q ? allSites.filter(s=>s.site.toLowerCase().includes(q)) : [...allSites];
  currentPage = 1;
  renderSitesTable();
}

function renderSitesTable() {
  filteredSites = [...allSites];
  const q = (document.getElementById('siteSearch')?.value || '').toLowerCase().trim();
  if (q) filteredSites = allSites.filter(s=>s.site.toLowerCase().includes(q));

  const body   = document.getElementById('sitesBody');
  const countEl= document.getElementById('sitesCount');
  if (!body) return;

  const total  = filteredSites.length;
  const start  = (currentPage-1)*PAGE_SIZE;
  const page   = filteredSites.slice(start, start+PAGE_SIZE);

  if (countEl) countEl.textContent = `${total.toLocaleString('fr-FR')} site(s) affecté(s)`;

  if (!page.length) {
    body.innerHTML = `<tr><td colspan="7" style="text-align:center;padding:28px;color:var(--muted)">📭 Aucun site trouvé</td></tr>`;
    renderPagination(total);
    return;
  }

  body.innerHTML = page.map((s, idx) => {
    const rank = start + idx + 1;
    const rc   = rank===1?'r1':rank===2?'r2':rank===3?'r3':'';
    const rateCls = s.rate >= 70 ? 'good' : s.rate >= 40 ? 'mid' : 'bad';
    const isSelected = selectedSite === s.site;
    return `<tr class="${isSelected?'selected':''}" onclick="openSiteDetail('${escHtml(s.site)}')">
      <td><span class="rank ${rc}">${rank}</span></td>
      <td><div style="font-weight:600;font-size:12px">${s.site}</div></td>
      <td><span class="cpill">${(s.total||0).toLocaleString('fr-FR')}</span></td>
      <td style="color:var(--green)">${(s.cleared||0).toLocaleString('fr-FR')}</td>
      <td><span style="color:${s.uncleared>0?'var(--red)':'var(--muted)'};font-weight:${s.uncleared>0?700:400}">${(s.uncleared||0).toLocaleString('fr-FR')}</span></td>
      <td><span class="rate-pill ${rateCls}">${s.rate}%</span></td>
      <td><span class="badge ${s.uncleared>0?'badge-ko':'badge-ok'}">${s.uncleared>0?'Active':'Effacé'}</span></td>
    </tr>`;
  }).join('');

  renderPagination(total);
}

function escHtml(s) {
  return s.replace(/'/g,"&#39;").replace(/"/g,'&quot;');
}

function renderPagination(total) {
  const el  = document.getElementById('pagination');
  if (!el) return;
  const pages = Math.ceil(total / PAGE_SIZE);
  if (pages <= 1) { el.innerHTML=''; return; }
  const prev = `<button class="btn btn-ghost btn-sm" onclick="goPage(${currentPage-1})" ${currentPage<=1?'disabled':''}>← Préc</button>`;
  const next = `<button class="btn btn-ghost btn-sm" onclick="goPage(${currentPage+1})" ${currentPage>=pages?'disabled':''}>Suiv →</button>`;
  el.innerHTML = `<span>Page ${currentPage} / ${pages}</span><div class="pag-btns">${prev}${next}</div>`;
}

function goPage(p) {
  const pages = Math.ceil(filteredSites.length / PAGE_SIZE);
  if (p < 1 || p > pages) return;
  currentPage = p;
  renderSitesTable();
}

// ─────────────────────────────────────────────────
async function openSiteDetail(site) {
  selectedSite = site;
  renderSitesTable(); // highlight selected row

  document.getElementById('dpSiteName').textContent = site;
  document.getElementById('dpDomain').textContent   = DOMAIN_TITLE;
  document.getElementById('dpBody').innerHTML = `<div class="dp-loading">Chargement des alarmes…</div>`;

  // KPIs du site
  const siteData = allSites.find(s=>s.site===site);
  if (siteData) {
    document.getElementById('dpTotal').textContent    = siteData.total;
    document.getElementById('dpCleared').textContent  = siteData.cleared;
    document.getElementById('dpUncleared').textContent= siteData.uncleared;
  }

  // Ouvre le panel
  document.getElementById('detailOverlay').classList.add('show');
  document.getElementById('detailPanel').classList.add('show');
  document.body.style.overflow = 'hidden';

  // Charge les alarmes
  try {
    const p = `?domain=${encodeURIComponent(DOMAIN)}&site=${encodeURIComponent(site)}&status=${activeStatus}`;
    const data = await apiFetch('/api/site-alarms' + p);
    renderAlarms(data.alarms || []);
  } catch(e) {
    document.getElementById('dpBody').innerHTML = `<div class="dp-empty">❌ ${e.message}</div>`;
  }
}

function renderAlarms(alarms) {
  const body = document.getElementById('dpBody');
  if (!alarms.length) {
    body.innerHTML = `<div class="dp-empty">📭 Aucune alarme pour ce site / filtre</div>`;
    return;
  }

  const SEV_CLS = {critical:'badge-sev-critical',major:'badge-sev-major',minor:'badge-sev-minor',warning:'badge-sev-warning'};

  body.innerHTML = `
    <div class="dp-sec-title">Alarmes (${alarms.length})</div>
    <div class="alarm-list">
      ${alarms.map(a => {
        const sev  = (a.severity||'').toLowerCase();
        const scls = SEV_CLS[sev] || 'badge-mu';
        const iscl = (a.clearance_status||'').toLowerCase() === 'cleared';
        return `<div class="alarm-card">
          <div class="alarm-card-name">${a.name||'—'}</div>
          <div class="alarm-card-meta">
            <span class="badge ${scls}">${a.severity||'—'}</span>
            <span class="badge ${iscl?'badge-ok':'badge-ko'}">${iscl?'Cleared':'Uncleared'}</span>
            ${a.occurrence_times&&parseInt(a.occurrence_times)>1?`<span class="badge badge-sev-warning">×${a.occurrence_times} occurrences</span>`:''}
          </div>
          <div class="alarm-card-row">
            <span><strong>Type :</strong> ${a.alarm_type||'—'}</span>
            ${a.cell_name?`<span><strong>Cellule :</strong> ${a.cell_name}</span>`:''}
          </div>
          <div class="alarm-card-row">
            ${a.first_occurred?`<span><strong>Début :</strong> ${a.first_occurred}</span>`:''}
            ${a.cleared_on?`<span><strong>Effacée :</strong> ${a.cleared_on}</span>`:''}
          </div>
          ${a.additional_information?`<div class="alarm-card-row" style="margin-top:4px;color:var(--muted2);font-size:10px;font-style:italic">${a.additional_information}</div>`:''}
        </div>`;
      }).join('')}
    </div>`;
}

function closeDetail() {
  document.getElementById('detailOverlay').classList.remove('show');
  document.getElementById('detailPanel').classList.remove('show');
  document.body.style.overflow = '';
  selectedSite = null;
  renderSitesTable();
}

// ─────────────────────────────────────────────────
// Zoom charts
let zoomedEl = null;
function toggleZoom(el) {
  if (el.classList.contains('zoomed')) { closeZoom(); return; }
  if (zoomedEl) closeZoom();
  zoomedEl = el; el.classList.add('zoomed');
  document.getElementById('zoomBg').classList.add('show');
  document.body.style.overflow = 'hidden';
  setTimeout(()=>Object.values(charts).forEach(c=>c.resize&&c.resize()),60);
}
function closeZoom() {
  if (zoomedEl){zoomedEl.classList.remove('zoomed');zoomedEl=null;}
  document.getElementById('zoomBg').classList.remove('show');
  document.body.style.overflow='';
  setTimeout(()=>Object.values(charts).forEach(c=>c.resize&&c.resize()),60);
}
document.addEventListener('keydown',e=>{if(e.key==='Escape'){closeZoom();closeDetail();}});

// Clock
setInterval(()=>{ const el=document.getElementById('navTime'); if(el) el.textContent=new Date().toLocaleTimeString('fr-FR'); },1000);

// Init
window.addEventListener('DOMContentLoaded', async ()=>{
  const el=document.getElementById('navTime');
  if(el) el.textContent=new Date().toLocaleTimeString('fr-FR');
  initCharts();
  await loadAll();
  setInterval(loadAll, 60000);
});


// Correction automatique du port
    const currentPort = window.location.port;
    if (currentPort === "5500") {
        window.API_BASE_URL = "http://127.0.0.1:5000/api";
        console.log("✅ Port corrigé automatiquement : 5500 → 5000");
    } else {
        window.API_BASE_URL = `http://127.0.0.1:${currentPort}/api`;
    }