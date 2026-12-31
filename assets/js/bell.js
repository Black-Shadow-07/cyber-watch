// Notification bell: new items since the last visit, refreshed every 5 minutes.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

// ---------- Bell: new items since this browser last opened the panel ----------
const BELL_KEY = 'cw_bell_seen';
let bellMem = 0;
let bellSaveFailed = false;
// Cookie helpers — persist 400 days even when localStorage is cleared on close
function bellCookieGet(){
  const m = document.cookie.match(new RegExp('(?:^|;\\s*)' + BELL_KEY + '=([^;]+)'));
  return m ? Number(m[1]) || 0 : 0;
}
function bellCookieSet(ms){
  document.cookie = BELL_KEY + '=' + ms + ';path=/;max-age=34560000;SameSite=Lax';
}
function bellSeen(){
  let stored = 0;
  try { stored = Number(localStorage.getItem(BELL_KEY)) || 0; } catch (e) {}
  if (!stored) { try { stored = Number(sessionStorage.getItem(BELL_KEY)) || 0; } catch (e) {} }
  if (!stored) { stored = bellCookieGet(); }
  return Math.max(bellMem, stored);
}
function bellSetSeen(ms){
  bellMem = ms;
  let ok = false;
  try { localStorage.setItem(BELL_KEY, String(ms)); ok = true; } catch (e) {}
  try { sessionStorage.setItem(BELL_KEY, String(ms)); ok = true; } catch (e) {}
  try { bellCookieSet(ms); ok = true; } catch (e) {}
  bellSaveFailed = !ok;
}
function bellNew(){
  const seenRunMs = bellSeen();
  const lastRunMs = runs.length ? runs[runs.length - 1] : 0;
  // User already saw the latest run → nothing new
  if (seenRunMs >= lastRunMs && lastRunMs > 0) return [];
  // First visit (no stored value): show items from the latest run only
  if (!seenRunMs) {
    if (runs.length >= 2) {
      const prevRunMs = runs[runs.length - 2];
      return all.filter(i => foundMs(i) > prevRunMs);
    }
    // Only one run exists — show last_new_count items (sorted newest first)
    return lastNewCount > 0 ? all.slice(0, lastNewCount) : [];
  }
  // Show items found after the run the user last acknowledged
  return all.filter(i => foundMs(i) > seenRunMs);
}
function updateBell(){
  const pending = typeof alPending === 'function' ? alPending().length : 0;
  const n = pending || bellNew().length;
  const badge = document.getElementById('bellCount');
  badge.textContent = n > 99 ? '99+' : String(n);
  badge.classList.toggle('hidden', n === 0);
}
function bellNums(text){
  const m = String(text || '').match(/\d[\d.,]*\s*(?:million|billion|thousand|lakh|crore|k|m|bn)?/gi) || [];
  return m.slice(0, 2).map(x => x.trim());
}
function bellIsBD(i){
  return i.country === 'Bangladesh' || /\b(bangladesh\w*|dhaka|chattogram|chittagong|bkash|nagad|gov\.bd)\b/i.test(i.title || '');
}
// High-level alert: government, military, critical infrastructure, big harmful attacks
// Rare, emergency-level alert only: military / defence / national-security-agency attacks.
// (Hospitals, banks, telecom, airports, elections, power grid etc. do NOT trigger HIGH any more.)
function bellIsHigh(i){
  const txt = [i.title, i.target, i.impact, i.group].join(' ');
  return /\b(military|army|navy|air\s*force|armed\s*forces|defen[cs]e\s*(ministry|department)|ministry\s*of\s*defen[cs]e|national\s*security\s*agency|intelligence\s*agency)\b/i.test(txt);
}
// Decide the highest alert level among new items
function bellAlertLevel(items){
  let level = null;
  for (const i of items.filter(isNewAttack)) {
    if (bellIsHigh(i)) return 'High';          // highest — stop immediately
    if (bellIsBD(i) && level !== 'High') level = 'Medium';
  }
  return level;  // 'Medium' or null (no special match)
}
function bellLink(i){ return srcList(i)[0] || ''; }
function bellKeyword(i){
  if (i.target) return i.target;
  if (i.group) return i.group;
  return String(i.impact || '').split(/\s+/).slice(0, 6).join(' ');
}
function bellLine(i){
  const parts = [`<span class="rc0">${esc(fmtDhakaTime(foundMs(i)))}</span>`];
  if (i.country) parts.push(`<span class="rc1">${esc(i.country)}</span>`);
  const kw = bellKeyword(i);
  if (kw) parts.push(`<span class="rc2">${esc(kw)}</span>`);
  bellNums(i.impact).forEach(n => parts.push(`<span class="rc4"><b>${esc(n)}</b></span>`));
  const href = bellLink(i);
  let inner = parts.join(' · ');
  let cls = 'bn-item', attr = '';
  const a = typeof alFind === 'function' ? alFind(i) : null;   // did this news ring the alarm?
  if (a) {
    cls += ` al-row al-${a.level}${a.ack ? ' al-done' : ''}`;
    attr = ` data-alkey="${esc(a.key)}"`;
    inner = `<span class="al-tag">${a.level === 'High' ? '🚨 HIGH' : '⚠️ BD'}${a.rep ? ' · same event' : ''}</span>` + inner;
  }
  return href
    ? `<a class="${cls} bn-link"${attr} href="${esc(href)}" target="_blank" rel="noopener">${inner}</a>`
    : `<div class="${cls}"${attr}>${inner}</div>`;
}
function renderBellPanel(){
  const newCount = bellNew().length;            // arrived since the panel was last read
  const sorted = [...all].sort((x, y) => foundMs(y) - foundMs(x));
  if (!sorted.length) return `<div class="bn-empty">No news yet.</div>`;
  const bd = sorted.filter(bellIsBD).filter((i, n) => n < 50 || (typeof alUnseen === 'function' && alUnseen(i)));
  const order = typeof alOrder === 'function' ? alOrder : (items, n) => items.slice(0, n);
  let h = typeof alPending === 'function' && alPending().length ? `<button type="button" class="al-all">Mark all as seen</button>` : '';
  h += `<h4>Latest 10 items</h4>` + order(sorted, 10).map(bellLine).join('');
  h += `<h4>Bangladesh</h4>`;
  h += bd.length
    ? order(bd, 5).map(bellLine).join('')
    : `<div class="bn-empty">Nothing recent about Bangladesh.</div>`;
  h += `<div class="bn-empty" style="margin-top:8px">New since last read: <span class="rc3"><b>${newCount}</b></span></div>`;
  if (bellSaveFailed) h += `<div class="bn-empty" style="margin-top:6px;color:#ffb36b">Browser storage is blocked, so the count may return after a refresh.</div>`;
  return h;
}
// Keep the bell live: reload data every 5 minutes and refresh the badge (and the open panel).
// Also triggers notification sounds automatically:
//   High  — government/military/critical infrastructure/big attack
//   Medium — Bangladesh-related new items
//   Low   — hourly ping (system alive), on the clock hour, so every open page rings at the same time
const bellHour = () => Math.floor(Date.now() / 3600000);
let bellLastHour = bellHour();
setInterval(async () => {
  if (bellHour() === bellLastHour) return;
  bellLastHour = bellHour();
  if (Date.now() % 3600000 > 3 * 60 * 1000) return;   // the computer woke up in the middle of an hour: wait for the next one
  try { await load(); } catch (e) { return; }          // no answer: the system is not alive, so no ping
  if (typeof alertLow === 'function') alertLow();
  updateBell();
}, 5000);
async function bellRefresh(){
  try { await load(); } catch (e) { return; }   // load() rings for new news (alerts.js)
  updateBell();
  // Redraw the open page with the new data (Daily, Timeline, Report, Country Watch). Dashboard is handled below.
  if (typeof render === 'function' && typeof view !== 'undefined' && view !== 'predict') render();
  if (typeof dshRefreshNotify === 'function') dshRefreshNotify();
  // On the Dashboard, redraw everything so the dates (end of today) and the counts move on by themselves.
  // Each section keeps its own choice. Skipped while a dropdown is open, so it does not close under the reader.
  if (typeof view !== 'undefined' && view === 'predict' && predictMode === 'dashboard' && document.activeElement?.tagName !== 'SELECT'){
    renderDashboard();
  }
  const panel = document.getElementById('bellPanel');
  if (!panel.classList.contains('hidden')) {
    panel.innerHTML = renderBellPanel();   // shows the new items
    bellSetSeen(runs[runs.length - 1] || Date.now());  // mark latest run as seen
    updateBell();
  }
}
setInterval(bellRefresh, 5 * 60 * 1000);
// The page was asleep, hidden or offline: look for news at once, not at the next five minutes.
const bellWake = () => { if (!document.hidden && Date.now() - lastLoadAt > 60 * 1000) bellRefresh(); };
document.addEventListener('visibilitychange', bellWake);
document.addEventListener('resume', bellWake);
window.addEventListener('focus', bellWake);
window.addEventListener('online', bellWake);
let bellScrollY = 0;
function bellOpenBody(){
  if(window.innerWidth <= 620){
    bellScrollY = window.scrollY;
    document.body.classList.add('bell-open');
    document.body.style.top = `-${bellScrollY}px`;
  }
}
function bellCloseBody(){
  if(document.body.classList.contains('bell-open')){
    document.body.classList.remove('bell-open');
    document.body.style.top = '';
    window.scrollTo(0, bellScrollY);
  }
}
document.getElementById('bellBtn').addEventListener('click', (e) => {
  e.stopPropagation();
  const panel = document.getElementById('bellPanel');
  if (!panel.classList.contains('hidden')) { panel.classList.add('hidden'); bellCloseBody(); return; }
  panel.innerHTML = renderBellPanel();
  panel.classList.remove('hidden');
  bellOpenBody();
  bellSetSeen(runs[runs.length - 1] || Date.now());   // mark latest run as seen
  updateBell();
});
// Clicking anywhere outside the bell and panel closes the panel. Clicks inside the panel keep it open.
document.addEventListener('click', (e) => {
  const wrap = document.querySelector('.bell-wrap');
  const panel = document.getElementById('bellPanel');
  if (!panel || panel.classList.contains('hidden')) return;
  if (wrap && wrap.contains(e.target)) return;
  panel.classList.add('hidden');
  bellCloseBody();
});
document.getElementById('bellOverlay').addEventListener('click', () => {
  document.getElementById('bellPanel').classList.add('hidden');
  bellCloseBody();
});
