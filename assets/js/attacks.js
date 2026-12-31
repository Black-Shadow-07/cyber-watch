// One attack, many reports: every page counts an attack once. The collector marks the cards (scripts/cyberwatch/attacks.py):
// "attack" is the same on all reports of one attack. "kind" is "new", "update" (what came after an attack: services back,
// a refund, an arrest, a court case) or "talk" (no attack of its own). Only "new" counts and rings.
// Used by the site (index.html) and by the Live Monitor.
const attackId = i => i.attack || i.event || (i.source || '') + '|' + (i.title || '');
const isNoAttack = i => i.kind ? i.kind === 'talk' : !!i.talk || /^No (?:(?:single|specific|actual|new|cyber)[ -])*(?:cyber[ -]?)?(?:attack|incident|breach) (?:is|was) (?:reported|described|stated)/i.test(i.impact || '');
const isUpdate = i => i.kind === 'update';
const isNewAttack = i => !isNoAttack(i) && !isUpdate(i);

function mostNamed(list){
  const n = new Map();
  list.filter(Boolean).forEach(x => n.set(x, (n.get(x) || 0) + 1));
  return [...n].sort((a, b) => b[1] - a[1]).map(x => x[0])[0] || '';
}
const isGuess = s => !s || /^\s*(?:suspected|unknown|not confirmed)/i.test(s);

// One card per attack: the best reported one, with the first date, the sources of all reports and the names any of them gives.
// update: true when only later news was collected, not the attack itself. Such a card is listed but never counted.
// timeOf(card) gives its time in milliseconds. Every result also has: cards (all reports, newest first), first, lastTime.
function attackCards(cards, timeOf, countryOf = i => i.country){
  const groups = new Map();
  cards.forEach(i => { const id = attackId(i); if (groups.has(id)) groups.get(id).push(i); else groups.set(id, [i]); });
  const out = [];
  groups.forEach(all => {
    const real = all.filter(i => !isNoAttack(i)).sort((a, b) => timeOf(b) - timeOf(a));
    if (!real.length) return;
    const fresh = real.filter(isNewAttack), base = fresh.length ? fresh : real, update = !fresh.length;
    const first = base[base.length - 1], lastTime = timeOf(real[0]);
    if (all.length === 1) { out.push({...first, cards: all, first, lastTime, update, country: countryOf(first)}); return; }
    const best = base.reduce((a, b) => (b.source_count || 1) > (a.source_count || 1) ? b : a);
    const outlets = new Set(all.flatMap(i => i.publishers || []).filter(p => p !== 'x.com'));   // a post on X confirms nothing
    const count = Math.max(outlets.size, best.source_count || 1);
    const names = Object.assign({}, ...all.map(i => i.source_names || {}));
    const links = [...new Set([best, ...real].flatMap(i => Array.isArray(i.sources) && i.sources.length ? i.sources : [i.source]))].filter(Boolean);
    const told = new Set(), sources = links.filter(u => { const n = names[u] || u; return !told.has(n) && told.add(n); });
    const named = key => isGuess(best[key]) ? real.find(i => !isGuess(i[key])) || best : best;
    const target = named('target'), group = named('group'), dated = [...base].reverse().find(i => i.attack_date) || {};
    out.push({...best, update, attack_date: dated.attack_date, first_reported: first.date, cards: [...all].sort((a, b) => timeOf(b) - timeOf(a)), first, lastTime,
      date: first.date, found_at: first.found_at, found_iso: first.found_iso, last_date: real[0].date,
      country: mostNamed(all.map(countryOf)), target: target.target, target_key: target.target_key, group: group.group, group_key: group.group_key,
      source_count: count, sources, source_names: names,
      status: count >= 2 && !/^(Claimed|Verified)$/.test(best.status || '') ? `Confirmed by ${count} sources` : best.status});
  });
  return out;
}
// Does an attack belong to a time? By its first report; in Bangladesh by any report of an attack, so a new victim of the same wave is never missed; an update does not count.
const inTime = (i, test) => test(i) || i.country === 'Bangladesh' && (i.cards || []).some(c => isNewAttack(c) && test(c));
