// Page render and navigation: which view is shown, button handlers.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

function render(){
  // Search is open in its own panel: keep the Daily / Timeline / Report sub-rows hidden while a data redraw runs.
  const searchPanel = document.getElementById('searchView');
  if (searchPanel && !searchPanel.classList.contains('hidden')) {
    ['timelineBar', 'dailyBar', 'reportBar', 'predictBar', 'countryBar', 'searchBar'].forEach(id => {
      const el = document.getElementById(id); if (el) el.classList.add('hidden');
    });
    ['statsLabel', 'stats', 'reports', 'foot', 'predictNote', 'disclaimer'].forEach(id => {
      const el = document.getElementById(id); if (el) el.classList.add('hidden');
    });
    return;
  }
  setActive();
  // Settings is a panel on this page. While it is open, the daily summary and the list stay hidden,
  // even when a timer or the first data load redraws the page.
  const setPanel = document.getElementById('settingsView');
  if (setPanel && !setPanel.classList.contains('hidden')) {
    ['statsLabel', 'stats', 'reports', 'foot', 'predictNote', 'disclaimer'].forEach(id => {
      const el = document.getElementById(id); if (el) el.classList.add('hidden');
    });
    return;
  }
  document.getElementById('searchBar').classList.toggle('hidden', !['weekly', 'monthly', 'all'].includes(view));
  const isPredict = view === 'predict';
  const isAnalysis = isPredict && predictMode === 'analysis';
  const isCountry = view === 'country';
  document.getElementById('stats').classList.toggle('hidden', isPredict || isCountry);
  document.getElementById('statsLabel').classList.toggle('hidden', isPredict || isCountry);
  document.getElementById('foot').classList.toggle('hidden', isPredict || isCountry || view === 'daily' || view === 'report');
  document.getElementById('predictNote').textContent = '';
  // On Analysis the disclaimer and "Last update" line are hidden (as before); Dashboard and Warnings keep them.
  document.getElementById('disclaimer').classList.toggle('hidden', isAnalysis);
  document.getElementById('status').classList.toggle('hidden', isAnalysis);
  if (isPredict && predictMode === 'risk') {
    // On this PC (local admin site only) the tab shows the local forecast page. On the public site it stays "Coming soon".
    // A timed redraw must not reload the frame while someone is reading it.
    if (document.getElementById('riskFrame')) return;
    const localHost = location.hostname === '127.0.0.1' || location.hostname === 'localhost';
    document.getElementById('reports').innerHTML = localHost
      ? '<iframe id="riskFrame" src="/forecast?embed=1" title="Risk Forecast" style="width:100%;height:1800px;border:0;display:block"></iframe>'
      : '<div class="cw-box"><h3 style="margin:14px 0 6px">Risk Forecast</h3><p style="margin:0">Coming soon. This page will show the forecast built from the database.</p></div>';
    return;
  }
  if (isPredict && predictMode === 'dashboard') { renderDashboard(); return; }
  if (isPredict && predictMode === 'warnings') { renderWarnings(); return; }
  if (isAnalysis){
    predictBarOn('analysis');
    document.getElementById('reports').innerHTML = '';
    const ps = predictions && predictions.sections || {};
    const names = [['overall', 'Overall']];
    document.getElementById('predictNote').innerHTML = '<div class="cw-box">' + (predictions ? names.map(([k, l]) =>
      `<h3 style="margin:14px 0 6px">${l}</h3>` + predictBlockHtml(ps[k])).join('')
      : '<p style="margin:0">Predictions are not available yet.</p>') + '</div>';
    return;
  }
  if (isCountry){
    document.getElementById('reports').innerHTML = countryWatchHtml(cwSub);
    return;
  }
  if (view === 'daily') renderDaily();
  else if (view === 'report') renderReport();
  else renderAll();
  // Weekly, Monthly and Show all: two copy buttons (this page / all news). Daily keeps one.
  const paged = view === 'weekly' || view === 'monthly' || view === 'all' || (view === 'daily' && dailyMode === 'live');
  document.getElementById('copyPage').classList.toggle('hidden', !paged);
  document.getElementById('searchBar').classList.toggle('hidden', !(view === 'weekly' || view === 'monthly' || view === 'all'));
  document.getElementById('copyText').textContent = paged ? 'Copy all news' : 'Copy text';
}

function replay(id){ const el = document.getElementById(id); el.classList.remove('enter'); void el.offsetWidth; el.classList.add('enter'); }
document.getElementById('q').addEventListener('input', () => { curPage = 1; render(); });
function go(v){ view = v; curPage = 1; numBlock = 0; if (v === 'daily') dailyMode = 'latest'; document.querySelectorAll('.sel-cb:checked').forEach(cb => { cb.checked = false; const c = cb.closest('.cell'); if (c) c.classList.remove('selected'); }); updateSelFloat(); render(); replay('reports'); replay('stats'); }
document.getElementById('btnDaily').addEventListener('click', () => go('daily'));
document.getElementById('btnWeekly').addEventListener('click', () => go('weekly'));
document.getElementById('btnMonthly').addEventListener('click', () => go('monthly'));
document.getElementById('btnAll').addEventListener('click', () => go('all'));
document.getElementById('btnCountry').addEventListener('click', () => go('country'));
document.getElementById('countryBar').addEventListener('click', e => {
  const b = e.target.closest('.sub-btn'); if (!b) return;
  cwSub = b.dataset.sub; curPage = 1; numBlock = 0; render();
});
document.getElementById('btnReport').addEventListener('click', () => go('report'));
document.getElementById('reportBar').addEventListener('click', e => {
  const sub = e.target.closest('.rpt-sub');
  if (sub) { reportMode = sub.dataset.m; curPage = 1; numBlock = 0; render(); }
});
document.getElementById('reports').addEventListener('click', async e => {
  const txt = e.target.closest('.rpt-text');
  if (txt) {
    // Warnings have two buttons (data-copy="page" / "all"); other pages keep the single Text button.
    const text = txt.dataset.copy === 'page' ? rptPageText : rptText;
    const label = txt.textContent;
    try { await navigator.clipboard.writeText(text); txt.textContent = 'Copied ✓'; }
    catch (err) { txt.textContent = 'Copy failed'; }
    setTimeout(() => { txt.textContent = label; }, 1500);
    return;
  }
  const shr = e.target.closest('.rpt-share');
  if (!shr) return;
  try {
    const canvas = await html2canvas(document.getElementById('rptBox'), {backgroundColor:'#1f3354', scale:2});
    const blob = await new Promise(res => canvas.toBlob(res, 'image/png'));
    const file = new File([blob], 'cyber-watch-' + reportMode + '-summary.png', {type:'image/png'});
    if (navigator.canShare && navigator.canShare({files:[file]})) {
      try { await navigator.share({files:[file], title:'Cyber Watch'}); shr.textContent = 'Shared ✓'; }
      catch (err) { if (err && err.name === 'AbortError') { shr.textContent = 'Share'; return; } throw err; }
      return;
    }
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = file.name; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    shr.textContent = 'Image saved ✓';
  } catch (err) { shr.textContent = 'Share failed'; }
});

document.getElementById('btnPredict').addEventListener('click', () => { predictMode = 'dashboard'; go('predict'); });
document.getElementById('predictBar').addEventListener('click', e => {
  const sub = e.target.closest('.rpt-sub');
  if (sub) { predictMode = sub.dataset.m; curPage = 1; render(); }
});
document.getElementById('btnLatest').addEventListener('click', () => { dailyMode = 'latest'; render(); });
document.getElementById('btnLive').addEventListener('click', async () => {
  const btn = document.getElementById('btnLive');
  btn.textContent = 'Refreshing…';
  try { await load(); } catch (e) { /* keep current data if refresh fails */ }
  updateLine();
  btn.textContent = 'Live (Refresh)';
  liveEnd = Date.now();
  liveStart = liveEnd - 60 * 60 * 1000; // 1 hour before the click
  dailyMode = 'live';
  curPage = 1; numBlock = 0;
  render();
});

document.getElementById('copyPage').addEventListener('click', () => openFmtMenu(pageItems, 'This page'));
document.getElementById('copyText').addEventListener('click', () => openFmtMenu(viewItems, 'All news'));
// The local Risk Forecast page reports its height so the tab frame fits it without a scrollbar.
window.addEventListener('message', e => {
  if (e.origin !== location.origin || !e.data || !e.data.cwForecastHeight) return;
  const f = document.getElementById('riskFrame');
  if (f && e.source === f.contentWindow) f.style.height = (e.data.cwForecastHeight + 20) + 'px';
});
