const state = { q: '', country: '', from: '', to: '', topics: new Set(), offset: 0, total: 0, loaded: 0 };
const PAGE = 48;
let ROWS = [];
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

// Search input: plain text only. Keep letters (any script), digits, spaces and the few
// punctuation marks the search understands (- , . : / @ ' ’ ।). Everything else - angle
// brackets, quotes used as code, braces, semicolons, backticks, control characters - is removed
// before the search runs, and the user is told when that happened.
const MAX_QUERY = 200;
const BAD_CHARS = /[^\p{L}\p{N}\p{M}\s\-,.:\/@'’।]/gu;
function cleanQuery(raw) {
  let s = String(raw ?? '').normalize('NFC');
  const before = s;
  s = s.replace(BAD_CHARS, ' ').replace(/\s+/g, ' ').trim();
  if (s.length > MAX_QUERY) s = s.slice(0, MAX_QUERY).trim();
  return { text: s, changed: before.trim() !== s };
}

// Code-like input (markup, script URLs, SQL, template or shell syntax). It is still searched as
// plain text, but the user is clearly told this is not allowed. On the public site nothing is
// logged to a server, because there is no server; the warning on screen is the notification.
const CODE_PATTERNS = [
  /\b(https?|ftp):\/\/|\bwww\.|\b[a-z0-9-]+\.(com|net|org|info|xyz|top|tk|ru|link|click|online|site|ml|ga|cf)\b/i,  // links and web addresses (phishing)

  /[<>]/,                                   // markup or tags
  /javascript\s*:|data\s*:|vbscript\s*:/i,  // script links
  /\bon[a-z]+\s*=/i,                        // event handlers: onerror=
  /\b(or|and)\s+\S+\s*=\s*\S+/i,            // 1=1 style logic
  /\b\w+\s*=\s*\w+\b/,                   // bare comparisons like 1 = 2 or x=y
  /\bunion\s+(all\s+)?select\b/i,           // SQL union
  /\b(drop|delete|insert|update|alter|exec|truncate)\s+(table|from|into|database|set)\b/i,
  /--|;|\/\*|\|\||&&/,                      // SQL comment, statement end, shell chaining
  /\{\{|\}\}|\$\{|\$\(|`/,                  // template or command substitution
  /%3c|%3e|%27|\\x[0-9a-f]{2}|&#x?\d+;/i,   // encoded tricks
];
function looksLikeCode(raw) {
  const s = String(raw ?? '');
  return CODE_PATTERNS.some(re => re.test(s));
}

// Links from the data are only opened if they are plain http(s) web addresses.
// Anything else (javascript:, data:, relative tricks) is shown as text, not a link.
function safeUrl(u) {
  try {
    const url = new URL(String(u ?? ''));
    return (url.protocol === 'http:' || url.protocol === 'https:') ? url.href : '';
  } catch { return ''; }
}

function isoDaysAgo(n) {
  const d = new Date(); d.setDate(d.getDate() - n);
  return d.toISOString().slice(0, 10);
}

function renderUnderstood(list) {
  const box = $('understood');
  if (!list || !list.length) { box.innerHTML = ''; return; }
  const cls = line => {
    if (/^(Date|From|To|Day|Month|Year)/.test(line)) return 'p-date';
    if (/^Country/.test(line)) return 'p-country';
    if (/^Topic/.test(line)) return 'p-topic';
    if (/No exact|No matching|not collected|not found|This database|missing/i.test(line)) return 'p-warn';
    return 'p-word';
  };
  box.innerHTML = '<span class="lbl">Understood as:</span>' +
    list.map(x => `<span class="pill ${cls(x)}">${esc(x)}</span>`).join('');
}

function card(x) {
  const links = [];
  const href = safeUrl(x.source_url);
  if (href) links.push(`<a href="${esc(href)}" target="_blank" rel="noopener noreferrer">Original link</a>`);
  const tags = [
    x.date ? `<span class="tag t-date">${esc(x.date)}</span>` : '',
    x.country ? `<span class="tag t-country">${esc(x.country)}</span>` : '',
    x.target ? `<span class="tag t-target">${esc(x.target)}</span>` : '',
    // A short label ("Data exposed") only; a long sentence here is the article summary, not the impact.
    x.impact && x.impact.length <= 40 ? `<span class="tag t-impact">${esc(x.impact)}</span>` : '',
    x.status ? `<span class="tag t-status">${esc(x.status)}</span>` : '',
  ].join('');
  return `<article class="card"><h3>${esc(x.title)}</h3><div class="tags">${tags}</div>
          <div class="links">${links.join('')}</div></article>`;
}

function load(reset, warnHtml) {
  if (reset) {
    state.offset = 0; state.loaded = 0;
    $('results').innerHTML = '<div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div>';
  }
  const data = CWSearch.search(ROWS, state.q, {
    limit: PAGE, offset: state.offset,
    extra: { country: state.country, date_from: state.from, date_to: state.to, topics: [...state.topics] }
  });

  state.total = data.total;
  renderUnderstood(data.understood);
  $('count').innerHTML = `<span>${data.total.toLocaleString('en-US')}</span> incidents found`;
  const relaxed = (data.understood || []).find(x => /No exact match/.test(x));
  // The warning for this search is passed in by the form; other page changes keep the notice as it is.
  if (reset) $('notice').innerHTML = (warnHtml || '') + (relaxed ? `<div class="notice">${esc(relaxed)}</div>` : '');

  const html = data.results.map(card).join('');
  if (reset) {
    $('results').innerHTML = data.results.length ? html : '<div class="empty">No incidents match these filters.</div>';
  } else {
    $('results').insertAdjacentHTML('beforeend', html);
  }
  state.loaded = (reset ? 0 : state.loaded) + data.results.length;
  state.offset = state.loaded;
  const remaining = data.total - state.loaded;
  $('more').innerHTML = remaining > 0
    ? `<button class="btn ghost" type="button" id="moreBtn">Show more (${remaining.toLocaleString('en-US')} left)</button>` : '';
  const btn = $('moreBtn');
  if (btn) btn.addEventListener('click', () => load(false));
}

function setQuick(key) {
  document.querySelectorAll('#quick button').forEach(b => b.classList.toggle('on', b.dataset.days === key));
}

document.querySelectorAll('#quick button').forEach(b => b.addEventListener('click', () => {
  const v = b.dataset.days;
  setQuick(v);
  if (v === 'all') { state.from = ''; state.to = ''; }
  else { state.from = isoDaysAgo(Number(v)); state.to = new Date().toISOString().slice(0, 10); }
  $('from').value = state.from; $('to').value = state.to;
  load(true);
}));

['from', 'to'].forEach(id => $(id).addEventListener('change', () => {
  state.from = $('from').value; state.to = $('to').value;
  setQuick(null);
  load(true);
}));

$('country').addEventListener('change', () => { state.country = $('country').value; load(true); });

const WARN_CODE = '<div class="notice warn" role="alert"><strong>Not allowed:</strong> this looks like code, a script link or a database command. Nothing was searched. Type plain words, names, dates or numbers only, for example: Canada attacks, bank cyberattacks, 10 Dec 2026.</div>';
const WARN_CLEAN = '<div class="notice">Some characters were removed. The search accepts plain words, names, dates and numbers only.</div>';
$('searchForm').addEventListener('submit', e => {
  e.preventDefault();
  const raw = $('q').value;
  // Code-like input is refused before any search runs: red warning, no results change.
  if (looksLikeCode(raw)) {
    $('notice').innerHTML = WARN_CODE;
    return;
  }
  const cleaned = cleanQuery(raw);
  $('q').value = cleaned.text;
  state.q = cleaned.text;
  load(true, cleaned.changed ? WARN_CLEAN : '');
});

document.querySelectorAll('.examples button').forEach(b => b.addEventListener('click', () => {
  $('q').value = b.dataset.q; state.q = b.dataset.q; load(true);
}));

$('reset').addEventListener('click', () => {
  state.q = ''; state.country = ''; state.from = ''; state.to = ''; state.topics.clear();
  $('q').value = ''; $('country').value = ''; $('from').value = ''; $('to').value = '';
  document.querySelectorAll('#topics button').forEach(b => b.classList.remove('on'));
  setQuick('all');
  load(true);
});

async function init() {
  const raw = await (await fetch('search-index.json')).json();
  ROWS = CWSearch.buildIndex(raw);
  $('badge').textContent = `${ROWS.length.toLocaleString('en-US')} incidents in the search index`;

  const sel = $('country');
  [...new Set(ROWS.map(r => r.country).filter(Boolean))].sort().forEach(c => {
    const o = document.createElement('option'); o.value = c; o.textContent = c; sel.appendChild(o);
  });
  const topics = $('topics');
  CWSearch.topics.forEach(t => {
    const b = document.createElement('button');
    b.type = 'button'; b.textContent = t;
    b.addEventListener('click', () => {
      state.topics.has(t) ? state.topics.delete(t) : state.topics.add(t);
      b.classList.toggle('on');
      load(true);
    });
    topics.appendChild(b);
  });
  const dates = ROWS.map(r => r.date_iso).filter(Boolean).sort();
  if (dates.length) {
    ['from', 'to'].forEach(id => { $(id).min = dates[0]; $(id).max = dates[dates.length - 1]; });
  }
  load(true);
}
init().catch(err => { $('count').textContent = 'Could not load the search index.'; console.error(err); });
