// Country Watch: Bangladesh, India and Myanmar analysis with copy and share.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

// Same periods as the rest of the site: publish date, week from Sunday, calendar month.
// Each country's prediction heading has its own colour.
const PRED_COLOR = { bd: '#7fd1ff', in: '#ffc857', mm: '#9ee6a0' };
function cwAgeDays(i){ const t = i.lastTime || whenOf(i); return t ? (Date.now() - t) / 86400000 : 9999; }
const cwThisWeek = i => inTime(i, c => whenOf(c) && weekKey(whenOf(c)) === weekKey(Date.now()));
const cwThisMonth = i => inTime(i, c => whenOf(c) && monthKey(whenOf(c)) === monthKey(Date.now()));
const cwTally = arr => dshTally(arr);
function cwTargetType(t){
  const s = (t || '').toLowerCase();
  if (/ministry|department|army|navy|police|parliament|senate|government|agency|authority|defen/.test(s)) return 'Government';
  if (/hospital|health|clinic|medical/.test(s)) return 'Hospital';
  if (/bank|finance|payment|insurance|fund/.test(s)) return 'Finance';
  if (/university|school|college/.test(s)) return 'Education';
  return 'Business';
}
function cwPlace(name, i){
  const text = (i.title || '') + ' ' + (i.impact || '');
  return (CW_CITIES[name] || []).find(c => new RegExp('\\b' + c + '\\b', 'i').test(text)) || '';
}
// What the target types are counted from: every loaded incident of the country, and since when.
function cwSpan(list){
  const first = Math.min(...list.map(whenOf).filter(Boolean));
  return `all ${list.length} incidents` + (isFinite(first) ? ` since ${fmtYMD(dhakaYMD(first))}` : '');
}
// Plain text of one country's report, used by Copy text and Share.
function cwText(key){
  const name = CW_COUNTRIES[key];
  const list = attacks.filter(i => i.country === name);
  const week = list.filter(cwThisWeek).length;
  const month = list.filter(cwThisMonth).length;
  const groups = cwTally(list.map(i => knownGroup(i.group))).slice(0, 3).map(g => `${g[0]} (${g[1]})`).join(', ') || 'Not confirmed';
  const types = cwTally(list.filter(i => i.target).map(i => cwTargetType(i.target))).map(t => `${t[0]} (${t[1]}) - ${CW_MOTIVE[t[0]]}`).concat(list.some(i => !i.target) ? [`Not stated (${list.filter(i => !i.target).length})`] : []).join('; ') || 'Not confirmed';
  const rows = list.slice().sort((a, b) => cwAgeDays(a) - cwAgeDays(b)).slice(0, 20).map(i => {
    const parts = [i.date || (i.found_iso || '').slice(0, 10), i.target ? `${i.target} (${cwTargetType(i.target)})` : 'Target: Not confirmed'];
    const place = cwPlace(name, i);
    if (place) parts.push(`Place: ${place}`);
    if (i.group) parts.push(i.group);
    parts.push((i.impact || '').slice(0, 140));
    return '- ' + parts.join(' | ');
  });
  return ['Cyber Watch - ' + name, 'Attacks this week: ' + week, 'Attacks this month: ' + month, 'Attacker groups: ' + groups, (list.length ? `Target types (${cwSpan(list)}): ` : 'Target types: ') + types, '', 'Recent Incidents (latest 20):', ...(rows.length ? rows : ['No attacks yet.']), '', 'Note: this is based only on past trends, not a certain forecast.'].join('\n');
}
document.getElementById('reports').addEventListener('click', async e => {
  const t = e.target.closest('.cw-cpt, .cw-shr');
  if (!t) return;
  const text = cwText(t.dataset.cw);
  if (t.classList.contains('cw-cpt')) {
    try { await navigator.clipboard.writeText(text); t.textContent = 'Copied ✓'; }
    catch (err) { t.textContent = 'Copy failed'; }
    return;
  }
  try {
    if (navigator.share) { await navigator.share({ title: 'Cyber Watch', text }); t.textContent = 'Shared ✓'; return; }
    await navigator.clipboard.writeText(text); t.textContent = 'Copied ✓';
  } catch (err) { if (err && err.name === 'AbortError') { t.textContent = 'Share'; return; } t.textContent = 'Share failed'; }
});
function countryWatchHtml(key){
  const name = CW_COUNTRIES[key];
  const list = attacks.filter(i => i.country === name);
  const week = list.filter(cwThisWeek).length;
  const month = list.filter(cwThisMonth).length;
  const groups = cwTally(list.map(i => knownGroup(i.group)));
  const typed = list.filter(i => i.target);
  const types = cwTally(typed.map(i => cwTargetType(i.target)));
  const sorted = list.slice().sort((a, b) => cwAgeDays(a) - cwAgeDays(b));
  const size = pageSize();
  const rows = pageSlice(sorted, size).map(i => {
    const d = i.date || (i.found_iso || '').slice(0, 10);
    const place = cwPlace(name, i);
    // Each part of the line has its own colour; neighbouring parts never share one.
    const target = i.target
      ? `<span class="rc1">${esc(i.target)}</span> (<span class="rc2">${esc(cwTargetType(i.target))}</span>)`
      : `Target: <span class="rc1">Not confirmed</span>`;
    const group = i.group ? ` · <span class="rc4">${esc(i.group)}</span>` : '';
    const where = place ? ` · Place: <span class="rc3">${esc(place)}</span>` : '';
    const href = /^https?:\/\//.test(i.source || '') ? i.source : '';
    const headline = href
      ? `<a href="${esc(href)}" target="_blank" rel="noopener" style="color:inherit">${esc(i.title || 'Untitled')}</a>`
      : esc(i.title || 'Untitled');
    return `<li><span class="rc0">${esc(d)}</span> · ${headline} · ${target}${where}${group}${selRow(i, true)}</li>`;
  });
  const analysis = `
    <ul>
      <li>Attacks this week: <b class="cw-n1">${week}</b></li>
      <li>Attacks this month: <b class="cw-n2">${month}</b></li>
      <li>Attacker groups: ${groups.length ? groups.slice(0, 3).map((g, k) => '<span class="rc' + (k % 8) + '">' + esc(g[0]) + ' (' + g[1] + ')</span>').join(', ') : 'Not confirmed'}</li>
      <li>Target types${list.length ? ` (${esc(cwSpan(list))})` : ''}: ${list.length ? types.map((t, k) => '<span class="rc' + (k % 8) + '">' + esc(t[0]) + ' (' + t[1] + ')</span> — <span class="rc' + ((k + 4) % 8) + '">' + CW_MOTIVE[t[0]] + '</span>').concat(list.length > typed.length ? [`Not stated (${list.length - typed.length})`] : []).join('; ') : 'Not confirmed'}</li>
    </ul>
    <h4>Recent Incidents (${numSpan(sorted.length, 0)})</h4>
    <ul>${rows.length ? rows.join('') : '<li>No attacks yet.</li>'}</ul>${pagerHtml(sorted.length, size)}`;
  const recent = cwTally(typed.filter(i => cwAgeDays(i) <= 30).map(i => cwTargetType(i.target)));
  const before = cwTally(typed.filter(i => cwAgeDays(i) > 30 && cwAgeDays(i) <= 60).map(i => cwTargetType(i.target)));
  const prevMap = Object.fromEntries(before);
  let prediction;
  const psec = predictions && predictions.sections && predictions.sections[key === 'bd' ? 'bangladesh' : key === 'in' ? 'india' : 'myanmar'];
  if (psec) {
    prediction = predictBlockHtml(psec);
  } else if (list.length < 5) {
    prediction = '<ul><li>Not enough data yet to show a trend. This section fills in as more incidents are collected.</li></ul>';
  } else {
    const rising = recent.filter(([t, n]) => n >= 2 && n > (prevMap[t] || 0)).map(([t, n], k) => `<span class="rc${k % 8}">${esc(t)} (${n} in last 30 days)</span>`);
    prediction = `<ul>${rising.length ? '<li>Sectors with rising attacks: ' + rising.join(', ') + '</li>' : '<li>No sector shows a clear rise yet.</li>'}</ul>`;
  }
  return `<div class="cw-box">
    <h3><span class="k-country">${esc(name)}</span></h3>
    <div class="cw-part"><h4>Analysis</h4>${analysis}</div>
    <div class="cw-part"><h4 class="cw-pred" style="color:${PRED_COLOR[key] || '#c9a7ff'}">Prediction for ${esc(name)}</h4>${prediction}${psec ? '' : '<p class="cw-note">This is based only on past trends. It is not a certain forecast.</p>'}</div>
    <div class="foot card-foot"><button class="cpt cw-cpt" data-cw="${key}">Copy text</button><button class="shr cw-shr" data-cw="${key}">Share</button></div>
  </div>`;
}
