// Report > Dashboard: Bangladesh alert, threat level, charts, notifications, verification status.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

// ---------- Dashboard (Report > Dashboard): Bangladesh, India, Myanmar only (country bar: all countries) ----------
if (window.Chart) Chart.defaults.color = '#b4c3dc';
const DSH_DAY_MS = 864e5;
const DSH_WEEK_MS = 7 * 864e5;
const DSH_NOTE_MS = 3 * 864e5;   // notifications: rolling last 3 days, measured from now
const DSH_NOTE_PAGE = 10;        // notifications per page
const DSH_BD_COLOR = '#ff4d6d';  // Bangladesh highlight colour (pie slice, country bar, card border)
let dshNotePage = 1;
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
  // Our own sentences ("The news does not state ...") say nothing about the victim: "news" made hundreds of cards "media".
  const told = String(i.impact || '').replace(/\b(?:the|this) (?:news|report|headline|article)\b/gi, '');
  const passes = [cleanTarget(i.target), [i.title, told, i.group].filter(Boolean).join(' ')];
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
// Items for one period. 'live' = the last 90 days, 'YYYY-MM' = one month, 'YYYY' = the whole year.
// Live cards plus any archive months loaded so far; backfill items follow the switch.
const isYear = p => /^\d{4}$/.test(p);
const isMonth = p => /^\d{4}-\d{2}$/.test(p);
function dshBase(p){
  return p === 'live' ? attacks.filter(i => dshBackfillOn || !i.backfill) : dshYearPool();
}
function dshYearOf(i){ return dhakaYMD(whenOf(i)).slice(0, 4); }
// Live sections follow their Weekly/Monthly mode; a chosen month or year means all of it.
function dshWithin(i, p, m){
  if (p === 'live') return inTime(i, c => dshInPeriod(c, m));
  if (isMonth(p)) return inTime(i, c => monthKey(whenOf(c)) === p);
  return dshYearOf(i) === p;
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
  dshArchive[ym] = attackCards(d.incidents || [], whenOf).filter(i => !i.update);
}
// Cards of one calendar month: live cards (90 days) plus the archived part from the index summary.
function dshLiveInMonth(ym){ return attacks.filter(i => (dshBackfillOn || !i.backfill) && inTime(i, c => whenOf(c) && monthKey(whenOf(c)) === ym)); }
function dshArchivedSummary(ym){
  const m = archiveIndex && archiveIndex[ym];
  if (!m) return { n: 0, kinds: {} };
  return dshBackfillOn ? { n: m.n, kinds: m.kinds || {} } : { n: m.nb, kinds: m.kinds_nb || {} };
}
function dshMonthCount(ym){ return dshLiveInMonth(ym).length + dshArchivedSummary(ym).n; }
function dshRangeLabel(a, b){
  return `<span class="dc-date">${fmtYMD(a)}</span> <span class="dc-month">to</span> <span class="dc-date">${fmtYMD(b)}</span>`;
}
function dshPeriodLabel(p, m){
  if (isMonth(p)){ const [a, b] = dshMonthRange(p); return dshRangeLabel(a, b); }
  if (isYear(p)){ const today = dhakaYMD(Date.now()); return dshRangeLabel(`${p}-01-01`, p === today.slice(0, 4) ? today : `${p}-12-31`); }
  const now = Date.now(), today = dhakaYMD(now);
  const start = m === 'monthly' ? monthKey(now) + '-01' : weekKey(now);
  return dshRangeLabel(start, today);
}
// Timeline buckets: months (12 of a year) or weeks.
function dshMonthBuckets(y){
  const out = [];
  for (let k = 1; k <= 12; k++){
    const key = `${y}-${String(k).padStart(2, '0')}`;
    const first = new Date(Date.UTC(y, k - 1, 1));
    out.push({ key, label: first.toLocaleDateString('en-GB', { month: 'short', year: 'numeric', timeZone: 'UTC' }), test: i => monthKey(whenOf(i)) === key });
  }
  return out;
}
function dshBuckets(p, m){
  const now = Date.now(), out = [];
  if (isYear(p)) return dshMonthBuckets(Number(p));
  if (isMonth(p)){
    if (m === 'monthly') return dshMonthBuckets(Number(p.slice(0, 4)));
    const y = Number(p.slice(0, 4)), mo = Number(p.slice(5, 7));
    const [, b] = dshMonthRange(p);
    const weeks = [];
    for (let d = 1; d <= Number(b.slice(8)); d++){
      const k = weekKey(Date.UTC(y, mo - 1, d, 12));
      if (!weeks.includes(k)) weeks.push(k);
    }
    // A week that crosses into the next month counts only the items dated in this month.
    return weeks.map(key => ({ label: 'Week of ' + fmtYMD(key), test: i => weekKey(whenOf(i)) === key && monthKey(whenOf(i)) === p }));
  }
  if (m === 'monthly'){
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
// Each axis label and each axis number takes its own palette colour, so neighbours never match.
const dshTickCol = ctx => DSH_COLORS[ctx.index % DSH_COLORS.length];
function dshBarOptions(horizontal){
  return {
    maintainAspectRatio: false,
    indexAxis: horizontal ? 'y' : 'x',
    plugins: { legend: { display: false } },
    scales: {
      x: { beginAtZero: true, ticks: { color: dshTickCol, precision: 0, font: { weight: '600' } }, grid: { color: '#3d5582' } },
      y: { beginAtZero: true, ticks: { color: dshTickCol, precision: 0, font: { weight: '600' } }, grid: { color: '#3d5582' } }
    }
  };
}
const dshPct = (n, total) => {
  const v = total ? n / total * 100 : 0;
  return v > 0 && v < 1 ? '<1%' : Math.round(v) + '%';
};
const dshTotal = n => ` · Total ${numSpan(n.toLocaleString('en-US'), 1)}`;
// Ring charts: one legend line per slice with its name, number and share, in the colour of the slice.
function dshLegend(names, counts, colours, total){
  const narrow = window.innerWidth < 700;
  return { position: narrow ? 'bottom' : 'right', labels: { color: '#eef3fb', boxWidth: 16, padding: narrow ? 10 : 14, font: { size: narrow ? 13 : 15, weight: '700' },
    generateLabels: () => names.map((n, i) => ({ text: `${n}: ${counts[i].toLocaleString('en-US')} (${dshPct(counts[i], total)})`,
      fillStyle: colours[i], strokeStyle: colours[i], fontColor: colours[i], lineWidth: 0, hidden: false, index: i, datasetIndex: 0 })) }, onClick: () => {} };
}
// Ring charts: the share on each slice (small slices have it in the legend only) and the total in the middle.
function dshRingNumbers(counts, total, word){
  return { id: 'dshRingNumbers', afterDatasetsDraw(chart){
    const { ctx } = chart, arcs = chart.getDatasetMeta(0).data;
    if (!arcs.length) return;
    const font = Chart.defaults.font.family, { x, y, innerRadius, outerRadius } = arcs[0];
    ctx.save();
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = '#10213f'; ctx.font = `800 ${Math.max(11, Math.min(15, outerRadius / 8))}px ${font}`;
    if (total) arcs.forEach((a, i) => {
      if (counts[i] / total < 0.05) return;
      const c = a.getCenterPoint();
      ctx.fillText(dshPct(counts[i], total), c.x, c.y);
    });
    const size = Math.max(16, Math.min(34, innerRadius / 2));
    ctx.fillStyle = '#eef3fb'; ctx.font = `800 ${size}px ${font}`;
    ctx.fillText(total.toLocaleString('en-US'), x, y - size * 0.25);
    ctx.fillStyle = '#b4c3dc'; ctx.font = `600 ${Math.max(11, size * 0.42)}px ${font}`;
    ctx.fillText(word, x, y + size * 0.6);
    ctx.restore();
  } };
}
// Bar charts: the number at the end of each bar. With a total, its share stands below the number (beside it on flat bars).
function dshBarNumbers(total){
  return { id: 'dshBarNumbers', afterDatasetsDraw(chart){
    const { ctx } = chart, set = chart.data.datasets[0], flat = chart.options.indexAxis === 'y';
    ctx.save();
    ctx.textBaseline = 'middle'; ctx.textAlign = flat ? 'left' : 'center';
    const bars = chart.getDatasetMeta(0).data, face = Chart.defaults.font.family;
    let size = 12;
    if (!flat){   // the widest number must fit between its neighbours
      const room = bars.length > 1 ? bars[1].x - bars[0].x - 3 : 200;
      ctx.font = `800 14px ${face}`;
      const widest = Math.max(...set.data.map(n => ctx.measureText(n.toLocaleString('en-US')).width));
      size = Math.max(7, Math.min(14, Math.floor(14 * room / widest)));
    }
    bars.forEach((bar, i) => {
      const n = set.data[i], text = n.toLocaleString('en-US');
      ctx.fillStyle = '#eef3fb'; ctx.font = `800 ${size}px ${Chart.defaults.font.family}`;
      if (flat){
        ctx.fillText(text, bar.x + 6, bar.y);
        if (total){ const w = ctx.measureText(text).width; ctx.fillStyle = '#b4c3dc'; ctx.font = `600 11px ${face}`; ctx.fillText(`(${dshPct(n, total)})`, bar.x + 10 + w, bar.y); }
        return;
      }
      ctx.fillText(text, bar.x, bar.y - (total ? size + 10 : 10));
      if (total){ ctx.fillStyle = '#b4c3dc'; ctx.font = `600 ${Math.max(7, size - 2)}px ${face}`; ctx.fillText(dshPct(n, total), bar.x, bar.y - 9); }
    });
    ctx.restore();
  } };
}
// Attackers chart: "Country: " or "Organisation or group: " in one colour, the name in another, each row different.
const dshSplitLabels = {
  id: 'dshSplitLabels',
  afterDraw(chart){
    const { ctx, scales: { y }, chartArea } = chart;
    const labels = chart.data.labels || [];
    ctx.save();
    ctx.font = '600 12px ' + Chart.defaults.font.family;
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'left';
    labels.forEach((lab, i) => {
      const m = /^(.*?: )(.*)$/.exec(lab);
      const prefix = m ? m[1] : '', name = m ? m[2] : lab;
      const yy = y.getPixelForValue(i);
      const nameCol = DSH_COLORS[i % DSH_COLORS.length], prefixCol = DSH_COLORS[(i + 4) % DSH_COLORS.length];
      const nameW = ctx.measureText(name).width;
      const xRight = chartArea.left - 8;
      ctx.fillStyle = nameCol;
      ctx.fillText(name, xRight - nameW, yy);
      if (prefix){
        ctx.fillStyle = prefixCol;
        ctx.fillText(prefix, xRight - nameW - ctx.measureText(prefix).width, yy);
      }
    });
    ctx.restore();
  }
};
const dshSec = {};         // each section's own choice: 'auto' (follows the top period) or a value of dshSecSel
const dshSecLoading = {};  // true while one section loads its archive months
// The period one section shows: 'week' (default, this week), 'month' (this month), or a past month 'YYYY-MM'.
function dshEffective(key){
  const v = dshSec[key] || 'week';
  if (v === 'week') return { p: 'live', m: 'weekly' };
  if (v === 'month') return { p: 'live', m: 'monthly' };
  return { p: v, m: 'weekly' };
}
// Loads the archive months one period needs: one month, or every month of a year that has news.
async function dshEnsure(p){
  if (p === 'live') return;
  await dshLoadIndex();
  const months = isMonth(p) ? [p] : Object.keys(archiveIndex).filter(k => k.startsWith(p + '-'));
  await Promise.all(months.map(dshLoadMonth));
}
// Each section's own controls: This week and This month together (hidden while a past month is shown),
// and a past-month dropdown below them. The first dropdown option brings This week back.
function dshSecSel(key){
  const cur = dshSec[key] || 'week';
  const today = dhakaYMD(Date.now()), year = today.slice(0, 4), curM = Number(today.slice(5, 7));
  const btn = (v, l) => `<button type="button" class="dsh-sec-btn${cur === v ? ' on' : ''}" data-sec="${key}" data-v="${v}">${l}</button>`;
  const opt = (v, l) => `<option value="${v}"${cur === v ? ' selected' : ''}>${l}</option>`;
  let o = opt('week', 'This week (current)');
  for (let m = 1; m < curM; m++){
    const ym = `${year}-${String(m).padStart(2, '0')}`;
    o += opt(ym, dshMonthName(ym));
  }
  return `<span class="dsh-sec-ctrl"><span class="dsh-seg"${isMonth(cur) ? ' hidden' : ''}>${btn('week', 'This week')}${btn('month', 'This month')}</span>` +
    `<select class="dsh-sec-sel" data-sec="${key}" aria-label="Pick a past month">${o}</select></span>`;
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
  const inc = attacks.filter(i => bellIsBD(i) && inTime(i, recent));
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

// Day key in Dhaka time, e.g. 2026-12-10
function dshDayKey(t){ return dhakaYMD(t); }  // YYYY-MM-DD in Dhaka (shared formatter from core.js)

// Threat level: serious incidents of the last 24 hours against the usual daily count (median of the last 30 days, today excluded).
function dshThreatHtml(threeCountry){
  const now = Date.now();
  const R = DSH_THREAT;
  const day = threeCountry.filter(i => { const t = foundMs(i) || whenOf(i); return t && now - t <= DSH_DAY_MS; });
  const serious = day.filter(dshIsSerious);
  const today = serious.length;

  // Usual count: serious incidents per Dhaka day over the last 30 days; days with no news count as 0.
  const pastKeys = [];
  for (let d = 1; d <= R.baseDays; d++) pastKeys.push(dshDayKey(now - d * DSH_DAY_MS));
  const seriousBy = {}, newsDays = new Set();
  threeCountry.forEach(i => {
    const t = foundMs(i) || whenOf(i);
    if (!t) return;
    const k = dshDayKey(t);
    newsDays.add(k);
    if (dshIsSerious(i)) seriousBy[k] = (seriousBy[k] || 0) + 1;
  });
  const historyDays = pastKeys.filter(k => newsDays.has(k)).length;
  const counts = pastKeys.map(k => seriousBy[k] || 0).sort((a, b) => a - b);
  const mid = counts.length / 2;
  const usual = counts.length % 2 ? counts[Math.floor(mid)] : (counts[mid - 1] + counts[mid]) / 2;

  const enough = historyDays >= R.minDays;
  let level = 0; // 0 = not enough history yet
  if (enough) {
    if (today >= Math.max(R.redMin, R.redMult * usual)) level = 4;
    else if (today >= Math.max(R.elevMin, R.elevMult * usual)) level = 3;
    else if (today >= R.guardMin) level = 2;
    else level = 1;
  }
  const name = enough ? DSH_LEVELS[level - 1] : 'Not enough history yet';
  const sector = dshTop(dshTally(day.map(dshIndustry)));
  const country = dshTop(dshTally(day.map(i => i.country)));
  const latest = serious[0];
  const latestText = latest ? `${esc(latest.title || '')} (<span class="dc-date">${esc(latest.date || latest.found_at || '')}</span>)` : 'None in the last 24 hours';
  const basis = enough
    ? `Serious incidents, last 24 hours: <span class="dc-num">${today}</span> · Usual per day (30-day median): <span class="dc-num">${usual}</span>`
    : `Need news on at least ${R.minDays} of the last ${R.baseDays} days before a level is shown. So far: <span class="dc-num">${historyDays}</span> days. Serious incidents, last 24 hours: <span class="dc-num">${today}</span>`;
  return `<section class="dsh-threat lvl${level}">
  <div class="dsh-threat-head"><span class="dsh-threat-label">THREAT LEVEL</span><span class="dsh-threat-name">${name}</span></div>
  <div class="dsh-steps">${[1, 2, 3, 4].map(n => `<span class="s${n}${n <= level ? ' on' : ''}"></span>`).join('')}</div>
  <div class="dsh-threat-meta">${basis} · Most targeted sector: <span class="dc-sector">${esc(sector)}</span></div>
  <div class="dsh-threat-meta">Latest serious: ${latestText}</div>
  <p class="dsh-note">Estimate from collected news for Bangladesh, India and Myanmar. Not an official warning.</p>
</section>`;
}


// Live cards plus any archive month that was loaded (the month picked in the period list), backfill switch applied.
function dshYearPool(){
  const seen = new Set(), out = [];
  [...attacks, ...Object.values(dshArchive).flat()].forEach(i => {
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
function dshStatusInPeriod(i, mode, p){
  const t = whenOf(i);
  if (!t) return false;
  const now = Date.now();
  if (mode === 'weekly') return weekKey(t) === weekKey(now);
  if (mode === 'monthly') return monthKey(t) === (isMonth(p) ? p : monthKey(now));
  return dhakaYMD(t).slice(0, 4) === (isYear(p) ? p : dhakaYMD(now).slice(0, 4));
}

// Each chart section is built and drawn on its own, so its toggle only changes that section.
function dshSection(key){
  const E = dshEffective(key), P = E.p, M = E.m;
  const base = dshBase(P);
  const three = base.filter(i => DSH_COUNTRIES.includes(i.country));
  if (key === 'pie'){
    const items = three.filter(i => dshWithin(i, P, M));
    const counts = DSH_COUNTRIES.map(c => items.filter(i => i.country === c).length);
    const total = counts.reduce((a, b) => a + b, 0);
    const title = 'Attacks on Bangladesh, India, Myanmar · ' + dshPeriodLabel(P, M);
    // With no attack the ring is still split into the three country colours, each labelled with its count (0),
    // so the chart always shows which countries it covers.
    const shown = total ? counts : DSH_COUNTRIES.map(() => 1);
    const colours = DSH_COUNTRIES.map((c, n) => c === 'Bangladesh' ? DSH_BD_COLOR : DSH_PIE_COLORS[n]);
    const note = total ? '' : 'No attack reported for these three countries in this period.';
    return { title, body: dshCanvas('dshPie'), note, canvas: 'dshPie', cfg: { type: 'doughnut', plugins: [dshRingNumbers(counts, total, 'attacks')],
      data: { labels: DSH_COUNTRIES, datasets: [{ data: shown, backgroundColor: colours, borderColor: '#2a4068', borderWidth: 2 }] },
      options: { maintainAspectRatio: false, cutout: '55%', plugins: { legend: dshLegend(DSH_COUNTRIES, counts, colours, total),
        tooltip: { callbacks: { label: ctx => `${DSH_COUNTRIES[ctx.dataIndex]}: ${counts[ctx.dataIndex]} (${dshPct(counts[ctx.dataIndex], total)})` } } } } } };
  }
  if (key === 'timeline'){
    const byMonth = P === 'live' ? M === 'monthly' : (isYear(P) || M === 'monthly');
    const b = dshBuckets(P, M);
    // All countries. Months older than the live 90 days come from the archive, so the 12-month view uses the year pool.
    const counts = byMonth ? b.map(x => dshMonthCount(x.key)) : b.map(x => base.filter(i => inTime(i, x.test)).length);
    // Date range shown on the title: 8 weeks or 12 months up to today, or the chosen past month.
    const nowMs = Date.now();
    let range;
    if (P !== 'live') range = dshPeriodLabel(P, 'weekly');
    else if (byMonth){ const [yy, mm] = monthKey(nowMs).split('-').map(Number); range = dshRangeLabel(new Date(Date.UTC(yy, mm - 12, 1)).toISOString().slice(0, 10), dhakaYMD(nowMs)); }
    else range = dshRangeLabel(weekKey(nowMs - 7 * 7 * DSH_DAY_MS), dhakaYMD(nowMs));
    const title = 'Attack timeline · all countries · ' + range + dshTotal(counts.reduce((a, b) => a + b, 0));
    if (!counts.some(Boolean)) return { title, body: '<div class="dsh-empty">No attacks in this range.</div>', canvas: null };
    // Each month (or week) has its own colour, on the bar and on its name below the bar.
    const colours = counts.map((_, n) => DSH_COLORS[n % DSH_COLORS.length]);
    const opts = dshBarOptions(false);
    opts.scales.x.ticks.color = ctx => colours[ctx.index] || '#b4c3dc';
    opts.scales.x.ticks.font = { weight: '700' };
    opts.scales.y.grace = '12%';
    const note = 'Every attack worldwide once, on the day of its first report. The pie and threat level show Bangladesh, India and Myanmar only.';
    return { title, body: dshCanvas('dshTimeline'), note, canvas: 'dshTimeline', cfg: { type: 'bar', plugins: [dshBarNumbers(0)], data: { labels: b.map(x => x.label), datasets: [{ label: 'Attacks', data: counts, backgroundColor: colours }] }, options: opts } };
  }
  if (key === 'country'){
    const items = base.filter(i => (i.country || '').trim() && dshWithin(i, P, M));
    const hiddenCountry = base.filter(i => !(i.country || '').trim() && dshWithin(i, P, M)).length;
    const top = dshTally(items.map(i => i.country)).slice(0, 10);
    const beyond = items.length - top.reduce((sum, c) => sum + c[1], 0);
    const title = 'Attacked countries · ' + dshPeriodLabel(P, M) + dshTotal(items.length + hiddenCountry);
    const note = `Countries where the attacks hit (the victims), all countries, highest first. Hidden, meaning the news does not state the country: <span class="dc-num">${hiddenCountry}</span>.${beyond ? ` Countries after the top 10: <span class="dc-num">${beyond}</span>.` : ''}`;
    if (!top.length && !hiddenCountry) return { title, body: '<div class="dsh-empty">No attacks in this period.</div>', note, canvas: null };
    const labels = top.map(c => c[0]), data = top.map(c => c[1]);
    const colours = top.map((c, n) => c[0] === 'Bangladesh' ? DSH_BD_COLOR : DSH_COLORS[n % DSH_COLORS.length]);
    const periodTotal = items.length + hiddenCountry;   // the share is of every attack in the period, also outside the top 10
    const opts = dshBarOptions(false);
    opts.scales.y.grace = '22%';
    if (hiddenCountry){ labels.push(['Others', 'Country']); data.push(hiddenCountry); colours.push('#7384E7'); }
    return { title, body: dshCanvas('dshCountry'), note, canvas: 'dshCountry', cfg: { type: 'bar', plugins: [dshBarNumbers(periodTotal)], data: { labels, datasets: [{ label: 'Attacks', data, backgroundColor: colours }] }, options: opts } };
  }
  if (key === 'attackers'){
    // Who is named as the attacker (claimed by the news): a country, or an organisation or hacker group.
    const items = base.filter(i => dshWithin(i, P, M));
    const cty = {}, org = {};
    let ctyItems = 0, orgItems = 0, unnamed = 0;
    items.forEach(i => {
      const a = (i.attacker || '').trim(), g = knownGroup(i.group);
      if (a && DSH_ATTACKER_COUNTRIES.includes(a)){ cty[a] = (cty[a] || 0) + 1; ctyItems++; return; }
      const name = a || g;
      if (name){ org[name] = (org[name] || 0) + 1; orgItems++; return; }
      unnamed++;
    });
    const named = ctyItems + orgItems;
    const title = 'Attackers <span style="color:#ffb36b">(claimed)</span>: countries and organisations · ' + dshPeriodLabel(P, M);
    const note = `Attacker named in the news: <span class="dc-num">${named}</span> of <span class="dc-num">${items.length}</span> items (countries <span class="dc-num">${ctyItems}</span>, organisations or groups <span class="dc-num">${orgItems}</span>). Hidden, meaning the news does not name the attacker: <span class="dc-num">${unnamed}</span>. Claimed by the news, not verified.`;
    if (!items.length) return { title, body: '<div class="dsh-empty">No news in this period.</div>', note, canvas: null };
    const rows = [
      ...Object.entries(cty).map(([n, c]) => ['Country: ' + n, c, '#7fd1ff']),
      ...Object.entries(org).map(([n, c]) => ['Organisation or group: ' + n, c, '#ffc857'])
    ].sort((x, y) => y[1] - x[1]).slice(0, 12);
    // Items with no named attacker are always shown as "Hidden", so the chart total matches the news count.
    if (unnamed) rows.push(['Hidden (not named in the news)', unnamed, '#7ba7bd']);
    const opts = dshBarOptions(false);
    opts.indexAxis = 'y';
    opts.scales.x.grace = '14%';
    opts.scales.y.ticks = { color: 'transparent', font: { size: 12, weight: '600' } };
    return { title, body: dshCanvas('dshAttackers'), note, canvas: 'dshAttackers', cfg: { type: 'bar', plugins: [dshSplitLabels, dshBarNumbers(items.length)], data: { labels: rows.map(r => r[0]), datasets: [{ label: 'Items', data: rows.map(r => r[1]), backgroundColor: rows.map(r => r[2]) }] }, options: opts } };
  }
  if (key === 'status'){
    const mode = (P !== 'live' && M === 'weekly') ? 'monthly' : M;
    const yr = P === 'live' ? dhakaYMD(Date.now()).slice(0, 4) : P.slice(0, 4);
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
      const items = dshYearPool().filter(i => inTime(i, c => dshStatusInPeriod(c, mode, P)));
      items.forEach(i => { c[dshStatusKind(i)]++; });
      total = items.length;
    }
    const label = mode === 'weekly' ? dshPeriodLabel(P, 'weekly') : mode === 'monthly' ? dshPeriodLabel(P, 'monthly') : `<span class="dc-month">${yr}</span>`;
    const title = 'Verification status · ' + label;
    if (!total) return { title, body: '<div class="dsh-empty">No news in this period.</div>', canvas: null };
    const col = DSH_STATUS_COLORS, kinds = ['Confirmed', 'Claimed', 'Reported'];
    const tiles = ['Confirmed', 'Claimed', 'Reported'].map(k =>
      `<div class="st-tile" style="border-color:${col[k]}"><span style="color:${col[k]}">${k}</span><b style="color:${col[k]}">${c[k]}</b></div>`).join('') +
      `<div class="st-tile" style="border-color:${col.Total}"><span style="color:${col.Total}">Total</span><b style="color:${col.Total}">${total}</b></div>`;
    return { title, body: `<div class="st-wrap">${dshCanvas('dshStatus')}<div class="st-tiles">${tiles}</div></div>`, canvas: 'dshStatus',
      cfg: { type: 'doughnut', plugins: [dshRingNumbers(kinds.map(k => c[k]), total, 'attacks')], data: { labels: kinds, datasets: [{ data: kinds.map(k => c[k]), backgroundColor: kinds.map(k => col[k]), borderColor: '#2a4068', borderWidth: 3 }] },
        options: { maintainAspectRatio: false, cutout: '55%', plugins: { legend: { ...dshLegend(kinds, kinds.map(k => c[k]), kinds.map(k => col[k]), total), position: 'bottom' },
          tooltip: { callbacks: { label: ctx => `${kinds[ctx.dataIndex]}: ${ctx.raw} (${dshPct(ctx.raw, total)})` } } } } } };
  }
  // ind: sector, segment and the organisations hit, all countries (the three-country filter left it empty
  // whenever Bangladesh, India and Myanmar had no attack in the period)
  const title = 'Attacks by sector and organisation · all countries · ' + dshPeriodLabel(P, M);
  const bySeg = {};
  let unclassified = 0;
  const inPeriod = base.filter(i => dshWithin(i, P, M));
  inPeriod.forEach(i => {
    const s = dshSegment(i);
    if (!s){ unclassified++; return; }
    bySeg[s.sub] = bySeg[s.sub] || { main: s.main, total: 0, names: {} };
    bySeg[s.sub].total++;
    const n = cleanTarget(knownName(i.target)) || orgFromTitle(i.title) || 'Hidden';
    bySeg[s.sub].names[n] = (bySeg[s.sub].names[n] || 0) + 1;
  });
  const segs = Object.entries(bySeg).sort((x, y) => y[1].total - x[1].total).slice(0, 16);
  const smaller = inPeriod.length - unclassified - segs.reduce((sum, x) => sum + x[1].total, 0);
  const note = `Sector and organisation come from the named target and words in the headline, so this is an estimate. Hidden, meaning no sector can be named from the news: <span class="dc-num">${unclassified}</span>.${smaller ? ` Smaller sectors not shown: <span class="dc-num">${smaller}</span>.` : ''} The share is of all <span class="dc-num">${inPeriod.length}</span> attacks.`;
  if (!segs.length) return { title, body: '<div class="dsh-empty">No classified sector attacks in this period.</div>', note, canvas: null };
  // Bar length is relative to the largest count shown, so it always fills the row for the top segment.
  const max = segs[0][1].total;
  const groups = {};
  segs.forEach(([sub, v]) => { (groups[v.main] = groups[v.main] || []).push([sub, v]); });
  // Every bar gets its own colour from the number palette, and its total uses the same colour.
  // Keywords and their counts take other palette colours, so neighbouring words differ.
  // Softer, lighter pastel shades for this section only, so the bars and numbers are easier on the eye on the dark background.
  const SEC_PAL = ['#ff9e9e', '#8fd8ff', '#ffd978', '#c4f27a', '#d4a8ff', '#ffbf80', '#7fe0f5', '#ff9fcf'];
  let rowN = 0;
  const body = Object.keys(groups).map(main => {
    return `<div class="dsh-seg-group"><h5><span class="dc-sector">${esc(main)}</span></h5>` + groups[main].map(([sub, v]) => {
      const color = SEC_PAL[rowN % SEC_PAL.length];
      const names = Object.entries(v.names).sort((x, y) => y[1] - x[1]).slice(0, 4).map(([n, c], j) => {
        const k = SEC_PAL[(rowN + j + 3) % SEC_PAL.length];
        return `<span class="dc-target" style="color:${k}">${esc(n)}</span> (<span class="sg-n" style="color:${k}">${c}</span>)`;
      }).join(', ');
      rowN++;
      const pct = Math.max(4, Math.round(v.total / max * 92));   // room for the number at the end
      return `<div class="dsh-seg-row"><div class="dsh-seg-text"><b class="dc-kw">${esc(sub)}</b><span>${names}</span></div>` +
        `<div class="dsh-seg-bar"><i style="width:${pct}%;background:${color}"></i><em class="sg-n" style="color:${color}">${v.total}&nbsp;(${dshPct(v.total, inPeriod.length)})</em></div></div>`;
    }).join('') + '</div>';
  }).join('');
  return { title, body, note, canvas: null };
}

function dshDraw(key){
  const el = document.getElementById('dsh-' + key);
  if (!el) return;
  if (dshCharts[key]) { dshCharts[key].destroy(); delete dshCharts[key]; }
  if (dshLoading || dshSecLoading[key]){ el.innerHTML = `<h4><span>Loading archive…</span>${dshSecSel(key)}</h4>`; return; }
  const s = dshSection(key);
  el.innerHTML = `<h4><span>${s.title}</span>${dshSecSel(key)}</h4>${s.body}${s.note ? `<p class="dsh-note">${s.note}</p>` : ''}`;
  colourNums(el);
  if (s.canvas) dshCharts[key] = new Chart(document.getElementById(s.canvas), s.cfg);
}

// Notifications: all countries, rolling last 3 days, newest first, 10 per page.
// Backfill items follow the "Include backfill items" switch. The Bangladesh list is fixed above the pager.
function dshNoteItems(){
  const from = Date.now() - DSH_NOTE_MS;
  return all.filter(i => (dshBackfillOn || !i.backfill) && foundMs(i) >= from).sort((x, y) => foundMs(y) - foundMs(x));
}
function dshNotePager(pages){
  if (pages <= 1) return '';
  const block = Math.floor((dshNotePage - 1) / 5), from = block * 5 + 1, to = Math.min(pages, from + 4);
  let b = `<button class="dsh-pg-nav" data-dir="-1" aria-label="Previous page"${dshNotePage <= 1 ? ' disabled' : ''}>&#8249;</button>`;
  for (let i = from; i <= to; i++) b += `<button class="dsh-pg-btn${i === dshNotePage ? ' on' : ''}" data-p="${i}">${i}</button>`;
  b += `<button class="dsh-pg-nav" data-dir="1" aria-label="Next page"${dshNotePage >= pages ? ' disabled' : ''}>&#8250;</button>`;
  return `<div class="pager dsh-pager">${b}</div>`;
}
function dshNotifyBody(){
  const items = dshNoteItems();
  const pages = Math.max(1, Math.ceil(items.length / DSH_NOTE_PAGE));
  dshNotePage = Math.min(Math.max(1, dshNotePage), pages);
  const page = items.slice((dshNotePage - 1) * DSH_NOTE_PAGE, dshNotePage * DSH_NOTE_PAGE);
  const bd = items.filter(bellIsBD).slice(0, 10);
  const latest = page.length ? page.map(bellLine).join('') : `<div class="bn-empty">No news in the last ${numSpan(3, 2)} days.</div>`;
  const bdHtml = bd.length ? bd.map(bellLine).join('') : '<div class="bn-empty">Nothing recent about Bangladesh.</div>';
  return `<h4><span>Latest (last ${numSpan(3, 3)} days) · ${items.length} total</span></h4><div id="dshNoteList">${latest}</div>${dshNotePager(pages)}` +
    `<h4>Bangladesh</h4>${bdHtml}<div class="bn-empty" style="margin-top:8px">New since last read: <span class="rc3"><b>${bellNew().length}</b></span></div>`;
}
// Refreshes only the notification list (called after each data reload and on page clicks).
function dshRefreshNotify(){
  const el = document.getElementById('dshNotifyBody');
  if (!el) return;
  el.innerHTML = dshNotifyBody();
  const badge = document.querySelector('#dshNotify .bell-badge');
  const n = bellNew().length;
  if (badge){ badge.textContent = n > 99 ? '99+' : n; badge.classList.toggle('hidden', !n); }
}
document.getElementById('reports').addEventListener('click', e => {
  const nav = e.target.closest('.dsh-pg-nav'), pg = e.target.closest('.dsh-pg-btn');
  if (!nav && !pg) return;
  dshNotePage = nav ? dshNotePage + Number(nav.dataset.dir) : Number(pg.dataset.p);
  dshRefreshNotify();
  const list = document.getElementById('dshNotifyBody');
  if (list) list.scrollTop = 0;
});

function renderDashboard(){
  predictBarOn('dashboard');
  rptText = '';
  const threeCountry = attacks.filter(i => DSH_COUNTRIES.includes(i.country));
  const desktop = window.matchMedia('(min-width:621px)').matches;

  const unread = bellNew().length;

  const scrollY = window.scrollY;
  Object.keys(dshCharts).forEach(k => { dshCharts[k].destroy(); delete dshCharts[k]; });
  document.getElementById('reports').innerHTML = `
<section class="report rpt dsh" id="dashboard">
<h3>Dashboard — Bangladesh, India, Myanmar</h3>
${dshPickerHtml()}
<div class="dsh-grid">
  <section class="dsh-card" id="dsh-pie"></section>
  <details class="dsh-card dsh-notify" id="dshNotify" ${(desktop || dshNotifyOpen) ? 'open' : ''}>
    <summary><span class="sum-title">Notifications · last ${numSpan(3, 1)} days</span><button type="button" class="dsh-bell" aria-label="Notifications">&#128276;<span class="bell-badge ${unread ? '' : 'hidden'}">${unread > 99 ? '99+' : unread}</span></button><span class="dsh-chev" aria-hidden="true">&#9660;</span></summary>
    <div class="dsh-list" id="dshNotifyBody">${dshNotifyBody()}</div>
  </details>
  <section class="dsh-card dsh-full" id="dsh-timeline"></section>
  <section class="dsh-card dsh-full" id="dsh-country"></section>
  <section class="dsh-card dsh-full" id="dsh-ind"></section>
  <section class="dsh-card dsh-full" id="dsh-attackers"></section>
  <section class="dsh-card dsh-full" id="dsh-status"></section>
</div>
</section>`;
  ['pie', 'timeline', 'country', 'ind', 'attackers', 'status'].forEach(dshDraw);
  // Yearly status and the 12-month timeline use the small archive index; redraw them once it has arrived.
  dshLoadIndex().then(() => { dshDraw('status'); dshDraw('timeline'); });
  colourNums(document.getElementById('reports'));
  window.scrollTo(0, scrollY);
}

function dshPickerHtml(){
  const today = dhakaYMD(Date.now()), year = today.slice(0, 4), curM = Number(today.slice(5, 7));
  const opts = [`<option value="live"${dshPeriod === 'live' ? ' selected' : ''}>Live: this week and this month</option>`];
  for (let m = 1; m <= 12; m++){
    const ym = `${year}-${String(m).padStart(2, '0')}`;
    opts.push(`<option value="${ym}"${dshPeriod === ym ? ' selected' : ''}${m > curM ? ' disabled' : ''}>${dshMonthName(ym)}</option>`);
  }
  return `<div class="dsh-ctrl"><label><b>Duration</b> <select id="dshPeriod">${opts.join('')}</select></label>` +
    `<label><input type="checkbox" id="dshBackfill"${dshBackfillOn ? ' checked' : ''}> <b>Include backfill items</b></label></div>`;
}
function dshDrawAll(){ ['pie', 'timeline', 'country', 'ind', 'attackers', 'status'].forEach(dshDraw); }

function predictBarOn(mode){
  document.querySelectorAll('#predictBar .rpt-sub').forEach(b => b.classList.toggle('on', b.dataset.m === mode));
}

// This week / This month buttons: change only their own section (no archive needed).
document.getElementById('reports').addEventListener('click', e => {
  const b = e.target.closest('.dsh-sec-btn');
  if (!b) return;
  dshSec[b.dataset.sec] = b.dataset.v;
  dshDraw(b.dataset.sec);
});
// Each section has its own period; changing it redraws only that section, and loads only its months.
document.getElementById('reports').addEventListener('change', async e => {
  const t = e.target;
  if (t.classList && t.classList.contains('dsh-sec-sel')){
    const key = t.dataset.sec;
    dshSec[key] = t.value;
    const p = dshEffective(key).p;
    if (p === 'live'){ dshDraw(key); return; }
    dshSecLoading[key] = true;
    dshDraw(key);
    await dshEnsure(p);
    dshSecLoading[key] = false;
    dshDraw(key);
    return;
  }
  if (t.id === 'dshBackfill'){ dshBackfillOn = t.checked; dshDrawAll(); dshRefreshNotify(); return; }
  if (t.id !== 'dshPeriod') return;
  const ym = t.value;
  dshPeriod = ym;
  // The top period sets every section at once; each section can then be changed on its own.
  ['pie', 'timeline', 'country', 'ind', 'attackers', 'status'].forEach(k => { dshSec[k] = isMonth(ym) ? ym : 'week'; });
  if (ym === 'live'){ dshLoading = false; dshDrawAll(); return; }
  dshLoading = true;
  dshDrawAll();
  await dshEnsure(ym);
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
