// Select cards and the copy menu: Text, PDF, DOC, Image, Share.
// Part of the Cyber Watch site; files are plain scripts loaded in order by index.html.

// ---------- Checkbox Select + Copy Selected ----------
function updateSelFloat(){
  document.getElementById('selFloat').textContent = `Copy Selected (${picked.size})`;
  document.getElementById('selBar').classList.toggle('show', picked.size > 0);
}
// The chosen news as they are now, newest first. One that has left the list since then is kept as it was.
function pickedItems(){
  const found = new Set(), now = [...newsList, ...all].filter(i => { const k = keyOfCard(i); return picked.has(k) && !found.has(k) && found.add(k); });
  return now.concat([...picked].filter(([key]) => !found.has(key)).map(([, item]) => item));
}
document.getElementById('reports').addEventListener('change', (e) => {
  if (!e.target.classList.contains('sel-cb')) return;
  const {checked, dataset: {sel}} = e.target;
  const item = (view === 'all' ? all : newsList).find(i => keyOfCard(i) === sel);
  if (checked && item) picked.set(sel, item); else picked.delete(sel);
  const row = e.target.closest('.sel-row');
  if (!row.classList.contains('sel-in')) row.closest('.cell').classList.toggle('selected', checked);
  row.querySelector('.sel-label').textContent = checked ? 'Selected' : 'Select';
  updateSelFloat();
});
document.getElementById('selFloat').addEventListener('click', () => openFmtMenu(pickedItems(), 'Selected'));
document.getElementById('selClear').addEventListener('click', () => { picked.clear(); updateSelFloat(); render(); });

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
      downloadBlob(await buildDoc(list, meta), base + '.docx');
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
const NOTICE_INTERNAL = 'For Internal Use Only. Unauthorized use or disclosure is prohibited.';
const REPORT_TITLE = 'Cyber Watch';
const REPORT_SUB = 'New Cyber Attacks Around the World';
// The copyright year follows the current year in Dhaka, so it changes by itself on 1 January.
function noticeRights(){
  const year = new Intl.DateTimeFormat('en', {timeZone:'Asia/Dhaka', year:'numeric'}).format(new Date());
  return `All rights reserved. © ${year}.`;
}
function stampNow(){
  return new Date().toLocaleString('en-GB', {timeZone:'Asia/Dhaka', day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit'}) + ' (Dhaka)';
}
function metaSub(meta){
  return [meta.sub, `${meta.count} news`, 'Generated ' + stampNow()].filter(Boolean).join('  ·  ');
}

// Word file: a real .docx (built with the docx library), so the header, footer and page numbers are Word's own parts.
// Header: count and time. Footer: internal-use notice, page number, then the copyright line at the very bottom.
// Each news item is followed by a rule with blank space above and below it.
async function buildDoc(list, meta){
  const d = window.docx;
  const F = 'Arial';
  const line = (text, opts = {}) => new d.Paragraph({
    alignment: opts.align || d.AlignmentType.LEFT,
    spacing: { before: 0, after: opts.after ?? 0 },
    children: [new d.TextRun({ text, font: F, size: opts.size || 18, color: opts.color || '141E32', bold: !!opts.bold })],
  });
  const center = d.AlignmentType.CENTER;
  const header = new d.Header({ children: [
    new d.Paragraph({ alignment: center, spacing: { after: 40 },
      children: [new d.TextRun({ text: REPORT_TITLE, font: F, size: 26, bold: true, color: '141E32' })] }),
    new d.Paragraph({ alignment: center, spacing: { after: 40 },
      children: [new d.TextRun({ text: REPORT_SUB, font: F, size: 20, color: '141E32' })] }),
    new d.Paragraph({ alignment: center, spacing: { after: 120 },
      border: { bottom: { style: d.BorderStyle.SINGLE, size: 6, color: '5B7FB8', space: 4 } },
      children: [new d.TextRun({ text: metaSub(meta), font: F, size: 16, color: '666666' })] }),
  ] });
  const footer = new d.Footer({ children: [
    line(NOTICE_INTERNAL, { align: center, size: 20, color: '141E32', after: 40 }),
    new d.Paragraph({ alignment: center, spacing: { after: 40 },
      children: [new d.TextRun({ children: ['Page ', d.PageNumber.CURRENT, ' of ', d.PageNumber.TOTAL_PAGES], font: F, size: 18, color: '666666' })] }),
    line(noticeRights(), { align: center, size: 20, color: '141E32' }),
  ] });
  const body = [];
  list.forEach((i, idx) => {
    textOf(i).replace(/\*/g, '').split('\n').forEach(l => body.push(new d.Paragraph({
      spacing: { after: 80 },
      children: [new d.TextRun({ text: l, font: F, size: 20, color: '141E32' })],
    })));
    if (idx < list.length - 1){
      body.push(new d.Paragraph({
        spacing: { before: 480, after: 480 },
        border: { bottom: { style: d.BorderStyle.SINGLE, size: 8, color: '5B7FB8', space: 1 } },
        children: [],
      }));
    }
  });
  const doc = new d.Document({
    sections: [{
      properties: { page: {
        size: { width: 11906, height: 16838 },
        margin: { top: 2400, bottom: 2100, left: 1134, right: 1134, header: 600, footer: 500 },
      } },
      headers: { default: header },
      footers: { default: footer },
      children: body,
    }],
  });
  return await d.Packer.toBlob(doc);
}

// PDF: cards one under another with a gap; a new page starts when the next line does not fit.
// Every page gets the same header (title, period, count, time) and footer (notice, page number).
function buildPdf(list, meta){
  const { jsPDF } = window.jspdf;
  const doc = new jsPDF({unit:'pt', format:'a4'});
  const W = doc.internal.pageSize.getWidth(), H = doc.internal.pageSize.getHeight();
  const M = 40, LH = 14, GAP = 32, TOP = 122, BOTTOM = 142;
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
    // Header (centered): title, subtitle, then the count and time line; a rule below it.
    doc.setTextColor(20, 30, 50); doc.setFont('helvetica', 'bold'); doc.setFontSize(13);
    doc.text(REPORT_TITLE, W / 2, 34, {align:'center'});
    doc.setFont('helvetica', 'normal'); doc.setFontSize(10);
    doc.text(REPORT_SUB, W / 2, 50, {align:'center'});
    doc.setFontSize(8); doc.setTextColor(102, 102, 102);
    doc.text(metaSub(meta), W / 2, 64, {align:'center'});
    doc.setDrawColor(91, 127, 184); doc.setLineWidth(0.8);
    doc.line(M, 74, W - M, 74);
    // Footer (centered): internal notice, page number, copyright at the very bottom; a rule above it.
    doc.line(M, H - 100, W - M, H - 100);
    doc.setTextColor(20, 30, 50); doc.setFontSize(10);
    doc.text(NOTICE_INTERNAL, W / 2, H - 84, {align:'center'});
    doc.setFontSize(9); doc.setTextColor(102, 102, 102);
    doc.text(`Page ${p} of ${total}`, W / 2, H - 68, {align:'center'});
    doc.setFontSize(10); doc.setTextColor(20, 30, 50);
    doc.text(noticeRights(), W / 2, H - 30, {align:'center'});
  }
  return doc.output('blob');
}
