// Loading data: data/incidents.json, data/advisories.json, data/status.json, data/predictions.json.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

let predictions = null; // data/predictions.json, written by scripts/predict.py
async function loadPredictions(){
  try {
    const r = await fetch('data/predictions.json', {cache:'no-cache'});
    if (r.ok) predictions = await r.json();
  } catch (e) { predictions = null; }
}
// The site reads only what it shows: cards, warnings and run status (data/state.json is the collector's own memory).
async function getJson(path, fallback){
  try {
    const r = await fetch(path, {cache:'no-cache'});
    if (loginEnded(r)) { showConnection('login'); return fallback; }
    return r.ok ? await r.json() : fallback;
  } catch (e) { return fallback; }
}
let lastLoadAt = 0;  // when the data was last loaded (used to stop repeated Live clicks from reloading)
async function load(){
  lastLoadAt = Date.now();
  const [inc, adv, status] = await Promise.all([
    getJson('data/incidents.json', null), getJson('data/advisories.json', {advisories: []}), getJson('data/status.json', {}), loadPredictions()]);
  if (!inc) {
    if (document.getElementById('connBar')?.dataset.problem !== 'login') showConnection('offline');
    throw new Error('data/incidents.json not loaded');
  }
  showConnection('');
  const data = {...status, incidents: inc.incidents || [], advisories: adv.advisories || []};
  all = [...(data.incidents || [])].sort((a, b) => whenOf(b) - whenOf(a));
  advisories = [...(data.advisories || [])].sort((a, b) => whenOf(b) - whenOf(a));
  // Run times come from the collector's list; until that exists, use the times items were found.
  const runList = (data.runs && data.runs.length) ? data.runs : [...new Set((data.incidents || []).map(i => i.found_iso).filter(Boolean))];
  runs = runList.map(r => Date.parse(r)).filter(Number.isFinite).sort((a, b) => a - b);
  const lastRunIso = (data.runs && data.runs.length) ? data.runs[data.runs.length - 1] : '';
  lastScheduledMs = Date.parse(lastRunIso) || parseLastRun(data.last_run) || 0;
  lastNewCount = data.last_new_count || 0;
  updateLine();
  updateBell();
  if (typeof alertCheck === 'function') alertCheck();
}
