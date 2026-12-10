// Select cards and the copy menu: Text, PDF, DOC, Image, Share.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

// ---------- Checkbox Select + Copy Selected ----------
function updateSelFloat(){
  const checked = document.querySelectorAll('.sel-cb:checked');
  const btn = document.getElementById('selFloat');
  if (!btn) return;
  btn.textContent = `Copy Selected (${checked.length})`;
  btn.classList.toggle('show', checked.length > 0);
}
document.getElementById('reports').addEventListener('change', (e) => {
  if (!e.target.classList.contains('sel-cb')) return;
  const cell = e.target.closest('.cell');
  if (cell) cell.classList.toggle('selected', e.target.checked);
  const lbl = e.target.parentElement.querySelector('.sel-label');
  if (lbl) lbl.textContent = e.target.checked ? 'Selected' : 'Select';
  updateSelFloat();
});
document.getElementById('selFloat').addEventListener('click', () => {
  const picked = [];
  const byKey = new Map(all.map(i => [keyOfCard(i), i]));
  document.querySelectorAll('.sel-cb:checked').forEach(cb => {
    const item = byKey.get(cb.dataset.sel);
    if (item) picked.push(item);
  });
  openFmtMenu(picked, 'Selected');
});

// ---------- Copy menu: Text, PDF, DOC always; Image and Share only up to 10 cards ----------
const IMG_MAX = 10;
const TEXT_SEP = '\n\n────────────\n\n';
let pageItems = [];   // cards on the current page (Weekly, Monthly, Show all)
let viewItems = [];   // all cards in the current paged view
function openFmtMenu(list, title){
  if (!list || !list.length) return;
  const n = list.length;
  document.getElementById('fmtTitle').textContent = `${title}: ${n} news`;
  const btns = [['text','Text'], ['pdf','PDF'], ['doc','DOC']];
  if (n <= IMG_MAX) btns.push(['image','Image'], ['share','Share']);
  const opts = document.getElementById('fmtOpts');
  opts.innerHTML = btns.map(([k, l]) => `<button class="fmt-btn" data-fmt="${k}">${l}</button>`).join('');
  const meta = {title: 'Cyber Watch — ' + title, sub: '', count: n};
  opts.querySelectorAll('.fmt-btn').forEach(b => b.addEventListener('click', () => runFmt(b.dataset.fmt, list, b, meta)));
  document.getElementById('fmtMenu').classList.remove('hidden');
  document.getElementById('fmtBack').classList.remove('hidden');
}
function closeFmtMenu(){
  document.getElementById('fmtMenu').classList.add('hidden');
  document.getElementById('fmtBack').classList.add('hidden');
}
document.getElementById('fmtBack').addEventListener('click', closeFmtMenu);
document.getElementById('fmtCancel').addEventListener('click', closeFmtMenu);
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeFmtMenu(); });

function downloadBlob(blob, name){
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
async function runFmt(kind, list, btn, meta){
  meta = meta || {title: 'Cyber Watch — News', sub: '', count: list.length};
  const label = btn.textContent;
  btn.disabled = true; btn.textContent = 'Working…';
  const base = 'cyber-watch-' + new Date().toISOString().slice(0, 10);
  try {
    if (kind === 'text'){
      await navigator.clipboard.writeText(list.map(textOf).join(TEXT_SEP));
    } else if (kind === 'pdf'){
      downloadBlob(buildPdf(list, meta), base + '.pdf');
    } else if (kind === 'doc'){
      downloadBlob(buildDoc(list, meta), base + '.doc');
    } else if (kind === 'image'){
      const png = await buildCombinedPng(list);
      try { await navigator.clipboard.write([new ClipboardItem({'image/png': png})]); }
      catch (e) { downloadBlob(png, base + '.png'); }
    } else if (kind === 'share'){
      const png = await buildCombinedPng(list);
      const file = new File([png], base + '.png', {type:'image/png'});
      if (navigator.canShare && navigator.canShare({files:[file]})) {
        await navigator.share({files:[file], title:'Cyber Watch', text:'Cyber Watch'});
      } else {
        downloadBlob(png, file.name);
      }
    }
    btn.textContent = 'Done ✓';
    setTimeout(closeFmtMenu, 900);
  } catch (err) {
    if (err && err.name === 'AbortError') { closeFmtMenu(); return; }
    btn.textContent = 'Failed, try again';
    setTimeout(() => { btn.textContent = label; }, 1800);
  } finally {
    btn.disabled = false;
  }
}

// One PNG with the cards one under another, a clear gap between them, on the site background.
async function buildCombinedPng(list){
  if (list.length > IMG_MAX) throw new Error('too many cards for one image');
  const host = document.createElement('div');
  const width = Math.min(document.getElementById('reports').clientWidth || 900, 900);
  host.style.cssText = `position:fixed;left:-20000px;top:0;width:${width}px;background:#1f3354;`;
  document.body.appendChild(host);
  try {
    list.forEach(i => { const c = document.createElement('div'); c.className = 'cell'; c.innerHTML = cardInner(i); host.appendChild(c); });
    const shots = [];
    for (const c of host.children) shots.push(await html2canvas(c, {backgroundColor:'#1f3354', scale:2}));
    const PAD = 48, GAP = 64; // 24px and 32px at 2x scale
    const W = Math.max(...shots.map(c => c.width)) + PAD * 2;
    const H = shots.reduce((s, c) => s + c.height, 0) + GAP * (shots.length - 1) + PAD * 2;
    const out = document.createElement('canvas');
    out.width = W; out.height = H;
    const ctx = out.getContext('2d');
    ctx.fillStyle = '#1f3354'; ctx.fillRect(0, 0, W, H);
    let y = PAD;
    shots.forEach(c => { ctx.drawImage(c, PAD, y); y += c.height + GAP; });
    return await new Promise((res, rej) => out.toBlob(b => b ? res(b) : rej(new Error('png')), 'image/png'));
  } finally {
    host.remove();
  }
}

// Header and footer shared by every PDF and Word file.
const FOOT_LINES = ['For Internal Use Only. Unauthorized use or disclosure is prohibited.', 'All rights reserved. © 2026 ACG.'];
function stampNow(){
  return new Date().toLocaleString('en-GB', {timeZone:'Asia/Dhaka', day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit'}) + ' (Dhaka)';
}
function metaSub(meta){
  return [meta.sub, `${meta.count} news`, 'Generated ' + stampNow()].filter(Boolean).join('  ·  ');
}

// Word file: HTML saved with the .doc extension opens in Word and stays editable.
// Header and footer use Word's own header and footer parts; each news item is followed by three blank lines and a rule.
function buildDoc(list, meta){
  const F = 'font-family:Arial;';
  const head = `<div style="mso-element:header" id="h1"><p style="${F}font-size:13pt;font-weight:bold;margin:0">${esc(meta.title)}</p><p style="${F}font-size:8pt;color:#666666;margin:0">${esc(metaSub(meta))}</p></div>`;
  const foot = `<div style="mso-element:footer" id="f1">${FOOT_LINES.map(l => `<p style="${F}font-size:8pt;color:#666666;margin:0;text-align:center">${esc(l)}</p>`).join('')}<p style="${F}font-size:8pt;color:#666666;margin:0;text-align:center">Page <span style="mso-field-code:' PAGE '">1</span></p></div>`;
  const SPACE = `<p style="${F}font-size:10pt;margin:0">&nbsp;</p>`;
  const body = list.map((i, idx) => {
    const rows = textOf(i).replace(/\*/g, '').split('\n')
      .map(l => `<p style="margin:0 0 4pt;${F}font-size:10pt">${esc(l)}</p>`).join('');
    const sep = idx < list.length - 1
      ? SPACE + SPACE + '<p style="border-top:1pt solid #5b7fb8;margin:0;font-size:2pt">&nbsp;</p>' + SPACE + SPACE
      : '';
    return rows + sep;
  }).join('');
  const html = '<html><head><meta charset="utf-8"><title>Cyber Watch</title></head><body>' + head + foot + body + '</body></html>';
  return new Blob(['\ufeff', html], {type:'application/msword'});
}

// PDF: cards one under another with a gap; a new page starts when the next line does not fit.
// Every page gets the same header (title, period, count, time) and footer (notice, page number).
function buildPdf(list, meta){
  const { jsPDF } = window.jspdf;
  const doc = new jsPDF({unit:'pt', format:'a4'});
  const W = doc.internal.pageSize.getWidth(), H = doc.internal.pageSize.getHeight();
  const M = 40, LH = 14, GAP = 32, TOP = 92, BOTTOM = 84;
  let y = TOP;
  doc.setFont('helvetica', 'normal'); doc.setFontSize(10); doc.setTextColor(20, 30, 50);
  list.forEach((i, idx) => {
    textOf(i).replace(/\*/g, '').split('\n').forEach(l => {
      doc.splitTextToSize(l || ' ', W - M * 2).forEach(part => {
        if (y > H - BOTTOM) { doc.addPage(); y = TOP; }
        doc.text(part, M, y); y += LH;
      });
    });
    if (idx < list.length - 1){
      y += 8;
      if (y > H - BOTTOM) { doc.addPage(); y = TOP; }
      doc.setDrawColor(91, 127, 184); doc.setLineWidth(0.8);
      doc.line(M, y, W - M, y);
      y += GAP;
    }
  });
  const total = doc.getNumberOfPages();
  for (let p = 1; p <= total; p++){
    doc.setPage(p);
    doc.setTextColor(20, 30, 50); doc.setFont('helvetica', 'bold'); doc.setFontSize(13);
    doc.text(meta.title, M, 40);
    doc.setFont('helvetica', 'normal'); doc.setFontSize(8); doc.setTextColor(102, 102, 102);
    doc.text(metaSub(meta), M, 54);
    doc.setDrawColor(91, 127, 184); doc.setLineWidth(0.8);
    doc.line(M, 62, W - M, 62);
    doc.line(M, H - 64, W - M, H - 64);
    doc.text(FOOT_LINES[0], W / 2, H - 50, {align:'center'});
    doc.text(FOOT_LINES[1], W / 2, H - 40, {align:'center'});
    doc.text(`Page ${p} of ${total}`, W - M, H - 28, {align:'right'});
  }
  return doc.output('blob');
}
