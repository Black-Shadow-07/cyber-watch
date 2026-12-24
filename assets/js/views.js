// Daily, Weekly, Monthly and Show all views, card copy and share buttons, top button state.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

document.getElementById('reports').addEventListener('click', e => {
  const nav = e.target.closest('.pg-nav');
  if (nav) { curPage = Math.max(1, curPage + Number(nav.dataset.dir)); render(); return; }
  const pg = e.target.closest('.pg');
  if (!pg) return;
  curPage = Number(pg.dataset.p);
  render();
  document.getElementById('reports').scrollIntoView({behavior:'smooth', block:'start'});
});
document.getElementById('reports').addEventListener('click', async e => {
  const t = e.target;
  if (!t.matches('.cpt, .cpi, .shr')) return;
  const item = dailyItems[Number(t.dataset.idx)];
  if (!item) return;
  // A Latest table card holds several news (an array); other cards hold one.
  const group = Array.isArray(item);
  if (t.classList.contains('shr')) {
    try { await shareCardImage(t, item); } catch (err) { t.textContent = 'Share failed'; }
    return;
  }
  if (t.classList.contains('cpt')) {
    try { await navigator.clipboard.writeText(group ? textOfGroup(item) : textOf(item)); t.textContent = 'Copied ✓'; }
    catch (err) { t.textContent = 'Copy failed'; }
    return;
  }
  try {
    // The buttons sit in a block right after their card, so take the card from there.
    const sec = t.parentElement.previousElementSibling;
    // Daily > Latest (four news in one table card) gives the photo card; every other card is pictured as it appears.
    const blob = group ? await photoCard(item) : await cardImage(sec);
    await navigator.clipboard.write([new ClipboardItem({'image/png': blob})]);
    t.textContent = 'Image copied ✓';
  } catch (err) { t.textContent = 'Image copy blocked here'; }
});

// Picture of a card for Copy as image and Share. A Latest table card is drawn at one fixed width
// (EXPORT_WIDTH, the desktop layout) with brighter, bolder text, so the picture is the same size and as
// clear from a phone, a laptop or a large screen. Other cards are pictured as they appear.
const EXPORT_WIDTH = 1400;
async function cardImage(sec){
  let target = sec, host = null;
  if (sec.querySelector('.ltable')) {
    host = document.createElement('div');
    host.className = 'export-shot';
    host.style.cssText = 'position:fixed;left:-10000px;top:0;width:' + EXPORT_WIDTH + 'px';
    host.appendChild(sec.cloneNode(true));
    document.body.appendChild(host);
    target = host.firstChild;
  }
  try {
    const canvas = await html2canvas(target, {backgroundColor:'#1f3354', scale:2, windowWidth: host ? EXPORT_WIDTH + 100 : undefined});
    return await new Promise((res, rej) => canvas.toBlob(b => b ? res(b) : rej(new Error('png')), 'image/png'));
  } finally {
    if (host) host.remove();
  }
}

// Share: on phones this opens the system share sheet with the card image (WhatsApp, Telegram, etc.).
// Where file sharing is not supported, the image is downloaded instead.
async function shareCardImage(t, picked){
  const sec = t.parentElement.previousElementSibling;
  const group = Array.isArray(picked), item = group ? picked[0] : picked;
  const blob = group ? await photoCard(picked) : await cardImage(sec);
  const file = new File([blob], 'cyber-watch-' + (item.date || 'report').replace(/\s+/g, '-') + '.png', {type:'image/png'});
  if (navigator.canShare && navigator.canShare({files:[file]})) {
    try { await navigator.share({files:[file], title:'Cyber Watch', text:'Cyber Watch'}); t.textContent = 'Shared ✓'; }
    catch (err) { if (err && err.name === 'AbortError') { t.textContent = 'Share'; return; } throw err; }
    return;
  }
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = file.name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  t.textContent = 'Image saved ✓';
}

const foundMs = i => (i.found_iso ? Date.parse(i.found_iso) : 0);
const DHAKA_CLOCK = new Intl.DateTimeFormat('en-US', {timeZone:'Asia/Dhaka', hour:'numeric', minute:'2-digit', hour12:true});
const DHAKA_TIME = new Intl.DateTimeFormat('en-GB', {timeZone:'Asia/Dhaka', day:'2-digit', month:'short', hour:'2-digit', minute:'2-digit', hour12:false});
const fmtDhakaClock = ms => DHAKA_CLOCK.format(ms);
const fmtDhakaTime = ms => DHAKA_TIME.format(ms);
function renderDaily(){
  const today = dhakaYMD(Date.now());
  if (dailyMode === 'live'){
    // Live: incidents found in the 1 hour before the moment Live was clicked.
    const liveItems = all.filter(i => { const t = foundMs(i); return t >= liveStart && t <= liveEnd; })
                         .sort((a, b) => foundMs(b) - foundMs(a));
    dailyItems = liveItems;
    const period = `${fmtDhakaTime(liveStart)} – ${fmtDhakaTime(liveEnd)}`;
    statsFor(liveItems, period);
    const emptyLive = 'No news found between ' + fmtDhakaTime(liveStart) + ' and ' + fmtDhakaTime(liveEnd);
    // Live list: page by page (8 on a computer, 5 on a phone). The copy buttons below act on the whole list.
    const size = pageSize();
    const page = pageSlice(liveItems, size);
    const from = (curPage - 1) * size;
    pageItems = page;
    viewItems = liveItems;
    document.getElementById('reports').innerHTML = dailyItems.length
      ? page.map((i, n) => cardWithCopy(i, from + n)).join('') + pagerHtml(liveItems.length, size)
      : `<div class="nothing">${emptyLive}</div>`;
    return;
  }
  // Latest: the newest incidents, whatever their date, in table cards of LATEST_PER_CARD news,
  // LATEST_CARDS cards per page. Total boxes show all of today's incidents.
  const todays = all.filter(i => whenOf(i) && dhakaYMD(whenOf(i)) === today);
  const size = LATEST_PER_CARD * LATEST_CARDS;
  const page = pageSlice(all, size);
  const from = (curPage - 1) * size;
  dailyItems = [];
  for (let k = 0; k < page.length; k += LATEST_PER_CARD) dailyItems.push(page.slice(k, k + LATEST_PER_CARD));
  viewItems = page; pageItems = page;  // the Copy text button acts on these
  statsFor(todays, fmtYMD(today));
  document.getElementById('reports').innerHTML = page.length
    ? dailyItems.map((g, k) => latestCard(g, from + k * LATEST_PER_CARD + 1, k)).join('') + pagerHtml(all.length, size)
    : nothing();
}


function renderAll(){
  const items = all;
  // Totals and the date line show the current week or month.
  // Weekly and Monthly lists are split into groups: each week (Sunday start) or month has its own heading.
  const now = Date.now(), today = dhakaYMD(now);
  let shown, period;
  if (view === 'weekly'){
    const wk = weekKey(now);
    shown = items.filter(i => whenOf(i) && weekKey(whenOf(i)) === wk);
    period = `${fmtYMD(wk)} – ${fmtYMD(today)}`;
  } else if (view === 'monthly'){
    const mk = monthKey(now);
    shown = items.filter(i => whenOf(i) && monthKey(whenOf(i)) === mk);
    period = `${fmtYMD(mk + '-01')} – ${fmtYMD(today)}`;
  } else {
    shown = items;
    period = periodOfItems(items);
  }
  // Links, web addresses and code are not searched: a red line under the box says so and the list is not filtered.
  const rawQ = document.getElementById('q').value || '';
  const qBlocked = !!(window.cwQueryBlocked && window.cwQueryBlocked(rawQ));
  const qWarn = document.getElementById('qWarn');
  if (qWarn) { if (!qWarn.innerHTML) qWarn.innerHTML = window.cwNotAllowedHtml || ''; qWarn.classList.toggle('hidden', !qBlocked); }
  const q = qBlocked ? '' : rawQ.trim().toLowerCase();
  if (q) shown = shown.filter(i => [i.title, i.country, i.target, i.group, i.attacker, i.impact].join(' ').toLowerCase().includes(q));
  statsFor(shown, period);

  const grouped = view === 'weekly' || view === 'monthly';
  const keyOf = i => !whenOf(i) ? 'none' : (view === 'weekly' ? weekKey(whenOf(i)) : monthKey(whenOf(i)));
  const labelOf = k => {
    if (k === 'none') return 'No date';
    if (view === 'weekly') return `${fmtYMD(k)} – ${fmtYMD(ymdAdd(k, 6))}`;
    const [y, m] = k.split('-').map(Number);
    const last = new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10);
    return `${fmtYMD(k + '-01')} – ${fmtYMD(last)}`;
  };
  const counts = {};
  if (grouped) shown.forEach(i => { const k = keyOf(i); counts[k] = (counts[k] || 0) + 1; });

  const size = pageSize();
  const page = pageSlice(shown, size);
  let html = '', prev = null;
  page.forEach(i => {
    if (grouped){
      const k = keyOf(i);
      if (k !== prev){
        html += `<div class="grp-head">${esc(labelOf(k))} <span>· ${counts[k]} incidents</span></div>`;
        prev = k;
      }
    }
    html += card(i, true);
  });
  document.getElementById('reports').innerHTML = (page.length ? html : nothing()) + pagerHtml(shown.length, size);
  updateSelFloat();
  pageItems = page;
  viewItems = shown;
}

let cwSub = 'bd'; // active Country Watch sub-button: bd, in or mm
function setActive(){
  ['btnDaily','btnTimeline','btnMonthly','btnWeekly','btnAll','btnReport','btnCountry','btnPredict'].forEach(id => document.getElementById(id).classList.remove('on'));
  const map = {daily:'btnDaily', monthly:'btnMonthly', weekly:'btnWeekly', all:'btnAll', report:'btnReport', country:'btnCountry', predict:'btnPredict'};
  // While CPM, Search or Settings is open, that button alone is lit, also after a timed redraw.
  const over = ['cpmView', 'searchView', 'settingsView'].some(id => { const el = document.getElementById(id); return el && !el.classList.contains('hidden'); });
  document.getElementById(map[view]).classList.toggle('on', !over);
  // Timeline: the Weekly / Monthly / Show all row shows only for those three views.
  const inTimeline = ['weekly', 'monthly', 'all'].includes(view);
  document.getElementById('btnTimeline').classList.toggle('on', inTimeline && !over);
  document.getElementById('timelineBar').classList.toggle('hidden', !inTimeline);
  document.getElementById('dailyBar').classList.toggle('hidden', view !== 'daily');
  document.getElementById('reportBar').classList.toggle('hidden', view !== 'report');
  document.getElementById('predictBar').classList.toggle('hidden', view !== 'predict');
  document.querySelectorAll('#predictBar .rpt-sub').forEach(b => b.classList.toggle('on', b.dataset.m === predictMode));
  document.getElementById('countryBar').classList.toggle('hidden', view !== 'country');
  document.querySelectorAll('#countryBar .sub-btn').forEach(b => b.classList.toggle('on', b.dataset.sub === cwSub));
  document.getElementById('btnLatest').classList.toggle('on', dailyMode === 'latest');
  document.getElementById('btnLive').classList.toggle('on', dailyMode === 'live');
}

let runs = [];              // times (ms) of the automatic collection runs, oldest first
let lastNewCount = 0;       // items found in the latest collector run (data/status.json)
let liveStart = 0, liveEnd = 0; // Live window: 1 hour before the Live click, up to the click
