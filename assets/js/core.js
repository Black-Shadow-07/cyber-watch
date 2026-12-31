// Shared helpers: escaping, pager, dates, card layout and card text. Loaded first.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const PAGE = 8;
// Desktop shows 8 cards per page, phones 5. Arrows and numbered pages sit below the list.
function pageSize(){ return window.matchMedia('(max-width:620px)').matches ? 5 : PAGE; }
let curPage = 1;
let numBlock = 0; // which block of 5 page numbers is showing; moves with the arrows only
function pagerHtml(total, size){
  const pages = Math.ceil(total / size);
  if (pages <= 1) return '';
  curPage = Math.min(Math.max(1, curPage), pages);
  // ‹ and › go to the previous and next page; the numbers follow in blocks of 5.
  numBlock = Math.floor((curPage - 1) / 5);
  const from = numBlock * 5 + 1;
  const to = Math.min(pages, from + 4);
  let b = `<button class="pg-nav" data-dir="-1" aria-label="Previous page"${curPage <= 1 ? ' disabled' : ''}>&#8249;</button>`;
  for (let i = from; i <= to; i++) b += `<button class="pg${i === curPage ? ' on' : ''}" data-p="${i}">${i}</button>`;
  b += `<button class="pg-nav" data-dir="1" aria-label="Next page"${curPage >= pages ? ' disabled' : ''}>&#8250;</button>`;
  return `<div class="pager">${b}</div>`;
}
// Numbers in the site are coloured from this list in turn, so neighbouring numbers never share a colour.
const NUM_PAL = ['#ff7b7b', '#7bd4ff', '#ffd166', '#9ef01a', '#c77dff', '#ff9f1c', '#4cc9f0', '#f72585'];
function numSpan(v, c){ return `<span class="dc-num" style="color:${NUM_PAL[c % NUM_PAL.length]}">${v}</span>`; }
function colourNums(root){
  if (!root) return;
  root.querySelectorAll('.dc-num').forEach((el, i) => { el.style.color = NUM_PAL[i % NUM_PAL.length]; });
}
function pageSlice(items, size){
  const pages = Math.max(1, Math.ceil(items.length / size));
  if (curPage > pages) curPage = pages;
  const from = (curPage - 1) * size;
  return items.slice(from, from + size);
}

function hl(text, key, cls){
  const t = String(text ?? '');
  if (!key) return esc(t);
  const i = t.indexOf(key);
  if (i < 0) return esc(t);
  return esc(t.slice(0, i)) + `<span class="k ${cls}">${esc(key)}</span>` + esc(t.slice(i + key.length));
}
function statusClass(st){
  // Confirmed and Verified mean the same thing (checked by 2+ sources): both green.
  // Claimed (a group's claim, not checked) is amber. Reported (one source) and anything else is blue.
  const s = (st || '').split(' by ')[0];
  return {Confirmed:'verified', Verified:'verified', Claimed:'claimed', Reported:'reported'}[s] || 'reported';
}
// Plain dates like "03 Dec 2026" are Dhaka dates; parse as UTC midnight so the day does not shift.
function whenOf(i){
  // Backfilled news without a publish date is not placed in any week or month.
  if (i.backfill && !i.date) return 0;
  const d = String(i.date || '');
  const ms = /^\d{1,2} \w{3} \d{4}$/.test(d) ? Date.parse(d + ' UTC') : Date.parse(d);
  return ms || Date.parse(i.found_at) || 0;
}
// One formatter for every call: building a new one each time was slow in loops over thousands of cards.
const DHAKA_YMD = new Intl.DateTimeFormat('en-CA', {timeZone:'Asia/Dhaka', year:'numeric', month:'2-digit', day:'2-digit'});
function dhakaYMD(ms){ return DHAKA_YMD.format(new Date(ms)); }
function weekKey(ms){
  const [y, mo, d] = dhakaYMD(ms).split('-').map(Number);
  const dt = new Date(Date.UTC(y, mo - 1, d));
  // Week starts on Sunday (Bangladesh calendar): Sunday = day 0.
  dt.setUTCDate(dt.getUTCDate() - dt.getUTCDay());
  return dt.toISOString().slice(0, 10);
}
function monthKey(ms){ return dhakaYMD(ms).slice(0, 7); }

// "Last update" line: the last scheduled run saved in data/status.json, the same for every visitor.
let lastScheduledMs = 0;
function parseLastRun(s){
  const m = String(s || '').match(/(\d{1,2}) (\w{3}) (\d{4}), (\d{2}):(\d{2})/);
  return m ? Date.parse(`${m[1]} ${m[2]} ${m[3]} ${m[4]}:${m[5]}:00 GMT+0600`) : NaN;
}
function stampHtml(ms){
  const date = new Intl.DateTimeFormat('en-GB', {timeZone:'Asia/Dhaka', day:'2-digit', month:'short', year:'numeric'}).format(ms);
  const time = new Intl.DateTimeFormat('en-US', {timeZone:'Asia/Dhaka', hour:'numeric', minute:'2-digit', hour12:true}).format(ms);
  // Whole date in green, whole time in blue; "(Dhaka)" stays plain.
  return `<span class="sd">${esc(date)}</span>, <span class="st">${esc(time)}</span> <b>(Dhaka)</b>`;
}
function updateLine(){
  const ms = lastScheduledMs || 0;
  document.getElementById('status').innerHTML = ms ? '<b>Last update:</b> ' + stampHtml(ms) : '';
}
// Several coloured groups in one text: [[keys, cls], ...]. The first group that lists a word wins.
function markMulti(text, groups){
  const t = String(text ?? '');
  const map = new Map();
  groups.forEach(([keys, cls]) => keys.filter(Boolean).forEach(k => { const lk = k.toLowerCase(); if (!map.has(lk)) map.set(lk, cls); }));
  const list = [...map.keys()].sort((a, b) => b.length - a.length);
  if (!list.length) return esc(t);
  const re = new RegExp('(?<![A-Za-z0-9])(?:' + list.map(k => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|') + ')(?![A-Za-z0-9])', 'gi');
  let out = '', last = 0, m;
  while ((m = re.exec(t))) {
    out += esc(t.slice(last, m.index)) + `<span class="k ${map.get(m[0].toLowerCase())}">${esc(m[0])}</span>`;
    last = m.index + m[0].length;
  }
  return out + esc(t.slice(last));
}
// Numbers of a new card (data v2) get one colour each, in turn. Older cards have no list, so nothing changes for them.
function numGroups(i){
  return (Array.isArray(i.numbers) ? i.numbers : []).map((n, k) => [[n], `k-num${k % NUM_PAL.length}`]);
}
// A real name for lists and counts: guesses ("Suspected: financial institution", "Unknown (...)") are not names, and the
// sector tag after a name ("Krishi Bank (state-owned bank)") is left out so one organisation is counted once.
const knownName = s => /^\s*(?:suspected|unknown|not confirmed)/i.test(s || '') ? '' : String(s || '').replace(/\s*\([^)]*\)\s*$/, '').trim();
// The same for attackers. Older cards can hold a company here ("Woolworths Group", "IT team"): only known groups may end so.
const knownGroup = g => /\b(?:group|team)$/i.test(g || '') && !/lazarus|sector16|azur|silent crow|equation|n0n/i.test(g) ? '' : knownName(g);
// The AI judged the country from hints; the news itself does not name it.
const likely = i => i.country && i.country_likely ? ' (likely)' : '';
const NC = '<span class="nc">Not confirmed</span>';
// Up to 3 source links per incident, one per line. Older items have a single "source".
function srcList(i){
  const list = Array.isArray(i.sources) && i.sources.length ? i.sources : (i.source ? [i.source] : []);
  return list.filter(u => /^https?:\/\//.test(u || '')).slice(0, 3);  // only web links are shown
}
// Stable key of a card: its first link (or title). Positions in the list change when new data arrives.
const keyOfCard = i => (i.source || '') + '|' + (i.title || '');
// News ticked with "Select", by key. Kept here and not in the page, so a choice stays on another page and after new data.
const picked = new Map();
// The Select box of one news. inline: a small one inside a table row or a list line.
function selRow(i, inline){
  const key = keyOfCard(i), on = picked.has(key);
  return `<label class="sel-row${inline ? ' sel-in' : ''}" data-html2canvas-ignore="true"><input type="checkbox" class="sel-cb" data-sel="${esc(key)}"${on ? ' checked' : ''}><span class="sel-box"></span><span class="sel-label">${on ? 'Selected' : 'Select'}</span></label>`;
}
function card(i){
  return `<div class="cell${picked.has(keyOfCard(i)) ? ' selected' : ''}">` + cardInner(i) + selRow(i) + cardTools(i) + `</div>`;
}
// When: the kind of news, the day of the attack, the day it was published and the time we collected it. They are never mixed up.
const NEWS_TYPES = { New: 'New attack', Update: 'Update', Old: 'Old news', Other: 'General news' };
function whenOfNews(i){
  const m = /^(\d{2} \w{3} \d{4}), (\d{2}:\d{2})/.exec(i.found_at || ''), day = m ? Date.parse(m[1] + ' UTC') : 0;   // found_iso of late news holds its publish time
  const late = day && i.date ? (day - whenOf(i)) / 86400000 : 0;
  const type = isUpdate(i) || i.update ? 'Update' : isNoAttack(i) ? 'Other' : late >= 7 && !i.backfill ? 'Old' : 'New';
  return { type, name: NEWS_TYPES[type],
    attack: i.attack_date || (i.first_reported && i.last_date !== i.first_reported ? `Not stated (first reported ${i.first_reported})` : 'Not stated'),
    published: i.date ? i.date + (i.last_date && i.last_date !== i.date ? ` (latest news ${i.last_date})` : '') : 'Not confirmed',
    collected: m ? `${m[1]}, ${fmtDhakaClock(Date.parse(`${new Date(day).toISOString().slice(0, 10)}T${m[2]}:00+06:00`))}` + (i.backfill ? ' (backfill)' : '') : i.found_at || '' };
}
const typeTag = w => `<span class="ntype nt-${w.type.toLowerCase()}">${w.name}</span>`;
function cardInner(i){
  const w = whenOfNews(i);
  return `
<section class="report">
<div class="report-head"><span><b class="brand-word">Cyber Watch</b> — ${esc(i.date || i.found_at)}</span><span class="tag ${statusClass(i.status)}">${esc(i.status || 'Reported')}</span></div>
<table>
<tr><th>Type</th><td>${typeTag(w)}</td></tr>
<tr><th>Attack date</th><td>${esc(w.attack)}</td></tr>
<tr><th>Published</th><td>${esc(w.published)}</td></tr>
${w.collected ? `<tr><th>Collected</th><td>${esc(w.collected)}</td></tr>` : ''}
<tr><th>Headline</th><td>${markMulti(i.title, [[COUNTRY_WORDS, 'k-country'], [[i.target_key, i.target], 'k-target'], [[i.group_key, i.group], 'k-actor'], [[i.impact_key, ...IMPACT_HINTS], 'k-impact'], ...numGroups(i)])}</td></tr>
<tr><th>Country</th><td>${hl(i.country, i.country, 'k-country') || NC}${likely(i)}</td></tr>
<tr><th>Target</th><td>${hl(i.target, i.target_key, 'k-target') || NC}</td></tr>
<tr><th>Hacked by</th><td>${hl(i.group, i.group_key, 'k-actor') || NC}</td></tr>
${i.attacker ? `<tr><th>Attacker (claimed)</th><td><span class="k k-actor">${esc(i.attacker)}</span></td></tr>` : ''}
<tr><th>Loss / impact</th><td>${markMulti(i.impact, [[COUNTRY_WORDS, 'k-country'], [[i.target_key, i.target], 'k-target'], [[i.group_key, i.group], 'k-actor'], [[i.impact_key, ...IMPACT_HINTS], 'k-impact'], ...numGroups(i)]) || NC}</td></tr>
<tr><th>Source</th><td>${srcList(i).length ? srcList(i).map((u, k) => `<div style="margin:0 0 10px">${k + 1}. <a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(srcLabel(u, i))}</a></div>`).join('') : '—'}</td></tr>
</table>
</section>`;
}
// Short label for a source link; the full address stays in the href.
function srcLabel(u, i){
  const name = i && i.source_names && i.source_names[u];
  if (name) return name;
  try {
    const h = new URL(u).hostname.replace(/^www\./, '');
    return h === 'news.google.com' ? 'Google News' : h;
  } catch (e) { return u; }
}
function textOf(i){
  const w = whenOfNews(i);
  return [
    `*Cyber Watch*`,
    `*Type:* ${w.name}`,
    `*Attack date:* ${w.attack}`,
    `*Published:* ${w.published}`,
    ...(w.collected ? [`*Collected:* ${w.collected}`] : []),
    `*Headline:* ${i.title || '—'}`,
    `*Country:* ${i.country || '—'}${likely(i)}`,
    `*Target:* ${i.target || '—'}`,
    `*Hacked by:* ${i.group || '—'}`,
    ...(i.attacker ? [`*Attacker (claimed):* ${i.attacker}`] : []),
    `*Loss / impact:* ${i.impact || '—'}`,
    `*Status:* ${i.status || 'Reported'}`,
    `*Source:*\n${srcList(i).join('\n') || '—'}`
  ].join('\n');
}

let all = [];      // every news card, as collected (bell, alarms, Show all)
let attacks = [];  // one card per attack, the one with the latest news first (reports, counts)
let newsList = []; // the same and the updates (lists)
let advisories = []; // warnings from authorities (FBI, CISA, NCSC, CERT-In, BGD e-GOV CIRT, ...); never counted as incidents
let view = 'daily';      // daily | weekly | monthly | all | report | country | predict
let dailyMode = 'latest'; // latest | live  (Daily only)

// Period text for the stats box: "01 Dec 2026 – 07 Dec 2026"
function fmtYMD(ymd){
  return new Date(Date.parse(ymd + 'T00:00:00Z')).toLocaleDateString('en-GB', {day:'2-digit', month:'short', year:'numeric', timeZone:'UTC'});
}
function ymdAdd(ymd, n){
  const d = new Date(Date.parse(ymd + 'T00:00:00Z'));
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}
function monthEnd(firstYmd){
  const d = new Date(Date.parse(firstYmd + 'T00:00:00Z'));
  d.setUTCMonth(d.getUTCMonth() + 1);
  d.setUTCDate(0);
  return d.toISOString().slice(0, 10);
}
function periodOfItems(items){
  const days = items.map(i => whenOf(i)).filter(Boolean).map(dhakaYMD).sort();
  if (!days.length) return '—';
  return `${fmtYMD(days[0])} – ${fmtYMD(days[days.length - 1])}`;
}
function statsFor(items, period){
  items = items.filter(i => !i.update);   // updates are in the list, but are no attacks of this time
  document.getElementById('sTotal').textContent = items.length;
  document.getElementById('sTotalName').textContent = view === 'all' ? 'Total news' : 'Total incidents';
  document.getElementById('sAttacks').textContent = items.filter(i => statusClass(i.status) === 'verified').length;
  document.getElementById('sTotal').style.color = NUM_PAL[1];
  document.getElementById('sAttacks').style.color = NUM_PAL[2];
  // The time range shows on the line above the boxes.
  // Month names and the dash get their own colours.
  const styled = esc(period || '').replace(/([A-Za-z]{3})/g, '<span class="pm">$1</span>').replace('–', '<span class="pd">–</span>');
  document.getElementById('statsLabel').innerHTML = items.length ? styled : '';
}
function nothing(){ return `<div class="nothing">Nothing found</div>`; }

// Each Daily card gets its own Copy text / Copy as image buttons.
let dailyItems = [];

// Daily → Latest: news in table cards, LATEST_PER_CARD rows each, LATEST_CARDS cards per page.
// Only the Latest button uses this layout; every other view keeps the one-news cards above.
const LATEST_PER_CARD = 4;
const LATEST_CARDS = 4;
const LATEST_IMPACT_MAX = 340;  // characters of the impact shown in a table row
// The impact text can end with "Way in: <flaw>"; the table shows that part under Hacked by.
function splitImpact(impact){
  const m = /\s*Way in:\s*(.+)$/.exec(impact || '');
  return m ? [impact.slice(0, m.index).trim(), m[1].replace(/\.$/, '')] : [impact || '', ''];
}
function latestRow(i, n){
  const [full, way] = splitImpact(i.impact);
  // Keep the table short; Copy text still gives the whole impact.
  const loss = full.length > LATEST_IMPACT_MAX ? full.slice(0, LATEST_IMPACT_MAX).replace(/\s+\S*$/, '') + '…' : full;
  const marks = [[COUNTRY_WORDS, 'k-country'], [[i.target_key, i.target], 'k-target'], [[i.group_key, i.group], 'k-actor'], [[i.impact_key, ...IMPACT_HINTS], 'k-impact'], ...numGroups(i)];
  const w = whenOfNews(i), line = (name, v) => v ? `<span class="lt-col">${name} ${esc(v)}</span>` : '';
  const links = srcList(i).map(u => `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(srcLabel(u, i))}</a>`).join('');
  return `<tr>
<td class="lt-num" data-label="#">${n}</td>
<td data-label="Date">${typeTag(w)}<span class="lt-col">Published</span>${esc(w.published)}${line('Attack:', i.attack_date || i.first_reported && i.last_date !== i.first_reported ? w.attack : '')}${line('Collected', w.collected)}</td>
<td class="lt-head" data-label="Headline">${markMulti(i.title, marks)}${selRow(i, true)}${cardTools(i)}</td>
<td data-label="Country">${hl(i.country, i.country, 'k-country') || NC}${likely(i)}</td>
<td data-label="Target">${hl(i.target, i.target_key, 'k-target') || NC}</td>
<td data-label="Hacked by">${hl(i.group, i.group_key, 'k-actor') || '<span class="nc">Unknown</span>'}${i.attacker ? `<span class="lt-how">Attacker (claimed): ${esc(i.attacker)}</span>` : ''}${way ? `<span class="lt-how">Way in: ${esc(way)}</span>` : ''}</td>
<td data-label="Loss / impact">${markMulti(loss, marks) || NC}</td>
<td class="lt-src" data-label="Status & source"><span class="tag ${statusClass(i.status)}">${esc(i.status || 'Reported')}</span>${links || '—'}</td>
</tr>`;
}
function latestCard(items, firstNo, idx){
  const day = items[0] ? (items[0].date || '') : '';
  const range = items.length > 1 ? `${firstNo}–${firstNo + items.length - 1}` : `${firstNo}`;
  return `<div class="cell"><section class="report">
<div class="report-head"><span><b class="brand-word">Cyber Watch</b> — ${esc(day)} · Latest incidents ${range}</span><span>${items.length} incident${items.length > 1 ? 's' : ''}</span></div>
<table class="ltable"><colgroup><col style="width:3%"><col style="width:9%"><col style="width:20%"><col style="width:8%"><col style="width:12%"><col style="width:12%"><col style="width:24%"><col style="width:12%"></colgroup>
<tr class="lt-hd"><th>#</th><th>Date</th><th>Headline</th><th>Country</th><th>Target</th><th>Hacked by</th><th>Loss / impact</th><th>Status &amp; source</th></tr>
${items.map((i, k) => latestRow(i, firstNo + k)).join('')}
</table></section><div class="foot card-foot"><button class="cpt" data-idx="${idx}">Copy text</button><button class="cpi" data-idx="${idx}">Copy as image</button><button class="shr" data-idx="${idx}">Share</button></div></div>`;
}
// Copy text of a table card: every news in it, one block each.
function textOfGroup(items){
  return items.map(i => textOf(i)).join('\n\n');
}
function cardWithCopy(i, idx){
  return `<div class="cell${picked.has(keyOfCard(i)) ? ' selected' : ''}">` + cardInner(i) + selRow(i) + cardTools(i) + `<div class="foot card-foot"><button class="cpt" data-idx="${idx}">Copy text</button><button class="cpi" data-idx="${idx}">Copy as image</button><button class="shr" data-idx="${idx}">Share</button></div></div>`;
}
