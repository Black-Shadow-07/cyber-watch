// Notification sound: on/off, volume and a sound for each alert level.
// Saved on this PC through /api/sound (sound_settings.json), so the last saved choice comes back in every browser
// and after every restart. Where there is no such server (the public site), it is kept in this browser.
// Sound plays only while the page is open.
// Loaded before bell.js; bell.js calls soundOnNewAlerts() when new items arrive.

const SN_KEY = 'cw_sound_prefs';
const SN_LEVELS = ['Low', 'Medium', 'High'];
// A computer that has never saved a choice: the three female voices at full volume (owner's decision, 29 Dec 2026).
const SN_DEFAULTS = { on: true, Low: 'voice_regular_female', Medium: 'voice_medium_female', High: 'voice_high_female', volLow: 100, volMedium: 100, volHigh: 100 };

// One soft note: a quick, smooth start and a long natural fade. parts = [frequency multiple, loudness] overtones.
function snNote(c, t, f, len, v, parts) {
  (parts || [[1, 1]]).forEach(([m, a]) => {
    const o = c.createOscillator(), g = c.createGain();
    o.type = 'sine'; o.frequency.value = f * m;
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(Math.max(v * a * 0.6, 0.0002), t + 0.015);
    g.gain.exponentialRampToValueAtTime(0.0001, t + len / Math.sqrt(m));
    o.connect(g); g.connect(c.destination);
    o.start(t); o.stop(t + len + 0.05);
  });
}
// A note that slides from one pitch to another (water drop, bubble, whistle).
function snGlide(c, t, f1, f2, len, v) {
  const o = c.createOscillator(), g = c.createGain();
  o.type = 'sine';
  o.frequency.setValueAtTime(f1, t); o.frequency.exponentialRampToValueAtTime(f2, t + len * 0.7);
  g.gain.setValueAtTime(0.0001, t);
  g.gain.exponentialRampToValueAtTime(Math.max(v * 0.6, 0.0002), t + 0.02);
  g.gain.exponentialRampToValueAtTime(0.0001, t + len);
  o.connect(g); g.connect(c.destination);
  o.start(t); o.stop(t + len + 0.05);
}
const SN_WOOD = [[1, 1], [4, 0.18]], SN_BELL = [[1, 0.8], [2.76, 0.22], [5.4, 0.08]], SN_PIANO = [[1, 0.8], [2, 0.28], [3, 0.12]];
const snRow = (c, t, v, notes, gap, len, parts) => notes.forEach((f, i) => snNote(c, t + i * gap, f, len, v, parts));

// Spoken alarms: recorded files in assets/sound/. The words are spoken once (regular), twice (medium) or three times
// (high) with a one-second gap, already inside each file.
const SN_VOICE_DIR = new URL('../sound/', document.currentScript.src).href;
const snVoiceData = {};
let snVoiceNow = null;
function snVoice(file, c, v) {   // returns the length in seconds once it has started
  if (snVoiceNow) { try { snVoiceNow.stop(); } catch (e) { /* already ended */ } }
  const mine = snVoiceNow = c.createBufferSource(), g = c.createGain();
  g.gain.value = Math.sqrt(v);                     // speech must stay clear at a middle volume
  mine.connect(g); g.connect(c.destination);
  snVoiceData[file] = snVoiceData[file] || fetch(SN_VOICE_DIR + file + '.mp3').then((r) => { if (!r.ok) throw new Error('missing'); return r.arrayBuffer(); }).then((b) => c.decodeAudioData(b));
  return snVoiceData[file].then((data) => { if (snVoiceNow === mine) { mine.buffer = data; mine.start(); } return data.duration; })
    .catch(() => { delete snVoiceData[file]; SN_SOUNDS.gentlealarm.play(c, c.currentTime + 0.05, v); });   // an alarm is never silent
}

const SN_SOUNDS = {
  none:        { name: 'Silent', group: '', play: () => {} },
  voice_regular_male: { name: 'Regular Male', group: 'Voice', play: (c, t, v) => snVoice('regular-male', c, v) },
  voice_regular_female: { name: 'Regular Female', group: 'Voice', play: (c, t, v) => snVoice('regular-female', c, v) },
  voice_medium_male: { name: 'Medium Male', group: 'Voice', play: (c, t, v) => snVoice('medium-male', c, v) },
  voice_medium_female: { name: 'Medium Female', group: 'Voice', play: (c, t, v) => snVoice('medium-female', c, v) },
  voice_high_male: { name: 'High Male', group: 'Voice', play: (c, t, v) => snVoice('high-male', c, v) },
  voice_high_female: { name: 'High Female', group: 'Voice', play: (c, t, v) => snVoice('high-female', c, v) },
  softchime:   { name: 'Soft chime',        group: 'Soft', play: (c, t, v) => snRow(c, t, v, [659, 523], 0.32, 1.1, SN_PIANO) },
  softping:    { name: 'Soft ping',         group: 'Soft', play: (c, t, v) => snNote(c, t, 784, 0.9, v) },
  waterdrop:   { name: 'Water drop',        group: 'Soft', play: (c, t, v) => { snGlide(c, t, 500, 1100, 0.18, v); snGlide(c, t + 0.22, 420, 900, 0.2, v * 0.7); } },
  bubbles:     { name: 'Bubbles',           group: 'Soft', play: (c, t, v) => [300, 380, 480].forEach((f, i) => snGlide(c, t + i * 0.13, f, f * 1.9, 0.16, v)) },
  marimba:     { name: 'Marimba',           group: 'Soft', play: (c, t, v) => snRow(c, t, v, [523, 659, 784], 0.16, 0.6, SN_WOOD) },
  harp:        { name: 'Harp',              group: 'Soft', play: (c, t, v) => snRow(c, t, v * 0.8, [392, 494, 587, 784, 988], 0.09, 1.3, SN_PIANO) },
  piano:       { name: 'Piano chord',       group: 'Soft', play: (c, t, v) => snRow(c, t, v * 0.55, [262, 330, 392, 523], 0.03, 2.0, SN_PIANO) },
  musicbox:    { name: 'Music box',         group: 'Soft', play: (c, t, v) => snRow(c, t, v * 0.7, [1047, 1319, 1568, 1319], 0.2, 0.9, SN_WOOD) },
  windchime:   { name: 'Wind chime',        group: 'Soft', play: (c, t, v) => [1175, 880, 1319, 988].forEach((f, i) => snNote(c, t + [0, 0.17, 0.42, 0.6][i], f, 1.6, v * 0.45, SN_BELL)) },
  singingbowl: { name: 'Singing bowl',      group: 'Soft', play: (c, t, v) => { snNote(c, t, 220, 3.2, v * 0.8, [[1, 0.9], [2.7, 0.25]]); snNote(c, t, 222, 3.2, v * 0.6); } },
  kalimba:     { name: 'Kalimba',           group: 'Soft', play: (c, t, v) => snRow(c, t, v, [440, 554, 659, 880], 0.18, 0.9, SN_WOOD) },
  guitar:      { name: 'Guitar pluck',      group: 'Soft', play: (c, t, v) => snRow(c, t, v * 0.8, [196, 247, 294, 392], 0.07, 1.5, [[1, 0.8], [2, 0.35], [3, 0.2], [4, 0.1]]) },
  raindrops:   { name: 'Rain drops',        group: 'Soft', play: (c, t, v) => [[620, 0], [840, 0.17], [540, 0.3], [960, 0.52], [700, 0.68]].forEach(([f, d]) => snGlide(c, t + d, f, f * 1.6, 0.13, v * 0.8)) },
  twinkle:     { name: 'Twinkle',           group: 'Soft', play: (c, t, v) => snRow(c, t, v * 0.55, [1568, 1319, 1760, 2093], 0.1, 0.8, SN_WOOD) },
  dreamy:      { name: 'Dreamy pad',        group: 'Soft', play: (c, t, v) => [262, 330, 392].forEach((f) => { snNote(c, t, f, 2.4, v * 0.27); snNote(c, t, f * 1.004, 2.4, v * 0.22); }) },
  lowhum:      { name: 'Low hum',           group: 'Soft', play: (c, t, v) => snRow(c, t, v, [165, 196], 0.5, 1.2, SN_PIANO) },
  bird:        { name: 'Bird song',         group: 'Nature', play: (c, t, v) => [0, 0.16, 0.32, 0.7, 0.86].forEach((d, i) => snGlide(c, t + d, i % 2 ? 2300 : 1900, i % 2 ? 1800 : 2500, 0.13, v * 0.5)) },
  cuckoo:      { name: 'Cuckoo',            group: 'Nature', play: (c, t, v) => { for (let i = 0; i < 2; i++) snRow(c, t + i * 0.95, v, [659, 523], 0.32, 0.5); } },
  owl:         { name: 'Owl',               group: 'Nature', play: (c, t, v) => { snGlide(c, t, 340, 390, 0.3, v); snGlide(c, t + 0.45, 390, 310, 0.8, v); } },
  cricket:     { name: 'Cricket',           group: 'Nature', play: (c, t, v) => { for (let i = 0; i < 3; i++) for (let k = 0; k < 4; k++) snNote(c, t + i * 0.5 + k * 0.055, 2600, 0.05, v * 0.4); } },
  doorbell:    { name: 'Door bell',         group: 'Clear', play: (c, t, v) => snRow(c, t, v, [659, 523], 0.45, 1.4, SN_BELL) },
  notify:      { name: 'Phone notification', group: 'Clear', play: (c, t, v) => snRow(c, t, v, [880, 1175], 0.12, 0.45, SN_PIANO) },
  risingthree: { name: 'Three rising notes', group: 'Clear', play: (c, t, v) => snRow(c, t, v, [523, 659, 880], 0.22, 0.7, SN_PIANO) },
  airport:     { name: 'Airport call',      group: 'Clear', play: (c, t, v) => snRow(c, t, v, [523, 659, 784, 659], 0.34, 1.2, SN_BELL) },
  newsflash:   { name: 'News flash',        group: 'Clear', play: (c, t, v) => [[392, 0], [392, 0.16], [392, 0.32], [587, 0.5]].forEach(([f, d]) => snNote(c, t + d, f, d > 0.4 ? 1.1 : 0.25, v, SN_PIANO)) },
  radar:       { name: 'Radar',             group: 'Clear', play: (c, t, v) => { snGlide(c, t, 700, 620, 0.9, v); snGlide(c, t + 1.1, 700, 620, 0.9, v * 0.5); } },
  gentlealarm: { name: 'Gentle alarm',      group: 'Clear', play: (c, t, v) => { for (let i = 0; i < 3; i++) snRow(c, t + i * 0.7, v, [587, 784], 0.2, 0.6, SN_PIANO); } },
  watchalarm:  { name: 'Watch alarm (soft)', group: 'Clear', play: (c, t, v) => { for (let i = 0; i < 3; i++) for (let k = 0; k < 2; k++) snNote(c, t + i * 0.55 + k * 0.14, 988, 0.16, v); } },
  success:     { name: 'Success',           group: 'Clear', play: (c, t, v) => snRow(c, t, v, [523, 784, 1047], 0.13, 0.9, SN_PIANO) },
  station:     { name: 'Train station',     group: 'Clear', play: (c, t, v) => snRow(c, t, v, [392, 523, 659, 523, 392], 0.26, 0.9, SN_BELL) },
  knock:       { name: 'Knock knock',       group: 'Clear', play: (c, t, v) => [0, 0.18, 0.62, 0.8].forEach((d) => snNote(c, t + d, 190, 0.16, v, [[1, 1], [2.3, 0.5]])) },
  gong:        { name: 'Gong',              group: 'Clear', play: (c, t, v) => snNote(c, t, 130, 3.0, v, [[1, 0.7], [2.1, 0.35], [2.9, 0.25], [4.2, 0.12]]) },
  chime:  { name: 'Chime (ding-dong)',     group: 'Loud (older sounds)', play: (c, t, v) => { snTone(c, t, 880, 0.45, 'sine', v); snTone(c, t + 0.5, 660, 0.6, 'sine', v); } },
  triple: { name: 'Triple beep',           group: 'Loud (older sounds)', play: (c, t, v) => { for (let i = 0; i < 3; i++) snTone(c, t + i * 0.3, 1000, 0.18, 'square', v); } },
  siren:  { name: 'Siren (rise and fall)', group: 'Loud (older sounds)', play: (c, t, v) => { snSweep(c, t, 600, 1400, 0.7, v); snSweep(c, t + 0.7, 1400, 600, 0.7, v); snSweep(c, t + 1.4, 600, 1400, 0.7, v); } },
  urgent: { name: 'Rapid beeps',           group: 'Loud (older sounds)', play: (c, t, v) => { for (let i = 0; i < 8; i++) snTone(c, t + i * 0.12, 1300, 0.09, 'square', v); } },
  bell:   { name: 'Bell',                  group: 'Loud (older sounds)', play: (c, t, v) => { snTone(c, t, 1000, 1.4, 'sine', v, 1.2); snTone(c, t, 2000, 0.8, 'sine', v * 0.35, 1.0); } },
  horn:   { name: 'Horn (deep)',           group: 'Loud (older sounds)', play: (c, t, v) => { snTone(c, t, 340, 0.9, 'sawtooth', v * 0.6); snTone(c, t + 1.0, 340, 0.9, 'sawtooth', v * 0.6); } }
};

let snCtx = null;

function snLoad() {
  try {
    const saved = JSON.parse(localStorage.getItem(SN_KEY) || '{}');
    const p = Object.assign({}, SN_DEFAULTS, saved);
    // Older saves had one volume for all levels: give each level that value
    if (typeof saved.vol === 'number') SN_LEVELS.forEach((l) => { if (typeof saved['vol' + l] !== 'number') p['vol' + l] = saved.vol; });
    return p;
  }
  catch (e) { return Object.assign({}, SN_DEFAULTS); }
}
let snPrefs = snLoad();     // what the Settings panel shows, saved or not
function snKeepHere(p) { try { localStorage.setItem(SN_KEY, JSON.stringify(p)); return true; } catch (e) { return false; } }
const snPick = () => { const o = { on: !!snPrefs.on }; SN_LEVELS.forEach((l) => { o[l] = snPrefs[l]; o['vol' + l] = Number(snPrefs['vol' + l]) || 0; }); return o; };
let snSaved = snPick();     // the last saved choice: alerts use this one
const snDirty = () => JSON.stringify(snPick()) !== JSON.stringify(snSaved);
function snMsg(text, color) { const m = document.getElementById('snMsg'); if (m) { m.textContent = text; m.style.color = color || '#7ee8a0'; } }

// The Save button exists only while something differs from the saved choice. Set back by hand: it goes away again.
let snBusy = false, snHide = null;
function snButton() {
  const b = document.getElementById('snSaveBtn');
  if (!b || snBusy) return;
  clearTimeout(snHide);
  b.classList.remove('done'); b.textContent = 'Save'; b.disabled = false;
  b.hidden = !snDirty();
  snMsg(b.hidden ? '' : 'Changed, not saved yet.', '#ffd58a');
}

// The public site has no server to save on: there the choice stays in this browser.
const SN_SERVER = !/\.github\.io$/.test(location.hostname);
async function snStore(p) {   // returns the text to show, or throws
  let here = !SN_SERVER;
  if (!here) {
    const r = await fetch('/api/sound', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(p) });
    here = r.status === 404;   // the saved-data window has no place on the PC for this
    if (!here && !r.ok) throw new Error('Not saved on the PC. Check that Cyber Watch is running and you are logged in, then press Save.');
  }
  if (!snKeepHere(p) && here) throw new Error('Not saved. This browser does not allow saving.');
  return here ? 'Saved in this browser.' : 'Saved. These sounds will come back every time.';
}
async function snSaveNow() {
  const b = document.getElementById('snSaveBtn'), p = snPick();
  if (snBusy || !snDirty()) return;
  snBusy = true; b.disabled = true; b.textContent = 'Saving…';
  try {
    const text = await snStore(p);
    snSaved = p; snBusy = false;
    if (snDirty()) return snButton();          // something was changed again while saving
    b.textContent = 'Saved ✓'; b.classList.add('done'); snMsg(text);
    snHide = setTimeout(snButton, 2500);       // nothing left to save: the button goes away
  } catch (e) {
    snBusy = false; snButton();
    snMsg(e instanceof TypeError ? 'Not saved. The Cyber Watch server does not answer. Try again.' : e.message, '#ff8f9b');
  }
}
// The PC's saved choice always wins over what this browser remembers.
async function snFromPC() {
  if (!SN_SERVER) return;
  if (snBusy || snDirty()) return;               // an unsaved change is never overwritten
  try {
    const r = await fetch('/api/sound', { cache: 'no-store' });
    if (!r.ok || !(r.headers.get('Content-Type') || '').includes('json')) return;
    const { saved } = await r.json();
    if (snBusy || snDirty()) return;             // changed meanwhile: keep that
    if (saved) { snPrefs = Object.assign({}, SN_DEFAULTS, saved); snShow(); snSaved = snPick(); snKeepHere(snSaved); }
    else if (localStorage.getItem(SN_KEY)) await snStore(snSaved);   // first run: move this browser's choice to the PC
  } catch (e) { /* no server: this browser's own choice is used */ }
}

function snTone(ctx, start, freq, dur, type, vol, decay) {
  const o = ctx.createOscillator();
  const g = ctx.createGain();
  const d = decay || 1;
  o.type = type;
  o.frequency.value = freq;
  g.gain.setValueAtTime(0.0001, start);
  g.gain.exponentialRampToValueAtTime(Math.max(vol, 0.0002), start + 0.02);
  g.gain.exponentialRampToValueAtTime(0.0001, start + dur * d);
  o.connect(g); g.connect(ctx.destination);
  o.start(start); o.stop(start + dur * d + 0.05);
}

function snSweep(ctx, start, f1, f2, dur, vol) {
  const o = ctx.createOscillator();
  const g = ctx.createGain();
  o.type = 'sawtooth';
  o.frequency.setValueAtTime(f1, start);
  o.frequency.linearRampToValueAtTime(f2, start + dur);
  g.gain.setValueAtTime(vol * 0.5, start);
  g.gain.linearRampToValueAtTime(vol * 0.5, start + dur - 0.05);
  g.gain.linearRampToValueAtTime(0.0001, start + dur);
  o.connect(g); g.connect(ctx.destination);
  o.start(start); o.stop(start + dur + 0.05);
}

const SN_LOCAL = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);   // the PC's own site needs no button
let snUnlocked = false;

function snEnsureCtx() {
  if (!snCtx) {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    snCtx = new AC();
    snCtx.addEventListener('statechange', snRingWaiting);
  }
  if (snCtx.state !== 'running') {
    snCtx.resume().then(snMarkUnlocked).catch(() => {});
  } else {
    snMarkUnlocked();
  }
  return snCtx;
}

// Browsers allow sound only after the visitor clicks something on the page. soundOnNewAlerts()
// (bell.js, on auto-refresh) is NOT a click, so it can never unlock sound by itself - only a real
// click, tap or key press on the page can. Every click anywhere already unlocks it (these listeners
// are on document), so clicking any button on the page is enough; the small button next to the bell icon is only a visible
// reminder for a visitor who opens the page and leaves it sitting without clicking anything.
document.addEventListener('click', snEnsureCtx, { once: false, passive: true });
document.addEventListener('keydown', snEnsureCtx, { once: false, passive: true });
document.addEventListener('touchstart', snEnsureCtx, { once: false, passive: true });

function snMarkUnlocked() {
  if (snUnlocked) return;
  snUnlocked = true;
  const btn = document.getElementById('soundUnlockBtn');
  if (btn) btn.classList.add('hidden');
}

function snInitUnlockBtn() {
  const btn = document.getElementById('soundUnlockBtn');
  if (!btn) return;
  // On the Cyber Watch PC (localhost/127.0.0.1), sound already worked fine without this button -
  // it exists only for the public GitHub Pages site, where the index.html is the same file but a
  // fresh visitor has never clicked anything yet. So never show it on the local copy.
  if (SN_LOCAL) return;
  // Show it only when sound is on and not yet unlocked for this page load - a fresh page load
  // always needs a new click, even if it was unlocked before an earlier reload.
  if (snPrefs.on && !snUnlocked) btn.classList.remove('hidden');
  btn.addEventListener('click', snEnsureCtx);
}
document.addEventListener('DOMContentLoaded', snInitUnlockBtn);

// Volume for one alert level (0-100). Each level has its own.
function snLevelVol(lvl) { return Number(snPrefs['vol' + lvl]) || 0; }

// Play one sound by key at the given volume (0-100). Respects the On/Off switch; volume 0 is silent.
function snPlayKey(key, vol, alert) {
  if (!(alert || snPrefs.on) || !(vol > 0) || !SN_SOUNDS[key]) return;
  if (!alert && snRinging) return snMsg('An alarm is playing now. Try again in a moment.', '#ffd58a');   // a test never stops an alarm
  const ctx = snEnsureCtx();
  if (!ctx) return;
  return SN_SOUNDS[key].play(ctx, ctx.currentTime + 0.05, Math.min(1, vol / 100));
}

// Alarms stand in a line and are played one after another, each to its end: none stops or replaces another.
// level: 'Low' (hourly ping), 'Medium' (Bangladesh), 'High' (military). The most serious one goes first.
let snLine = [], snRinging = false;
function soundOnNewAlerts(count, level) {
  if (!snSaved.on) return;
  const lvl = SN_LEVELS.includes(level) ? level : 'Medium';
  if (!snLine.some((w) => w.lvl === lvl)) snLine.push({ lvl, t: Date.now() });   // the same words are not said twice in a row
  snNext();
}
const snRank = (w) => SN_LEVELS.indexOf(w.lvl);
const snWait = (ms) => new Promise((r) => setTimeout(r, ms));
async function snNext() {
  if (snRinging) return;
  snRinging = true;
  try {
    while (snLine.length) {
      const ctx = snEnsureCtx();
      if (!ctx) { snLine = []; break; }
      if (ctx.state !== 'running') await snWait(400);          // the browser may need a moment to start the sound
      if (ctx.state !== 'running') { snKeepRing(snLine.splice(0)); break; }
      snLine.sort((x, y) => snRank(y) - snRank(x));
      const w = snLine.shift(), from = ctx.currentTime;
      if (!snSaved.on) continue;
      const length = await snPlayKey(snSaved[w.lvl], snSaved['vol' + w.lvl], true);
      await snWait(600);
      if (ctx.currentTime === from) {      // the sound output has died (after sleep, or headphones taken out): open a new one
        if (!w.again) snLine.push({ ...w, again: true });
        snCtx = null; ctx.close().catch(() => {});
        Object.keys(snVoiceData).forEach((k) => delete snVoiceData[k]);
        continue;
      }
      await snWait(Math.max(0, (length || 3.5) * 1000 - 600) + 700);
    }
  } finally { snRinging = false; }
}

// After a refresh the browser blocks sound until the first click. Alarms that come in that time wait here, one of each
// level: they ring on the first click, or at once in another open Cyber Watch page whose sound works.
const SN_RING = 'cw_sound_waiting', SN_RING_KEEP = { Low: 5 * 60000, Medium: 24 * 3600000, High: 24 * 3600000 };
function snRingRead() {
  try { return [].concat(JSON.parse(localStorage.getItem(SN_RING)) || []).filter((w) => Date.now() - w.t < (SN_RING_KEEP[w.lvl] || 0)); }
  catch (e) { return []; }
}
let snKept = [];   // the same list where the browser has no storage
function snKeepRing(list) {
  const all = snRingRead().concat(snKept), add = list.filter((w) => !all.some((o) => o.lvl === w.lvl));
  if (!add.length) return;
  try { localStorage.setItem(SN_RING, JSON.stringify(snRingRead().concat(add.map(({ lvl, t }) => ({ lvl, t }))))); } catch (e) { snKept = snKept.concat(add); }
}
function snRingWaiting() {
  if (!snCtx || snCtx.state !== 'running') return;
  const take = () => {   // only one page takes the waiting alarms
    const list = snRingRead().concat(snKept.splice(0));
    try { localStorage.removeItem(SN_RING); } catch (e) { /* nothing kept */ }
    list.forEach((w) => soundOnNewAlerts(1, w.lvl));
  };
  if (navigator.locks) navigator.locks.request('cw_ring', take).catch(take); else take();
}
window.addEventListener('storage', (e) => { if (e.key === SN_RING && e.newValue) snRingWaiting(); });
// Browsers put pages in the background to sleep, and a sleeping page cannot ring. A page that holds a lock is left awake.
if (navigator.locks) navigator.locks.request('cw_awake', { mode: 'shared' }, () => new Promise(() => {})).catch(() => {});

// ---------- Settings panel controls ----------
function snShow() {   // put the current choices into the Settings panel
  const on = document.getElementById('snOn');
  if (!on) return;
  on.checked = !!snPrefs.on;
  document.getElementById('snOnTxt').textContent = snPrefs.on ? 'On' : 'Off';
  SN_LEVELS.forEach((lvl) => {
    if (!SN_SOUNDS[snPrefs[lvl]]) snPrefs[lvl] = SN_DEFAULTS[lvl];
    document.getElementById('sn' + lvl).value = snPrefs[lvl];
    document.getElementById('snVol' + lvl).value = snLevelVol(lvl);
    document.getElementById('snVol' + lvl + 'Txt').textContent = snLevelVol(lvl) + '%';
  });
  const btn = document.getElementById('soundUnlockBtn');
  if (btn) btn.classList.toggle('hidden', SN_LOCAL || !snPrefs.on || snUnlocked);
}
function snInitSettings() {
  const on = document.getElementById('snOn');
  if (on) {
    SN_LEVELS.forEach((lvl) => {
      const sel = document.getElementById('sn' + lvl), groups = {};
      sel.innerHTML = '';
      Object.keys(SN_SOUNDS).forEach((k) => {
        const s = SN_SOUNDS[k], o = document.createElement('option');
        o.value = k; o.textContent = s.name;
        if (s.group && !groups[s.group]) { groups[s.group] = document.createElement('optgroup'); groups[s.group].label = s.group; sel.appendChild(groups[s.group]); }
        (groups[s.group] || sel).appendChild(o);
      });
      const range = document.getElementById('snVol' + lvl), txt = document.getElementById('snVol' + lvl + 'Txt');
      sel.addEventListener('change', () => { snPrefs[lvl] = sel.value; snButton(); snPlayKey(sel.value, snLevelVol(lvl)); });
      range.addEventListener('input', () => { snPrefs['vol' + lvl] = Number(range.value); txt.textContent = range.value + '%'; snButton(); });
      document.getElementById('snTest' + lvl).addEventListener('click', () => snPlayKey(snPrefs[lvl], snLevelVol(lvl)));
    });
    on.addEventListener('change', () => { snPrefs.on = on.checked; snShow(); snButton(); });
    const save = document.getElementById('snSaveBtn');
    if (save) save.addEventListener('click', snSaveNow);
    snShow(); snSaved = snPick();   // a sound that no longer exists was replaced: that is not a change by the user
    snButton();
  }
  snFromPC();
}
document.addEventListener('DOMContentLoaded', snInitSettings);
// Another tab or browser may have saved a new choice: read it again when this page comes back into view.
document.addEventListener('visibilitychange', () => { if (!document.hidden) snFromPC(); });
