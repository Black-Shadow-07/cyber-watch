// Predictive Analysis cards, drawn from data/predictions.json (also used inside Country Watch).
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

// Direction marks shown in the card badge.
const PR_ARROW = {rising: '▲', falling: '▼', steady: '►'};

// One section of predictions.json as cards. Colours differ per card so each warning stands out.
function predictBlockHtml(sec){
  if (!sec) return '<p class="pr-basis">Prediction is not available yet.</p>';
  let c = 0;
  const nc = v => numSpan(v, c++);
  const range = sec.months.length ? `${nc(sec.months[0])} to ${nc(sec.months[sec.months.length - 1])}` : 'no dated items yet';
  const basis = `Based on ${nc(sec.reports)} reports (${nc(sec.events)} separate events), ${range}. Compared: last <span class="pr-3">3</span> months with the <span class="pr-3">3</span> before.`;
  const conf = sec.confidence && sec.confidence !== 'None'
    ? `<span class="pr-conf pr-conf-${esc(sec.confidence.toLowerCase())}">Confidence: ${esc(sec.confidence)}</span>` : '';
  const max = Math.max(1, ...sec.monthly_events);
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const months = sec.months.length ? `<div class="pr-months" style="margin-bottom:20px">${sec.months.map((m, k) =>
    `<div style="height:${Math.round(sec.monthly_events[k] / max * 100)}%"><span>${nc(sec.monthly_events[k])}</span><small>${esc(MON[Number(m.slice(5)) - 1] || m.slice(5))}</small></div>`).join('')}</div>` : '';
  let body = '';
  if (sec.status !== 'ok' || !sec.trends || !sec.trends.length){
    body = months;
  } else {
    let k = 0;
    body = sec.trends.map(g => {
      const cards = g.rows.map(r => {
        const c = PR_COLOURS[(k++) % PR_COLOURS.length];
        const pct = r.change_pct === null ? 'new' : (r.change_pct > 0 ? '+' : '') + r.change_pct + '%';
        const w = Math.round(r.last_3_months / Math.max(1, ...g.rows.map(x => x.last_3_months)) * 100);
        return `<div class="pr-card" style="--c:${c}">
          <div class="pr-top"><span class="pr-name">${esc(r.name)}</span><span class="pr-badge pr-dir-${esc(r.direction)}"><b class="pr-word">${PR_ARROW[r.direction] || ''} ${PR_BADGE[r.direction]}</b> <span class="pr-pct">${esc(pct)}</span></span></div>
          <div class="pr-bar"><i style="width:${w}%"></i></div>
          <p class="pr-line"><b>${nc(r.last_3_months)}</b> events in the last <span class="pr-3">3</span> months (before: <b>${nc(r.previous_3_months)}</b>)</p>
          ${r.precaution ? `<p class="pr-act">Precaution: ${esc(r.precaution)}</p>` : ''}
        </div>`;
      }).join('');
      return `<h4 style="margin:12px 0 6px">${esc(g.group)}</h4>${cards || '<p class="pr-line">Nothing to show yet.</p>'}`;
    }).join('');
    body = months + body;
  }
  return `<div class="pr-sec"><p class="pr-basis">${conf}${basis}</p>${body}<p class="cw-note">${esc(sec.note)}</p></div>`;
}
