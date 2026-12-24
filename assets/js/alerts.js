// Alert marks: shows WHICH news rang the alarm, inside the bell list (icon + colour), and keeps the bell red.
// Each news item rings only once. Kept in this browser only.
const AL_SEEN_KEY = 'cw_alerted';   // items already checked
const AL_LOG_KEY = 'cw_alert_marks';
const AL_RUNG_KEY = 'cw_alert_rung';   // last time each organisation rang the sound
const AL_COOLDOWN_MS = 24 * 3600 * 1000;   // one sound per organisation per 24h, however many articles cover it
const AL_TITLE = document.title;
let alSeen = null;                  // null = first visit in this browser
let alLog = [];                     // {key, level, t, ack} — every matching card is marked, even during cooldown
let alRung = {};                    // {groupKey: lastRungMs} — controls the SOUND only, not the marks

function alRead(k){ try { return JSON.parse(localStorage.getItem(k)); } catch (e) { return null; } }
function alSync(){ alSeen = alRead(AL_SEEN_KEY) || alSeen; alLog = alRead(AL_LOG_KEY) || alLog; alRung = alRead(AL_RUNG_KEY) || alRung; }
function alSave(){
  try {
    localStorage.setItem(AL_SEEN_KEY, JSON.stringify(alSeen));
    localStorage.setItem(AL_LOG_KEY, JSON.stringify(alLog));
    localStorage.setItem(AL_RUNG_KEY, JSON.stringify(alRung));
  } catch (e) {}
}
const alKey = i => i.title || srcList(i)[0] || [i.target, i.group, i.impact].join('|');
// Same organisation + country = the same real-world story, even when many separate articles cover it. Without a real
// name the headline is used: two different attacks on unnamed banks must both ring.
const alGroupKey = i => ((i.country || '') + '|' + (knownName(i.target) || i.title || '')).toLowerCase().trim();
const AL_RANK = { High: 2, Medium: 1 };
// High = big / government / military attack. Medium = Bangladesh. Anything else does not ring.
const alLevel = i => bellIsHigh(i) ? 'High' : (bellIsBD(i) ? 'Medium' : null);
const alMarks = items => items.map(i => ({ key: alKey(i), level: alLevel(i), t: foundMs(i), ack: false }))
  .filter(a => a.level).sort((a, b) => AL_RANK[b.level] - AL_RANK[a.level]);

// Called after every data load.
function alertCheck(){
  if (!all.length) return;
  alSync();
  if (!alSeen) {   // first visit: mark the latest run's alarm news, without sound
    const prevRun = runs.length >= 2 ? runs[runs.length - 2] : 0;
    const startItems = all.filter(i => foundMs(i) > prevRun);
    alSeen = all.map(alKey);
    alLog = alMarks(startItems).slice(0, 200);
    const now = Date.now();
    all.filter(i => alLevel(i)).forEach(i => { alRung[alGroupKey(i)] = now; });   // don't ring for day-old coverage on first visit
    alSave(); alPaint(); return;
  }
  const known = new Set(alSeen);
  const fresh = all.filter(i => !known.has(alKey(i)));
  if (fresh.length) {
    alSeen = alSeen.concat(fresh.map(alKey)).slice(-5000);
    const added = alMarks(fresh.filter(i => foundMs(i) > Date.now() - 24 * 3600 * 1000));
    alLog = added.concat(alLog).slice(0, 200);
    // Ring only for a group (organisation + country) that hasn't already rung within the cooldown —
    // many articles about the same incident (e.g. "Bangladesh Krishi Bank") still ring just once.
    const now = Date.now();
    const toRing = added.filter(a => {
      const src = fresh.find(i => alKey(i) === a.key);
      const g = src ? alGroupKey(src) : a.key;
      if (now - (alRung[g] || 0) < AL_COOLDOWN_MS) return false;
      alRung[g] = now;
      return true;
    });
    alSave();
    if (toRing.length && typeof soundOnNewAlerts === 'function') soundOnNewAlerts(toRing.length, toRing[0].level);  // one sound, highest level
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
