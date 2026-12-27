// Alert marks: shows WHICH news rang the alarm, inside the bell list (icon + colour), and keeps the bell red.
// Every marked news rings: one alarm for each level in a refresh, however many news of that level came with it.
// Kept in this browser only.
const AL_SEEN_KEY = 'cw_alerted_2';   // {news: level it already rang for}, 0 = no alarm news
const AL_OLD_KEY = 'cw_alerted';      // the list used before 27 Dec 2026
const AL_LOG_KEY = 'cw_alert_marks';
const AL_DAY = 24 * 3600 * 1000;      // older news does not ring
const AL_TITLE = document.title;
let alSeen = null;                  // null = first visit in this browser
let alLog = [];                     // {key, level, t, ack}

function alRead(k){ try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } }
function alOldSeen(){   // news checked by the earlier version does not ring again
  const old = alRead(AL_OLD_KEY);
  if (!Array.isArray(old)) return null;
  const known = new Set(old), out = {};
  all.forEach(i => { if (known.has(alKey(i))) out[alKey(i)] = AL_RANK[alLevel(i)] || 0; });
  try { localStorage.removeItem(AL_OLD_KEY); localStorage.removeItem('cw_alert_rung'); } catch (e) {}
  return out;
}
function alSync(){ alSeen = alRead(AL_SEEN_KEY) || alSeen || alOldSeen(); alLog = alRead(AL_LOG_KEY) || alLog; }
function alSave(){
  try {
    localStorage.setItem(AL_SEEN_KEY, JSON.stringify(alSeen));
    localStorage.setItem(AL_LOG_KEY, JSON.stringify(alLog));
  } catch (e) {}
}
const alKey = i => i.title || srcList(i)[0] || [i.target, i.group, i.impact].join('|');
const AL_RANK = { High: 2, Medium: 1 };
// High = big / government / military attack. Medium = Bangladesh. Anything else does not ring.
const alLevel = i => bellIsHigh(i) ? 'High' : (bellIsBD(i) ? 'Medium' : null);
const alMarks = items => items.map(i => ({ key: alKey(i), level: alLevel(i), t: foundMs(i), ack: false }))
  .filter(a => a.level).sort((a, b) => AL_RANK[b.level] - AL_RANK[a.level]);

// Called after every data load.
function alertCheck(){
  if (!all.length) return;
  alSync();
  const now = Date.now(), first = !alSeen;
  // First visit: only the news of the latest run counts as new, not the whole day.
  const from = first ? Math.max(now - AL_DAY, runs.length >= 2 ? runs[runs.length - 2] : 0) : now - AL_DAY;
  const before = alSeen || {}, seen = {};
  const recent = all.filter(i => foundMs(i) > now - 2 * AL_DAY);
  // New, or known but more serious now: a target that became known later can make a card an alarm.
  const fresh = recent.filter(i => foundMs(i) > from && (AL_RANK[alLevel(i)] || 0) > (before[alKey(i)] || 0));
  recent.forEach(i => { const k = alKey(i); seen[k] = Math.max(seen[k] || 0, before[k] || 0, AL_RANK[alLevel(i)] || 0); });
  const added = alMarks(fresh), keys = new Set(added.map(a => a.key));
  alSeen = seen;                       // only recent news is remembered: older news never rings, so the list stays small
  if (added.length || first) alLog = added.concat(alLog.filter(a => !keys.has(a.key))).slice(0, 200);
  alSave();
  if (typeof soundOnNewAlerts === 'function') {
    ['High', 'Medium'].forEach(l => { const n = added.filter(a => a.level === l).length; if (n) soundOnNewAlerts(n, l); });
  }
  alPaint();
}
// Hourly "system is alive" sound.
function alertLow(){
  if (typeof soundOnNewAlerts === 'function') soundOnNewAlerts(1, 'Low');
}
const alFind = i => alLog.find(a => a.key === alKey(i));
const alUnseen = i => { const a = alFind(i); return !!a && !a.ack; };
const alPending = () => alLog.filter(a => !a.ack);
// Unseen alarm news first (all of them), then the latest ones up to n rows.
function alOrder(items, n){
  const hot = items.filter(alUnseen).sort((x, y) => AL_RANK[alFind(y).level] - AL_RANK[alFind(x).level]);
  const rest = items.filter(i => !alUnseen(i));
  return hot.concat(rest.slice(0, Math.max(0, n - hot.length)));
}
// Red blinking bell + tab title while there is alarm news not yet opened.
function alPaint(){
  const p = alPending();
  document.getElementById('bellBtn').classList.toggle('al-ring', p.length > 0);
  document.title = p.length ? `${p.some(a => a.level === 'High') ? '🚨' : '⚠️'} (${p.length}) ${AL_TITLE}` : AL_TITLE;
  updateBell();
  const panel = document.getElementById('bellPanel');
  if (!panel.classList.contains('hidden')) panel.innerHTML = renderBellPanel();
}
function alAck(keys){
  alSync();
  alLog.forEach(a => { if (keys.includes(a.key)) a.ack = true; });
  alSave();
}

// A click on a marked row (or "Mark all as seen") turns the mark grey. The link still opens in a new tab.
document.getElementById('bellPanel').addEventListener('click', e => {
  const all_ = e.target.closest('.al-all');
  const row = e.target.closest('[data-alkey]');
  if (!all_ && !row) return;
  e.stopPropagation();
  alAck(all_ ? alPending().map(a => a.key) : [row.dataset.alkey]);
  setTimeout(alPaint, 0);   // redraw after the browser has followed the link
});

(function(){
  const s = document.createElement('style');
  s.textContent = `
.bell-panel .al-row{padding-left:8px;border-left:4px solid #ff4d6a;background:rgba(255,77,106,.22)}
.bell-panel .al-row.al-Medium{border-left-color:#ffc857;background:rgba(255,200,87,.18)}
.bell-panel .al-row.al-done{border-left-color:#8a93a6;background:transparent}
.al-tag{display:inline-block;font-size:11px;font-weight:800;line-height:1.6;padding:0 7px;margin-right:6px;border-radius:5px;background:#ff4d6a;color:#fff;white-space:nowrap}
.al-Medium .al-tag{background:#ffc857;color:#1f2d4a}
.al-done .al-tag{background:#8a93a6;color:#fff}
.al-all{cursor:pointer;background:transparent;border:1px solid var(--line);color:var(--muted);border-radius:6px;font-size:12px;padding:3px 10px;margin-bottom:8px}
.bell.al-ring{color:#ff4d6a;text-shadow:0 0 10px #ff4d6a;animation:alBlink 1s infinite}
@keyframes alBlink{50%{opacity:.35}}`;
  document.head.appendChild(s);
})();
