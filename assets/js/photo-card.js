// The picture made by "Copy as image" and Share under Daily > Latest: a photo card for Messenger, email,
// WhatsApp and Facebook. It has its own layout (one block per news, text in full-width lines), always 1080 wide and
// 4:5 for three or four news (square for one or two), so it looks the same from every computer and phone and nothing is cropped in a chat.
const PHOTO = {w: 1080, h: 1350, scale: 2, min: 0.86, max: 1.22};
// One or two news do not fill 4:5, so they get a square picture with larger text.
const phHeight = n => n <= 2 ? PHOTO.w : PHOTO.h;

(function(){
  const s = document.createElement('style');
  s.textContent = `
.ph{--z:1;width:${PHOTO.w}px;box-sizing:border-box;padding:34px 36px 24px;background:#1b2e4d;color:#fff;display:flex;flex-direction:column;font-family:"Segoe UI",system-ui,-apple-system,Roboto,"Noto Sans Bengali",sans-serif;line-height:1.32}
.ph *{box-sizing:border-box}
.ph-top{display:flex;align-items:center;justify-content:space-between;padding-bottom:18px;border-bottom:4px solid #ffc857;margin-bottom:16px}
.ph-brand{font-size:44px;font-weight:900;color:#ffc857;line-height:1.1}
.ph-sub{font-size:22px;font-weight:600;color:#fff;margin-top:4px}
.ph-date{text-align:right;font-size:28px;font-weight:800;line-height:1.2}
.ph-date small{display:block;font-size:20px;font-weight:600;color:#fff;margin-top:4px}
.ph-list{flex:1;display:flex;flex-direction:column;justify-content:space-between;gap:12px}
.ph-news{flex:1 0 auto;background:#294370;border-radius:14px;padding:calc(13px*var(--z)) 24px;display:flex;flex-direction:column;justify-content:center;gap:calc(8px*var(--z))}
.ph-head{display:flex;gap:14px;font-size:calc(29px*var(--z));font-weight:800;line-height:1.24}
.ph-no{flex:none;color:#ffc857}
.ph-facts{display:flex;gap:18px}
.ph-facts>div{min-width:0}
.ph-l{font-size:calc(20px*var(--z));font-weight:800;color:#fff;line-height:1.25}
.ph-v{font-size:calc(25px*var(--z));font-weight:800;line-height:1.25;overflow-wrap:break-word}
.ph-v .k,.ph-v .k-target,.ph-v .k-actor{font-weight:800}
.ph .k-country{color:#8fdcff}.ph .k-target{color:#ffd166}.ph .k-actor,.ph .nc{color:#ff9db0}
.ph-loss{font-size:calc(25px*var(--z));font-weight:600;line-height:1.34}
.ph-end{display:flex;align-items:center;gap:14px;font-size:calc(19px*var(--z));font-weight:700;color:#fff}
.ph-tag{border-radius:8px;padding:3px 12px;color:#fff;font-weight:700;white-space:nowrap}
.ph-foot{margin-top:14px;display:flex;justify-content:space-between;font-size:19px;font-weight:600;color:#e3ecfa}`;
  document.head.appendChild(s);
})();

// Short forms for the picture only; the site and Copy text keep the whole text.
function phTarget(t){
  t = String(t || '');
  return t.length > 60 ? (t.replace(/\s*\([^)]*\)/g, '').trim() || t) : t;
}
function phGroup(g){ return /^unknown/i.test(g || '') || !g ? '' : g; }
function phLoss(t){
  t = splitImpact(t)[0];
  if (t.length <= 300) return t;
  const cut = t.slice(0, 300), end = Math.max(cut.lastIndexOf('. '), cut.lastIndexOf('; '));
  return end > 120 ? cut.slice(0, end) + '.' : cut.replace(/\s+\S*$/, '') + '…';
}
function phNews(i, n){
  const marks = [[COUNTRY_WORDS, 'k-country'], [[i.target_key, i.target], 'k-target'], [[i.impact_key, ...IMPACT_HINTS], 'k-impact'], ...numGroups(i)];
  const src = [...new Set(srcList(i).map(u => srcLabel(u, i)))].slice(0, 2).join(', ');
  const cell = (w, label, html) => `<div style="flex:${w}"><div class="ph-l">${label}</div><div class="ph-v">${html}</div></div>`;
  return `<div class="ph-news"><div class="ph-head"><span class="ph-no">${n}.</span><span>${markMulti(i.title, marks)}</span></div>
<div class="ph-facts">${cell('0 0 23%', 'Country', (hl(i.country, i.country, 'k-country') || NC) + likely(i))}${cell('1 1 0', 'Target', i.target ? `<span class="k-target">${esc(phTarget(i.target))}</span>` : NC)}${cell('0 0 25%', 'Hacked by', phGroup(i.group) ? `<span class="k-actor">${esc(i.group)}</span>` : '<span class="nc">Unknown</span>')}</div>
<div><div class="ph-l">Loss / impact</div><div class="ph-loss">${phLoss(i.impact) ? markMulti(phLoss(i.impact), marks) : NC}</div></div>
<div class="ph-end"><span class="ph-tag ${statusClass(i.status)}">${esc(i.status || 'Reported')}</span><span>Source: ${esc(src || '—')}</span></div></div>`;
}
function photoHtml(items){
  const days = [...new Set(items.map(i => i.date).filter(Boolean))];
  const now = new Date().toLocaleString('en-GB', {timeZone:'Asia/Dhaka', day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit'});
  return `<div class="ph-top"><div><div class="ph-brand">Cyber Watch</div><div class="ph-sub">New Cyber Attacks Around the World</div></div>
<div class="ph-date">${esc(days.length === 1 ? days[0] : days.length ? days[days.length - 1] + ' – ' + days[0] : '')}<small>${items.length} incident${items.length > 1 ? 's' : ''}</small></div></div>
<div class="ph-list">${items.map((i, k) => phNews(i, k + 1)).join('')}</div>
<div class="ph-foot"><span>Automated summary. Check each news with its source.</span><span>${esc(now)} (Dhaka)</span></div>`;
}
// The largest text that still fits 4:5. Text never gets smaller than PHOTO.min: a very long set makes the picture taller instead.
function photoFit(el, n){
  const h = phHeight(n);
  el.style.minHeight = h + 'px';
  for (let z = n === 1 ? 1.7 : n === 2 ? 1.45 : PHOTO.max; z >= PHOTO.min - 0.001; z -= 0.03){
    el.style.setProperty('--z', z.toFixed(2));
    if (el.scrollHeight <= h) return;
  }
}
async function photoCard(items){
  const el = document.createElement('div');
  el.className = 'ph';
  el.style.cssText = 'position:fixed;left:-20000px;top:0';
  el.innerHTML = photoHtml(items);
  document.body.appendChild(el);
  try {
    photoFit(el, items.length);
    const canvas = await html2canvas(el, {backgroundColor:'#1b2e4d', scale: PHOTO.scale, windowWidth: PHOTO.w + 100});
    return await new Promise((res, rej) => canvas.toBlob(b => b ? res(b) : rej(new Error('png')), 'image/png'));
  } finally { el.remove(); }
}
