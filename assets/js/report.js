// Report view: Daily, Weekly and Monthly summaries and the Warnings list.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

// ---------- Report (Daily / Weekly / Monthly Summary) ----------
let reportMode = 'daily';    // Report: daily | weekly | monthly
let predictMode = 'dashboard'; // Predictive Analysis: dashboard | analysis | warnings (Dashboard opens first)
let rptText = '';
let rptPageText = '';           // warnings on the current page only (Copy this page)            // plain text of the report currently on screen
let rptItems = [];
let rptMeta = {};            // header details of that report (title, period, count) for its PDF and Word files           // cards of the report block on screen (its Text, PDF, DOC, Image, Share buttons use them)

function kindOf(i){
  const t = ((i.title || '') + ' ' + (i.impact || '') + ' ' + (i.impact_key || '')).toLowerCase();
  if (t.includes('ransomware')) return 'Ransomware';
  if (t.includes('ddos')) return 'DDoS attack';
  if (/\b(breach|breached|leak|leaked|stolen|exposed)\b/.test(t)) return 'Data breach or leak';
  if (/\bdefac/.test(t)) return 'Website defacement';
  if (/\b(offline|outage|disrupt|disrupted|wiped)\b/.test(t)) return 'Service disruption';
  if (t.includes('espionage')) return 'Espionage';
  if (/\bai\b/.test(t)) return 'AI-assisted attack';
  return 'Other cyberattack';
}
function topN(values, n){ return dshTally(values).slice(0, n); }
function listOf(pairs){
  return pairs.length ? pairs.map(([k, c]) => `${k} (${c})`).join(', ') : 'Not confirmed';
}
function cleanTarget(t){
  return String(t || '').replace(/\s+(Begins|Starts|Launches|Says|Confirms|Is|Has|Was|Will|Reports)\b.*$/i, '').trim();
}
function reportLines(items, mode){
  const total = items.length;
  const kinds = topN(items.map(kindOf), 3);
  // The rest is named too, so the numbers of the line add up to the total.
  const otherKinds = total - kinds.reduce((sum, k) => sum + k[1], 0);
  const kindList = otherKinds ? [...kinds, ['Other types', otherKinds]] : kinds;
  const groups = topN(items.map(i => knownGroup(i.group)).filter(Boolean), 5);
  const top = kinds.length ? kinds[0] : null;
  if (mode === 'weekly' || mode === 'daily'){
    const when = mode === 'daily' ? 'on this day' : 'this week';
    return [
      `Total incidents ${when}: ${total}`,
      `Types of attack: ${listOf(kindList)}`,
      `Groups active: ${listOf(groups)}`,
      top ? `Overall: ${when} ${total} incidents were reported. Most were ${top[0].toLowerCase()} (${top[1]} of ${total}).` : `Overall: no incidents ${when} yet.`
    ];
  }
  const targets = topN(items.map(i => cleanTarget(knownName(i.target))).filter(t => GOV_TARGET.test(t)), 5);
  const countries = topN(items.map(i => i.country), 5);
  return [
    `Total incidents this month: ${total}`,
    `Most common types: ${listOf(kindList)}`,
    `Most targeted institutions: ${listOf(targets)}`,
    `Most affected countries: ${listOf(countries)}`,
    `Groups carrying out attacks: ${listOf(groups)}`
  ];
}
// ---------- Warnings: advisories from authorities, Bangladesh first ----------
function advLine(a){
  const url = /^https?:\/\//.test(a.source || '') ? a.source : '';
  const title = url ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(a.title)}</a>` : esc(a.title);
  return `<li><span class="rc0">${esc(a.date || '')}</span> · <span class="rc1">${esc(a.issuer || 'Other')}</span> · ${title}</li>`;
}
// Filters shown above the list; each keeps only the warnings it names.
const WARN_FILTERS = [
  ['all', 'All', () => true],
  ['bd', 'Bangladesh', a => a.bangladesh],
  ['us', 'FBI / CISA', a => ['FBI', 'CISA', 'NSA'].includes(a.issuer)],
  ['in', 'CERT-In', a => a.issuer === 'CERT-In'],
  ['other', 'Others', a => !a.bangladesh && !['FBI', 'CISA', 'NSA', 'CERT-In'].includes(a.issuer)]
];
let warnFilter = 'all';
// The two boxes (Bangladesh Alert, Threat Level) scan all incidents. Work them out once per data load
// and per minute, not on every page / filter click.
let _boxCache = { all: null, adv: null, minute: -1, bd: '', th: '' };
function boxesHtml(){
  const minute = Math.floor(Date.now() / 60000);
  if (_boxCache.all !== all || _boxCache.adv !== advisories || _boxCache.minute !== minute) {
    _boxCache = { all, adv: advisories, minute,
      bd: bdAlertHtml(),
      th: dshThreatHtml(attacks.filter(i => DSH_COUNTRIES.includes(i.country))) };
  }
  return _boxCache;
}
function renderWarnings(){
  predictBarOn('warnings');
  document.getElementById('stats').classList.add('hidden');
  document.getElementById('statsLabel').classList.add('hidden');
  const test = (WARN_FILTERS.find(f => f[0] === warnFilter) || WARN_FILTERS[0])[2];
  // Bangladesh warnings first, then the rest, newest first inside each.
  const list = [...advisories.filter(a => a.bangladesh), ...advisories.filter(a => !a.bangladesh)].filter(test);
  const size = pageSize();
  const page = pageSlice(list, size);
  // Each chip: its name and its count take different colours, and no neighbour shares one.
  const WF_PAL = ['#7fd1ff', '#ffc857', '#ff8fa3', '#9ee6a0', '#c9a7ff', '#ffb36b', '#7ee8c7', '#f5f08a', '#ff9fcf', '#8fb8ff'];
  const chips = WARN_FILTERS.map(([k, label, f], i) => `<button class="wf${k === warnFilter ? ' on' : ''}" data-wf="${k}"><span style="color:${WF_PAL[(2 * i) % 10]}">${label}</span> (<span style="color:${WF_PAL[(2 * i + 1) % 10]}">${advisories.filter(f).length}</span>)</button>`).join('');
  const warnLine = a => `- ${a.date} | ${a.issuer} | ${a.title}${a.source ? ' | ' + a.source : ''}`;
  rptText = ['*Cyber Watch — Warnings (all pages)*', ...list.map(warnLine)].join('\n');
  rptPageText = ['*Cyber Watch — Warnings (page ' + curPage + ')*', ...page.map(warnLine)].join('\n');
  document.getElementById('reports').innerHTML = `
<section class="report rpt" id="rptBox">
<h3>Warnings and advisories</h3>
<p class="dsh-note" style="margin:0 0 10px">Warnings from authorities such as FBI, CISA, NCSC, CERT-In and BGD e-GOV CIRT. They are not counted as incidents.</p>
<div class="warn-filters">${chips}</div>
<ol class="warn-list" start="${(curPage - 1) * size + 1}">${page.length ? page.map(advLine).join('') : '<li>No warnings in this filter yet.</li>'}</ol>
${pagerHtml(list.length, size)}
${boxesHtml().bd}
${boxesHtml().th}
</section>
<div class="foot card-foot"><button class="rpt-text" data-copy="page">Copy this page</button><button class="rpt-text" data-copy="all">Copy all warnings</button></div>`;
}
document.getElementById('reports').addEventListener('click', e => {
  const b = e.target.closest('.wf');
  if (!b) return;
  warnFilter = b.dataset.wf; curPage = 1; render();
});

// Daily report = the previous full Dhaka day (yesterday). The day is fixed for the whole of today,
// so its numbers do not change through the day.
function dailyDay(now){
  return dhakaYMD(now - 864e5);
}
function renderReport(){
  const now = Date.now();
  const today = dhakaYMD(now);
  let items, period, title;
  if (reportMode === 'daily'){
    const day = dailyDay(now);
    items = attacks.filter(i => inTime(i, c => whenOf(c) && dhakaYMD(whenOf(c)) === day));
    period = fmtYMD(day);
    title = 'Daily Summary';
  } else if (reportMode === 'weekly'){
    const wk = weekKey(now);
    items = attacks.filter(i => inTime(i, c => whenOf(c) && weekKey(whenOf(c)) === wk));
    period = `${fmtYMD(wk)} – ${fmtYMD(today)}`;
    title = 'Weekly Summary';
  } else {
    const mk = monthKey(now);
    items = attacks.filter(i => inTime(i, c => whenOf(c) && monthKey(whenOf(c)) === mk));
    period = `${fmtYMD(mk + '-01')} – ${fmtYMD(today)}`;
    title = 'Monthly Summary';
  }
  statsFor(items, period);
  const lines = reportLines(items, reportMode);
  rptText = [`*${title}* (${period})`, ...lines.map((l, n) => `${n + 1}. ${l}`)].join('\n');
  // Numbers are coloured on screen only; the Text/Share copy keeps plain text (rptText above).
  // Each list is coloured by what it holds: attack types, countries, institutions, groups.
  const catOf = l => /^(Types of attack|Most common types):/.test(l) ? 'kind'
    : /^Most affected countries:/.test(l) ? 'country'
    : /^Most targeted institutions:/.test(l) ? 'org'
    : /^Groups/.test(l) ? 'group' : null;
  const fmtLine = l => {
    // "Total incidents" and "Total attacks" numbers use the same colours as the boxes above.
    const tot = /^Total incidents/.test(l) ? 'tot-inc' : null;
    if (tot) { const j = l.indexOf(': '); return esc(l.slice(0, j + 2)) + `<span class="${tot}">${esc(l.slice(j + 2))}</span>`; }
    const c = catOf(l), i = l.indexOf(': ');
    // Each comma-separated item in a list line gets its own colour, cycling through 8 colours,
    // so neighbouring items never share one. Only colours change; the text is the same.
    if (c && i > 0) return esc(l.slice(0, i + 2)) + l.slice(i + 2).split(', ').map((it, k) => `<span class="rc${k % 8}">${esc(it)}</span>`).join(', ');
    return esc(l).replace(/\d+/g, '<span class="num">$&</span>');
  };
  const bodyLines = items.length ? lines.map(l => `<li>${fmtLine(l)}</li>`).join('') : '<li>No incidents in this period yet.</li>';
  document.querySelectorAll('#reportBar .rpt-sub').forEach(b => b.classList.toggle('on', b.dataset.m === reportMode));
  // Below the summary: the report itself, with the same share buttons as the card menu.
  // Image and Share appear only when the period holds up to 10 incidents (IMG_MAX in copy.js).
  rptItems = items;
  // Cards are shown one page at a time (same pager as the Daily view); the buttons below use all of them.
  const page = pageSlice(items, pageSize());
  rptMeta = {title: `${title.replace(' Summary', '')} Report`, sub: period, count: items.length};
  const acts = [['text', 'Text'], ['pdf', 'PDF'], ['doc', 'DOC']];
  if (items.length && items.length <= IMG_MAX) acts.push(['image', 'Image'], ['share', 'Share']);
  document.getElementById('reports').innerHTML = `
<section class="report rpt" id="rptBox">
<h3>${esc(title)} — ${esc(period)}</h3>
<ol>${bodyLines}</ol>
</section>
<div class="foot card-foot"><button class="rpt-text">Text</button><button class="rpt-share">Share</button></div>
<section class="report rpt" id="rptList">
<h3>${esc(title.replace(' Summary', ''))} report — ${esc(period)}</h3>
${items.length ? page.map(card).join('') : nothing()}
</section>
${pagerHtml(items.length, pageSize())}
${items.length ? `<div class="foot card-foot rpt-actions">${acts.map(([k, l]) => `<button class="rpt-act" data-fmt="${k}">${l}</button>`).join('')}</div>` : ''}`;
}
document.getElementById('reports').addEventListener('click', e => {
  const b = e.target.closest('.rpt-act');
  if (!b) return;
  runFmt(b.dataset.fmt, rptItems, b, rptMeta);
});
