// Under every card: "Same attack" (its other reports) and Edit (local admin site only).
// Which reports belong together is written by the collector (see attacks.js). Copied images leave this line out.
let events = new Map(), canEdit = false, cardEdits = {};

function eventLabel(i){
  const g = events.get(attackId(i));
  if (!g || g.length < 2) return '';
  const a = fmtYMD(dhakaYMD(whenOf(g[g.length - 1]))).slice(0, 6), b = fmtYMD(dhakaYMD(whenOf(g[0]))).slice(0, 6);
  return `Same attack: ${g.length} reports, ${a === b ? a : a + ' – ' + b}`;
}
function cardTools(i){
  const label = eventLabel(i), key = esc(keyOfCard(i));
  if (!label && !canEdit) return '';
  return `<div class="card-tools" data-html2canvas-ignore="true">${label ? `<button type="button" class="ev-btn" data-ev="${esc(attackId(i))}">${label} ›</button>` : ''}${canEdit ? `<button type="button" class="ed-btn" data-ed="${key}">Edit</button>` : ''}</div>`;
}

(function () {
  function applyEdits(){
    all.forEach(i => {
      const e = cardEdits[keyOfCard(i)];
      if (!e) return;
      Object.assign(i, e.fields, {edited: true});
      if ('target' in e.fields) i.target_key = e.fields.target;
      if ('group' in e.fields) i.group_key = e.fields.group;
      if ('impact' in e.fields) i.impact_key = '';
      if ('country' in e.fields) delete i.country_likely;
    });
  }
  function groupEvents(){
    events = new Map();
    all.forEach(i => { const id = attackId(i); if (events.has(id)) events.get(id).push(i); else events.set(id, [i]); });
    newsList = attackCards(all, whenOf).sort((a, b) => b.lastTime - a.lastTime || foundMs(b.cards[0]) - foundMs(a.cards[0]));
    attacks = newsList.filter(i => !i.update);
  }
  const oldLoad = window.load;
  window.load = async function () {
    // The public site and the no-login site have no such address: no Edit button there.
    const r = /\.github\.io$/.test(location.hostname) ? null : await fetch('/api/card-edits', {cache: 'no-store', redirect: 'manual'}).then(x => x.ok ? x.json() : null).catch(() => null);
    canEdit = !!(r && r.edits); cardEdits = canEdit ? r.edits : {};
    await oldLoad.apply(this, arguments);
    applyEdits(); groupEvents();
  };

  const box = document.createElement('dialog');
  box.className = 'ct-box';
  document.body.appendChild(box);
  box.addEventListener('click', e => { if (e.target === box || e.target.closest('[data-close]')) box.close(); });
  box.addEventListener('close', () => box.replaceChildren());

  function showEvent(id){
    const g = events.get(id) || [];
    const name = g.slice().sort((a, b) => (b.source_count || 1) - (a.source_count || 1))[0];
    if (!name) return;
    box.innerHTML = `<div class="ct-head"><h3>${esc(name.title)}</h3><button type="button" class="ct-x" data-close aria-label="Close">×</button></div>
      <p class="ct-sub">1 attack · ${g.length} reports · newest first. Grouped by fixed rules, so a report may be placed wrongly.</p>
      <ol class="ct-list">${g.map(i => { const u = srcList(i)[0]; return `<li><span class="ct-date">${esc(i.date || 'Date not confirmed')}</span> ${u ? `<a href="${esc(u)}" target="_blank" rel="noopener noreferrer">${esc(i.title)}</a>` : esc(i.title)}</li>`; }).join('')}</ol>`;
    box.showModal(); box.scrollTop = 0;
  }

  const FIELDS = [['country', 'Country', 60], ['target', 'Target', 160], ['group', 'Hacked by', 120], ['attacker', 'Attacker (claimed)', 160], ['impact', 'Loss / impact', 600]];
  function showEdit(key){
    const i = all.find(x => keyOfCard(x) === key);
    if (!i) return;
    const now = /^(Claimed|Verified)$/.test(i.status || '') ? i.status : '';
    box.innerHTML = `<form><div class="ct-head"><h3>Edit card</h3><button type="button" class="ct-x" data-close aria-label="Close">×</button></div>
      <p class="ct-sub">${esc(i.title)}</p>
      ${FIELDS.map(([n, l, m]) => `<label>${l}${n === 'impact' ? `<textarea name="${n}" rows="4" maxlength="${m}">${esc(i[n] || '')}</textarea>` : `<input name="${n}" maxlength="${m}" value="${esc(i[n] || '')}">`}</label>`).join('')}
      <label>Status<select name="status"><option value="">${now ? 'Keep: ' + esc(now) : 'Keep: ' + esc(i.status || 'Reported')}</option><option>Reported</option><option>Claimed</option><option>Verified</option></select></label>
      <p class="ct-msg" role="status"></p>
      <div class="ct-acts"><button type="button" data-close>Cancel</button><button type="submit" class="go">Save</button></div></form>`;
    box.querySelector('form').addEventListener('submit', async e => {
      e.preventDefault();
      const f = e.target, msg = f.querySelector('.ct-msg'), fields = {};
      FIELDS.forEach(([n]) => { const v = f.elements[n].value.trim(); if (v !== (i[n] || '').trim()) fields[n] = v; });
      if (f.elements.status.value) fields.status = f.elements.status.value;
      if (!Object.keys(fields).length) { msg.textContent = 'Nothing was changed.'; return; }
      const go = f.querySelector('.go'); go.disabled = true; msg.textContent = 'Saving…';
      try {
        const r = await fetch('/api/card-edits', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({key, fields})});
        const d = await r.json();
        if (!r.ok) throw new Error(d.error || 'The change could not be saved.');
        cardEdits = d.edits; applyEdits(); groupEvents(); box.close();
        const y = scrollY; render(); scrollTo(0, y);
      } catch (err) { msg.textContent = err.message; go.disabled = false; }
    });
    box.showModal();
  }
  document.addEventListener('click', e => {
    const ev = e.target.closest('.ev-btn'), ed = e.target.closest('.ed-btn');
    if (ev) showEvent(ev.dataset.ev); else if (ed) showEdit(ed.dataset.ed);
  });
})();
