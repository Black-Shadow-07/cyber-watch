// Report view: Weekly and Monthly summaries and the Warnings list.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

// ---------- Report (Weekly Summary / Monthly Summary) ----------
let reportMode = 'weekly';   // weekly | monthly
let rptText = '';            // plain text of the report currently on screen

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
  const groups = topN(items.map(i => i.group).filter(g => g && !/^not confirmed$/i.test(g)), 5);
  const top = kinds.length ? kinds[0] : null;
  if (mode === 'weekly'){
    return [
      `Total incidents this week: ${total}`,
      `Types of attack: ${listOf(kinds)}`,
      `Groups active: ${listOf(groups)}`,
      top ? `Overall: this week ${total} incidents were reported. Most were ${top[0].toLowerCase()} (${top[1]} of ${total}).` : 'Overall: no incidents this week yet.'
    ];
  }
  const targets = topN(items.map(i => cleanTarget(i.target)).filter(t => GOV_TARGET.test(t)), 5);
  const countries = topN(items.map(i => i.country), 5);
  return [
    `Total incidents this month: ${total}`,
    `Most common types: ${listOf(kinds)}`,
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
function renderWarnings(){
  reportBarOn('warnings');
  document.getElementById('stats').classList.add('hidden');
  document.getElementById('statsLabel').classList.add('hidden');
  const bd = advisories.filter(a => a.bangladesh);
  const rest = advisories.filter(a => !a.bangladesh);
  rptText = ['*Cyber Watch — Warnings*', ...advisories.map(a => `- ${a.date} | ${a.issuer} | ${a.title}${a.source ? ' | ' + a.source : ''}`)].join('\n');
  document.getElementById('reports').innerHTML = `
<section class="report rpt" id="rptBox">
<h3>Warnings and advisories</h3>
<p class="dsh-note" style="margin:0 0 10px">Warnings from authorities such as FBI, CISA, NCSC, CERT-In and BGD e-GOV CIRT. They are not counted as incidents.</p>
<h4 class="cw-h">Bangladesh</h4>
<ol>${bd.length ? bd.map(advLine).join('') : '<li>No warning for Bangladesh yet.</li>'}</ol>
<h4 class="cw-h">All countries (${rest.length})</h4>
<ol>${rest.length ? rest.slice(0, 60).map(advLine).join('') : '<li>No warnings yet.</li>'}</ol>
</section>
<div class="foot card-foot"><button class="rpt-text">Text</button></div>`;
}

function renderReport(){
  if (reportMode === 'dashboard') { renderDashboard(); return; }
  if (reportMode === 'warnings') { renderWarnings(); return; }
  const now = Date.now();
  const today = dhakaYMD(now);
  let items, period, title;
  if (reportMode === 'weekly'){
    const wk = weekKey(now);
    items = all.filter(i => whenOf(i) && weekKey(whenOf(i)) === wk);
    period = `${fmtYMD(wk)} – ${fmtYMD(today)}`;
    title = 'Weekly Summary';
  } else {
    const mk = monthKey(now);
    items = all.filter(i => whenOf(i) && monthKey(whenOf(i)) === mk);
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
  document.getElementById('reports').innerHTML = `
<section class="report rpt" id="rptBox">
<h3>${esc(title)} — ${esc(period)}</h3>
<ol>${bodyLines}</ol>
</section>
<div class="foot card-foot"><button class="rpt-text">Text</button><button class="rpt-share">Share</button></div>`;
}
