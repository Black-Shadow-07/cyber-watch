// Report > Dashboard: Bangladesh alert, threat level, charts, notifications, verification status.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

// ---------- Dashboard (Report > Dashboard): Bangladesh, India, Myanmar only (country bar: all countries) ----------
if (window.Chart) Chart.defaults.color = '#b4c3dc';
const DSH_DAY_MS = 864e5;
const DSH_WEEK_MS = 7 * 864e5;
const dsh = { pie: 'weekly', timeline: 'weekly', country: 'weekly', ind: 'weekly', status: 'monthly' };
const dshCharts = {};
let dshNotifyOpen = false;
let dshShowOlder = false;
let dshUnclassified = 0;
let dshPeriod = 'live';        // 'live' or 'YYYY-MM' (an archived month)
let dshBackfillOn = true;      // include backfill items (archived by publish date)
const dshArchive = {};         // YYYY-MM -> incidents from data/archive/YYYY-MM.json
let dshLoading = false;

// Main sector and segment. The attacked party (target) is checked first, then the title.
function dshSegment(i){
  const passes = [cleanTarget(i.target), [i.title, i.impact, i.group].filter(Boolean).join(' ')];
  for (const text of passes){
    if (!text) continue;
    for (const [main, sub, re] of DSH_SEGMENTS) if (re.test(text)) return { main, sub };
  }
  return null;
}
function dshIndustry(i){
  const s = dshSegment(i);
  return s ? s.main : null;
}

// "Serious" = ransomware, data breach or leak, or a government, defence or banking target
function dshIsSerious(i){
  const t = [i.title, i.impact, i.target, i.group].filter(Boolean).join(' ');
  return kindOf(i) === 'Ransomware' || /\b(breach|breached|leak|leaked|stolen|exposed|wiper|wiped)\b/i.test(t) || DSH_SERIOUS_SECTORS.includes(dshIndustry(i));
}
function dshInPeriod(i, mode){
  const t = whenOf(i);
  if (!t) return false;
  const now = Date.now();
  return mode === 'monthly' ? monthKey(t) === monthKey(now) : weekKey(t) === weekKey(now);
}
function dshMonthName(ym){
  const [y, m] = ym.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, 1)).toLocaleDateString('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' });
}
function dshMonthRange(ym){
  const [y, m] = ym.split('-').map(Number);
  const last = new Date(Date.UTC(y, m, 0)).getUTCDate();
  return [`${ym}-01`, `${ym}-${String(last).padStart(2, '0')}`];
}
// Items for the current view: live data, or live plus loaded archive months. Backfill items follow the switch.
function dshBase(){
  return dshPeriod === 'live' ? all.filter(i => dshBackfillOn || !i.backfill) : dshYearPool();
}
// Live sections follow their Weekly/Monthly toggle; an archived month means the whole month.
function dshWithin(i, mode){
  if (dshPeriod === 'live') return dshInPeriod(i, mode);
  return monthKey(whenOf(i)) === dshPeriod;
}
// Loads one archive month on demand.
// data/archive/index.json lists the months that have cards, so a month without news is never requested.
let archiveIndex = null;
// The index also holds each month's counts, so yearly numbers never need the big month files.
async function dshLoadIndex(){
  if (!archiveIndex) archiveIndex = (await getJson('data/archive/index.json', {months: {}})).months || {};
  return archiveIndex;
}
async function dshLoadMonth(ym){
  if (dshArchive[ym]) return;
  await dshLoadIndex();
  if (!archiveIndex[ym]) { dshArchive[ym] = []; return; }
  const d = await getJson(`data/archive/${ym}.json`, {incidents: []});
  dshArchive[ym] = d.incidents || [];
}
// Cards of one calendar month: live cards (90 days) plus the archived part from the index summary.
function dshLiveInMonth(ym){ return all.filter(i => (dshBackfillOn || !i.backfill) && whenOf(i) && monthKey(whenOf(i)) === ym); }
function dshArchivedSummary(ym){
  const m = archiveIndex && archiveIndex[ym];
  if (!m) return { n: 0, kinds: {} };
  return dshBackfillOn ? { n: m.n, kinds: m.kinds || {} } : { n: m.nb, kinds: m.kinds_nb || {} };
}
function dshMonthCount(ym){ return dshLiveInMonth(ym).length + dshArchivedSummary(ym).n; }
function dshPeriodLabel(mode){
  if (dshPeriod !== 'live'){
    const [a, b] = dshMonthRange(dshPeriod);
    return `<span class="dc-date">${fmtYMD(a)}</span> <span class="dc-month">to</span> <span class="dc-date">${fmtYMD(b)}</span>`;
  }
  const now = Date.now(), today = dhakaYMD(now);
  const start = mode === 'monthly' ? monthKey(now) + '-01' : weekKey(now);
  return `<span class="dc-date">${fmtYMD(start)}</span> <span class="dc-month">to</span> <span class="dc-date">${fmtYMD(today)}</span>`;
}
function dshBuckets(mode){
  const now = Date.now(), out = [];
  if (dshPeriod !== 'live'){
    const y = Number(dshPeriod.slice(0, 4)), m = Number(dshPeriod.slice(5, 7));
    if (mode === 'monthly'){
      for (let k = 1; k <= 12; k++){
        const key = `${y}-${String(k).padStart(2, '0')}`;
        const first = new Date(Date.UTC(y, k - 1, 1));
        out.push({ key, label: first.toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' }), test: i => monthKey(whenOf(i)) === key });
      }
      return out;
    }
    const [, b] = dshMonthRange(dshPeriod);
    const weeks = [];
    for (let d = 1; d <= Number(b.slice(8)); d++){
      const k = weekKey(Date.UTC(y, m - 1, d, 12));
      if (!weeks.includes(k)) weeks.push(k);
    }
    return weeks.map(key => ({ label: 'Week of ' + fmtYMD(key), test: i => weekKey(whenOf(i)) === key }));
  }
  if (mode === 'monthly'){
    const d = new Date(now);
    for (let k = 11; k >= 0; k--){
      const first = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() - k, 1));
      const key = first.toISOString().slice(0, 7);
      out.push({ key, label: first.toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' }), test: i => monthKey(whenOf(i)) === key });
    }
  } else {
    for (let k = 7; k >= 0; k--){
      const key = weekKey(now - k * DSH_WEEK_MS);
      out.push({ label: 'Week of ' + fmtYMD(key), test: i => weekKey(whenOf(i)) === key });
    }
  }
  return out;
}
function dshBarOptions(horizontal){
  return {
    maintainAspectRatio: false,
    indexAxis: horizontal ? 'y' : 'x',
    plugins: { legend: { display: false } },
    scales: {
      x: { beginAtZero: true, ticks: { color: '#b4c3dc', precision: 0 }, grid: { color: '#3d5582' } },
      y: { beginAtZero: true, ticks: { color: '#eef3fb', precision: 0 }, grid: { color: '#3d5582' } }
    }
  };
}
function dshToggle(sec){
  if (sec === 'status'){
    const modes = dshPeriod === 'live' ? ['weekly', 'monthly', 'yearly'] : ['monthly', 'yearly'];
    const colour = { weekly: '#6fd3c4', monthly: '#ffc857', yearly: '#c9a7ff' };
    return `<span class="dsh-tog" data-sec="status">` + modes.map(m => {
      const on = dsh.status === m || (m === 'monthly' && dshPeriod !== 'live' && dsh.status === 'weekly'), c = colour[m];
      return `<button data-m="${m}" class="${on ? 'on' : ''}" style="border-color:${c};color:${on ? '#1f3354' : c};background:${on ? c : 'transparent'}">${m[0].toUpperCase() + m.slice(1)}</button>`;
    }).join('') + '</span>';
  }
  if (dshPeriod !== 'live' && sec !== 'timeline') return '';
  return `<span class="dsh-tog" data-sec="${sec}">` + ['weekly', 'monthly'].map(m =>
    `<button data-m="${m}" class="${dsh[sec] === m ? 'on' : ''}">${m === 'weekly' ? 'Weekly' : 'Monthly'}</button>`).join('') + '</span>';
}
function dshCanvas(id){ return `<div class="dsh-box"><canvas id="${id}"></canvas></div>`; }
function dshTop(pairs){ return pairs.length ? pairs[0][0] : 'None'; }
function dshTally(values){
  const c = {};
  values.forEach(v => { if (v) c[v] = (c[v] || 0) + 1; });
  return Object.entries(c).sort((a, b) => b[1] - a[1]);
}

// Organisation named at the start of a headline when no target was extracted: "LG Energy Solution halts ..." -> "LG Energy Solution".
const ORG_SKIP = /^(?:hackers?|cyber\S*|ransomware|data|the|a|an|major|massive|suspected|new|second|another|breaking|exclusive|report|update|how|why|what|who|is|are|more|ai|ai-\S+|dark|home|watch|video|live|your|our|millions?|thousands?|attackers?|threat|police|officials?|experts?|critical|first|everything|one|two|three|when|was|why|which|could|student|students|\S*ians|\d\S*|pro-\S+|\S+-linked|\S+-backed|\S+-speaking)$/iu;
// Title-case headlines capitalise verbs too; the name stops at the first of these.
const ORG_STOP = /^(?:hit|hits|confirms?|investigates?|says|said|also|hacked|suffers?|reports?|discloses?|faces?|probes?|warns?|halts?|shuts?|restores?|resumes?|recovers?|breach\S*|data|attack\S*|cyber\S*|ransomware|claims?|denies|sued|loses?|takes?|pulls?|hackers?|hacks?|hacking|was|when|leads?|exposed|unnoticed|alleged|partially|free|to|in|on|at|after|by|of|and|with|for|as|is|under|amid)$/iu;
function orgFromTitle(title){
  const out = [];
  for (const w of String(title || '').split(/\s+/)){
    const clean = w.replace(/[’']s$|[:;,.!?…]+$/gu, '');
    if (!out.length && ORG_SKIP.test(clean)) continue;
    if (!/^[\p{Lu}0-9][\p{L}\p{N}&.-]*$/u.test(clean) || ORG_STOP.test(clean)) break;
    out.push(clean);
    if (out.length === 4 || /[:;,!?…]$/.test(w)) break;
  }
  const name = out.join(' ');
  // A country name alone is not an organisation.
  return name.length >= 3 && !COUNTRY_WORDS.includes(name) && !['US', 'UK', 'U.S.', 'U.K.', 'EU'].includes(name) ? name : '';
}

// Bangladesh alert from the last 7 days (levels and words in rules.js: BD_CRITICAL).
function bdAlertHtml(){
  const weekAgo = Date.now() - DSH_WEEK_MS;
  const recent = i => (whenOf(i) || foundMs(i)) >= weekAgo;  // by publish date
  const inc = all.filter(i => bellIsBD(i) && recent(i));
  const adv = advisories.filter(a => a.bangladesh && recent(a));
  const critical = inc.filter(i => BD_CRITICAL.test([i.title, i.target].join(' ')));
  const lv = critical.length ? 'red' : (inc.length || adv.length) ? 'amber' : 'green';
  const name = { red: 'RED ALERT', amber: 'WATCH', green: 'CLEAR' }[lv];
  const why = lv === 'red' ? 'Attack on critical services in Bangladesh in the last 7 days.'
    : lv === 'amber' ? 'Bangladesh incident or warning in the last 7 days.' : 'No Bangladesh incident or warning in the last 7 days.';
  const rows = [...critical, ...inc.filter(i => !critical.includes(i))].slice(0, 6).map(i =>
    `<li><span class="dc-date">${esc(i.date || '')}</span> · ${esc(i.title)}</li>`).concat(adv.slice(0, 4).map(a =>
    `<li><span class="dc-date">${esc(a.date || '')}</span> · <span class="dc-sector">${esc(a.issuer)}</span> warning · ${esc(a.title)}</li>`));
  return `<section class="bd-alert lv-${lv}"><div class="bd-head"><span class="dsh-threat-label">BANGLADESH ALERT</span><span class="bd-name">${name}</span></div>
  <div class="dsh-threat-meta">${why} Incidents: <span class="dc-num">${inc.length}</span> · Critical: <span class="dc-num">${critical.length}</span> · Warnings: <span class="dc-num">${adv.length}</span></div>
  ${rows.length ? `<ul>${rows.join('')}</ul>` : ''}</section>`;
}

// Threat level from the last 24 hours of the three countries' serious incidents
function dshThreatHtml(threeCountry){
  const now = Date.now();
  const day = threeCountry.filter(i => { const t = foundMs(i) || whenOf(i); return t && now - t <= DSH_DAY_MS; });
  const serious = day.filter(dshIsSerious);
  const level = serious.length >= 5 ? 4 : serious.length >= 2 ? 3 : serious.length === 1 ? 2 : 1;
  const sector = dshTop(dshTally(day.map(dshIndustry)));
  const country = dshTop(dshTally(day.map(i => i.country)));
  const latest = serious[0];
  const latestText = latest ? `${esc(latest.title || '')} (<span class="dc-date">${esc(latest.date || latest.found_at || '')}</span>)` : 'None in the last 24 hours';
  return `<section class="dsh-threat lvl${level}">
  <div class="dsh-threat-head"><span class="dsh-threat-label">THREAT LEVEL</span><span class="dsh-threat-name">${DSH_LEVELS[level - 1]}</span></div>
  <div class="dsh-steps">${[1, 2, 3, 4].map(n => `<span class="s${n}${n <= level ? ' on' : ''}"></span>`).join('')}</div>
  <div class="dsh-threat-meta">Serious incidents, last 24 hours: <span class="dc-num">${serious.length}</span> · Most targeted sector: <span class="dc-sector">${esc(sector)}</span> · Most affected country: <span class="dc-country">${esc(country)}</span></div>
  <div class="dsh-threat-meta">Latest serious: ${latestText}</div>
  <p class="dsh-note">Estimate from collected news for Bangladesh, India and Myanmar. Not an official warning.</p>
</section>`;
}


// Live cards plus any archive month that was loaded (the month picked in the period list), backfill switch applied.
function dshYearPool(){
  const seen = new Set(), out = [];
  [...all, ...Object.values(dshArchive).flat()].forEach(i => {
    if (!dshBackfillOn && i.backfill) return;
    const k = keyOfCard(i);
    if (seen.has(k)) return;
    seen.add(k); out.push(i);
  });
  return out;
}
function dshStatusKind(i){
  const s = i.status || '';
  if (s === 'Claimed') return 'Claimed';
  if (s.startsWith('Confirmed') || s === 'Verified') return 'Confirmed';  // same green as on the cards
  return 'Reported';
}
function dshStatusInPeriod(i, mode){
  const t = whenOf(i);
  if (!t) return false;
  const now = Date.now();
  if (mode === 'weekly') return weekKey(t) === weekKey(now);
  if (mode === 'monthly') return monthKey(t) === (dshPeriod !== 'live' ? dshPeriod : monthKey(now));
  const yr = dshPeriod !== 'live' ? dshPeriod.slice(0, 4) : dhakaYMD(now).slice(0, 4);
  return dhakaYMD(t).slice(0, 4) === yr;
}

// Each chart section is built and drawn on its own, so its toggle only changes that section.
function dshSection(key){
  const base = dshBase();
  const three = base.filter(i => DSH_COUNTRIES.includes(i.country));
  if (key === 'pie'){
    const items = three.filter(i => dshWithin(i, dsh.pie));
    const counts = DSH_COUNTRIES.map(c => items.filter(i => i.country === c).length);
    const total = counts.reduce((a, b) => a + b, 0);
    const title = 'Attacks on Bangladesh, India, Myanmar · ' + dshPeriodLabel(dsh.pie);
    // With no attack the ring is still split into the three country colours, each labelled with its count (0),
    // so the chart always shows which countries it covers.
    const shown = total ? counts : DSH_COUNTRIES.map(() => 1);
    const labels = DSH_COUNTRIES.map((c, n) => `${c}: ${counts[n]}`);
    const note = total ? '' : 'No attack reported for these three countries in this period.';
    return { title, body: dshCanvas('dshPie'), note, canvas: 'dshPie', cfg: { type: 'pie', data: { labels, datasets: [{ data: shown, backgroundColor: DSH_PIE_COLORS, borderColor: '#2a4068', borderWidth: 2 }] },
      options: { maintainAspectRatio: false, plugins: { legend: { position: 'right', labels: { color: '#eef3fb' } },
        tooltip: { callbacks: { label: ctx => total ? `${DSH_COUNTRIES[ctx.dataIndex]}: ${counts[ctx.dataIndex]} (${(counts[ctx.dataIndex] / total * 100).toFixed(1)}%)` : `${DSH_COUNTRIES[ctx.dataIndex]}: 0` } } } } } };
  }
  if (key === 'timeline'){
    const b = dshBuckets(dsh.timeline);
    // All countries. Months older than the live 90 days come from the archive, so the 12-month view uses the year pool.
    const counts = dsh.timeline === 'monthly' ? b.map(x => dshMonthCount(x.key)) : b.map(x => base.filter(x.test).length);
    const tl = dsh.timeline === 'monthly' ? (dshPeriod === 'live' ? 'last 12 months' : dshPeriod.slice(0, 4) + ' by month') : (dshPeriod === 'live' ? 'last 8 weeks' : dshMonthName(dshPeriod) + ' by week');
    const title = 'Attack timeline · all countries · <span class="dc-month">' + tl + '</span>';
    if (!counts.some(Boolean)) return { title, body: '<div class="dsh-empty">No attacks in this range.</div>', canvas: null };
    // Each month (or week) has its own colour, on the bar and on its name below the bar.
    const colours = counts.map((_, n) => DSH_COLORS[n % DSH_COLORS.length]);
    const opts = dshBarOptions(false);
    opts.scales.x.ticks.color = ctx => colours[ctx.index] || '#b4c3dc';
    opts.scales.x.ticks.font = { weight: '700' };
    const note = 'Every collected attack worldwide, by publish date. The pie and threat level show Bangladesh, India and Myanmar only.';
    return { title, body: dshCanvas('dshTimeline'), note, canvas: 'dshTimeline', cfg: { type: 'bar', data: { labels: b.map(x => x.label), datasets: [{ label: 'Attacks', data: counts, backgroundColor: colours }] }, options: opts } };
  }
  if (key === 'country'){
    const items = base.filter(i => (i.country || '').trim() && dshWithin(i, dsh.country));
    const top = dshTally(items.map(i => i.country)).slice(0, 10);
    const title = 'Attacks by country · ' + dshPeriodLabel(dsh.country);
    const note = 'All countries, highest first. Other sections show Bangladesh, India and Myanmar only.';
    if (!top.length) return { title, body: '<div class="dsh-empty">No attacks with a country in this period.</div>', note, canvas: null };
    return { title, body: dshCanvas('dshCountry'), note, canvas: 'dshCountry', cfg: { type: 'bar', data: { labels: top.map(c => c[0]), datasets: [{ label: 'Attacks', data: top.map(c => c[1]), backgroundColor: top.map((_, n) => DSH_COLORS[n % DSH_COLORS.length]) }] }, options: dshBarOptions(false) } };
  }
  if (key === 'status'){
    const mode = (dshPeriod !== 'live' && dsh.status === 'weekly') ? 'monthly' : dsh.status;
    const yr = dshPeriod !== 'live' ? dshPeriod.slice(0, 4) : dhakaYMD(Date.now()).slice(0, 4);
    const c = { Confirmed: 0, Claimed: 0, Reported: 0 };
    let total = 0;
    if (mode === 'yearly'){
      // Live cards of the year one by one, archived months from their summary counts.
      for (let m = 1; m <= 12; m++){
        const ym = `${yr}-${String(m).padStart(2, '0')}`;
        dshLiveInMonth(ym).forEach(i => { c[dshStatusKind(i)]++; total++; });
        const a = dshArchivedSummary(ym);
        Object.entries(a.kinds).forEach(([k, n]) => { c[k] = (c[k] || 0) + n; });
        total += a.n;
      }
    } else {
      const items = dshYearPool().filter(i => dshStatusInPeriod(i, mode));
      items.forEach(i => { c[dshStatusKind(i)]++; });
      total = items.length;
    }
    const label = mode === 'weekly' ? dshPeriodLabel('weekly') : mode === 'monthly' ? dshPeriodLabel('monthly') : `<span class="dc-month">${yr}</span>`;
    const title = 'Verification status · ' + label;
    if (!total) return { title, body: '<div class="dsh-empty">No news in this period.</div>', canvas: null };
    const col = DSH_STATUS_COLORS;
    const tiles = ['Confirmed', 'Claimed', 'Reported'].map(k =>
      `<div class="st-tile" style="border-color:${col[k]}"><span style="color:${col[k]}">${k}</span><b style="color:${col[k]}">${c[k]}</b></div>`).join('') +
      `<div class="st-tile" style="border-color:${col.Total}"><span style="color:${col.Total}">Total</span><b style="color:${col.Total}">${total}</b></div>`;
    return { title, body: `<div class="st-wrap">${dshCanvas('dshStatus')}<div class="st-tiles">${tiles}</div></div>`, canvas: 'dshStatus',
      cfg: { type: 'doughnut', data: { labels: ['Confirmed', 'Claimed', 'Reported'], datasets: [{ data: [c.Confirmed, c.Claimed, c.Reported], backgroundColor: [col.Confirmed, col.Claimed, col.Reported], borderColor: '#2a4068', borderWidth: 3 }] },
        options: { maintainAspectRatio: false, cutout: '55%', plugins: { legend: { position: 'bottom', labels: { color: '#eef3fb' } } } } } };
  }
  // ind: sector, segment and the organisations hit, all countries (the three-country filter left it empty
  // whenever Bangladesh, India and Myanmar had no attack in the period)
  const title = 'Attacks by sector and organisation · all countries · ' + dshPeriodLabel(dsh.ind);
  const bySeg = {};
  let unclassified = 0;
  base.filter(i => dshWithin(i, dsh.ind)).forEach(i => {
    const s = dshSegment(i);
    if (!s){ unclassified++; return; }
    bySeg[s.sub] = bySeg[s.sub] || { main: s.main, total: 0, names: {} };
    bySeg[s.sub].total++;
    const n = cleanTarget(i.target) || orgFromTitle(i.title) || '(name not stated)';
    bySeg[s.sub].names[n] = (bySeg[s.sub].names[n] || 0) + 1;
  });
  const segs = Object.entries(bySeg).sort((x, y) => y[1].total - x[1].total).slice(0, 16);
  const note = `Sector and organisation come from the named target and words in the headline, so this is an estimate. Attacks with no sector named: <span class="dc-num">${unclassified}</span>. The other sections show Bangladesh, India and Myanmar only.`;
  if (!segs.length) return { title, body: '<div class="dsh-empty">No classified sector attacks in this period.</div>', note, canvas: null };
  // Bar length is relative to the largest count shown, so it always fills the row for the top segment.
  const max = segs[0][1].total;
  const groups = {};
  segs.forEach(([sub, v]) => { (groups[v.main] = groups[v.main] || []).push([sub, v]); });
  const body = Object.keys(groups).map(main => {
    const color = DSH_MAIN_COLORS[main] || '#5b7fb8';
    return `<div class="dsh-seg-group"><h5><span class="dc-sector">${esc(main)}</span></h5>` + groups[main].map(([sub, v]) => {
      const names = Object.entries(v.names).sort((x, y) => y[1] - x[1]).slice(0, 4).map(([n, c]) => `<span class="dc-target">${esc(n)}</span> (<span class="dc-num">${c}</span>)`).join(', ');
      const pct = Math.max(4, Math.round(v.total / max * 100));
      return `<div class="dsh-seg-row"><div class="dsh-seg-text"><b class="dc-kw">${esc(sub)}</b><span>${names}</span></div>` +
        `<div class="dsh-seg-bar"><i style="width:${pct}%;background:${color}"></i><em class="dc-num">${v.total}</em></div></div>`;
    }).join('') + '</div>';
  }).join('');
  return { title, body, note, canvas: null };
}

function dshDraw(key){
  const el = document.getElementById('dsh-' + key);
  if (!el) return;
  if (dshCharts[key]) { dshCharts[key].destroy(); delete dshCharts[key]; }
  if (dshLoading){ el.innerHTML = '<h4><span>Loading archive…</span></h4>'; return; }
  const s = dshSection(key);
  el.innerHTML = `<h4><span>${s.title}</span>${dshToggle(key)}</h4>${s.body}${s.note ? `<p class="dsh-note">${s.note}</p>` : ''}`;
  if (s.canvas) dshCharts[key] = new Chart(document.getElementById(s.canvas), s.cfg);
}

function renderDashboard(){
  predictBarOn('dashboard');
  rptText = '';
  const threeCountry = all.filter(i => DSH_COUNTRIES.includes(i.country));
  const desktop = window.matchMedia('(min-width:621px)').matches;

  // Notifications: all countries, last 7 days, same colours and layout as the site bell
  const unreadSet = new Set(bellNew());
  const unread = unreadSet.size;
  const weekAgo = Date.now() - DSH_WEEK_MS;
  const feed = all.filter(i => foundMs(i) >= weekAgo).sort((x, y) => foundMs(y) - foundMs(x));
  const bdFeed = feed.filter(bellIsBD);
  const feedHtml = feed.length ? feed.slice(0, 100).map(bellLine).join('') + (feed.length > 100 ? `<div class="bn-empty">Showing the latest 100 of ${feed.length}.</div>` : '') : '<div class="bn-empty">No news in the last 7 days.</div>';
  const bdHtml = bdFeed.length ? bdFeed.slice(0, 10).map(bellLine).join('') : '<div class="bn-empty">Nothing recent about Bangladesh.</div>';
  const notifyBody = `<h4>Latest (last 7 days)</h4>${feedHtml}<h4>Bangladesh</h4>${bdHtml}<div class="bn-empty" style="margin-top:8px">New since last read: <span class="rc3"><b>${unread}</b></span></div>`;

  const scrollY = window.scrollY;
  Object.keys(dshCharts).forEach(k => { dshCharts[k].destroy(); delete dshCharts[k]; });
  document.getElementById('reports').innerHTML = `
<section class="report rpt dsh" id="dashboard">
<h3>Dashboard — Bangladesh, India, Myanmar</h3>
${bdAlertHtml()}
${dshThreatHtml(threeCountry)}
${dshPickerHtml()}
<div class="dsh-grid">
  <section class="dsh-card" id="dsh-pie"></section>
  <details class="dsh-card dsh-notify" id="dshNotify" ${(desktop || dshNotifyOpen) ? 'open' : ''}>
    <summary><span class="sum-title">Notifications · last 7 days</span><button type="button" class="dsh-bell" aria-label="Notifications">&#128276;<span class="bell-badge ${unread ? '' : 'hidden'}">${unread > 99 ? '99+' : unread}</span></button><span class="dsh-chev" aria-hidden="true">&#9660;</span></summary>
    <div class="dsh-list">${notifyBody}</div>
  </details>
  <section class="dsh-card dsh-full" id="dsh-timeline"></section>
  <section class="dsh-card dsh-full" id="dsh-country"></section>
  <section class="dsh-card dsh-full" id="dsh-ind"></section>
  <section class="dsh-card dsh-full" id="dsh-status"></section>
</div>
</section>`;
  ['pie', 'timeline', 'country', 'ind', 'status'].forEach(dshDraw);
  // Yearly status and the 12-month timeline use the small archive index; redraw them once it has arrived.
  dshLoadIndex().then(() => { dshDraw('status'); dshDraw('timeline'); });
  window.scrollTo(0, scrollY);
}

function dshPickerHtml(){
  const today = dhakaYMD(Date.now()), year = today.slice(0, 4), curM = Number(today.slice(5, 7));
  const opts = [`<option value="live"${dshPeriod === 'live' ? ' selected' : ''}>Live: this week and this month</option>`];
  for (let m = 1; m <= 12; m++){
    const ym = `${year}-${String(m).padStart(2, '0')}`;
    opts.push(`<option value="${ym}"${dshPeriod === ym ? ' selected' : ''}${m > curM ? ' disabled' : ''}>${dshMonthName(ym)}</option>`);
  }
  return `<div class="dsh-ctrl"><label>Period <select id="dshPeriod">${opts.join('')}</select></label>` +
    `<label><input type="checkbox" id="dshBackfill"${dshBackfillOn ? ' checked' : ''}> Include backfill items</label></div>`;
}
function dshDrawAll(){ ['pie', 'timeline', 'country', 'ind', 'status'].forEach(dshDraw); }

function predictBarOn(mode){
  document.querySelectorAll('#predictBar .rpt-sub').forEach(b => b.classList.toggle('on', b.dataset.m === mode));
}

document.getElementById('reports').addEventListener('click', e => {
  const b = e.target.closest('.dsh-tog button');
  if (!b) return;
  const sec = b.closest('.dsh-tog').dataset.sec;
  dsh[sec] = b.dataset.m;
  dshDraw(sec);
});
// Month picker and backfill switch redraw every section; a past month loads only that month's file
document.getElementById('reports').addEventListener('change', async e => {
  if (e.target.id === 'dshBackfill'){ dshBackfillOn = e.target.checked; dshDrawAll(); return; }
  if (e.target.id !== 'dshPeriod') return;
  const ym = e.target.value;
  dshPeriod = ym;
  if (ym === 'live'){ dshLoading = false; dshDrawAll(); return; }
  dshLoading = true;
  dshDrawAll();
  await Promise.all([dshLoadIndex(), dshLoadMonth(ym)]);
  dshLoading = false;
  if (dshPeriod === ym) dshDrawAll();
});
// Opening the notifications dropdown marks them read, the same way the site bell does
document.getElementById('reports').addEventListener('toggle', e => {
  if (!e.target || e.target.id !== 'dshNotify') return;
  if (window.matchMedia('(min-width:621px)').matches) return;
  dshNotifyOpen = e.target.open;
  if (e.target.open){
    bellSetSeen(runs.length ? runs[runs.length - 1] : Date.now());
    updateBell();
    const badge = e.target.querySelector('.dsh-bell .bell-badge');
    if (badge) badge.classList.add('hidden');
  }
}, true);
