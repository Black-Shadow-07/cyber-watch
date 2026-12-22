// Notification sound: on/off, volume and a sound for each alert level.
// Saved in this browser only (localStorage). Sound plays only while the page is open.
// Loaded before bell.js; bell.js calls soundOnNewAlerts() when new items arrive.

const SN_KEY = 'cw_sound_prefs';
const SN_LEVELS = ['Low', 'Medium', 'High'];
const SN_DEFAULTS = { on: true, Low: 'none', Medium: 'chime', High: 'siren', volLow: 60, volMedium: 60, volHigh: 60 };

const SN_SOUNDS = {
  none:   { name: 'Silent',                play: () => {} },
  chime:  { name: 'Chime (ding-dong)',     play: (c, t, v) => { snTone(c, t, 880, 0.45, 'sine', v); snTone(c, t + 0.5, 660, 0.6, 'sine', v); } },
  triple: { name: 'Triple beep',           play: (c, t, v) => { for (let i = 0; i < 3; i++) snTone(c, t + i * 0.3, 1000, 0.18, 'square', v); } },
  siren:  { name: 'Siren (rise and fall)', play: (c, t, v) => { snSweep(c, t, 600, 1400, 0.7, v); snSweep(c, t + 0.7, 1400, 600, 0.7, v); snSweep(c, t + 1.4, 600, 1400, 0.7, v); } },
  urgent: { name: 'Rapid beeps',           play: (c, t, v) => { for (let i = 0; i < 8; i++) snTone(c, t + i * 0.12, 1300, 0.09, 'square', v); } },
  bell:   { name: 'Bell',                  play: (c, t, v) => { snTone(c, t, 1000, 1.4, 'sine', v, 1.2); snTone(c, t, 2000, 0.8, 'sine', v * 0.35, 1.0); } },
  horn:   { name: 'Horn (deep)',           play: (c, t, v) => { snTone(c, t, 340, 0.9, 'sawtooth', v * 0.6); snTone(c, t + 1.0, 340, 0.9, 'sawtooth', v * 0.6); } }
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
let snPrefs = snLoad();
function snSave() { try { localStorage.setItem(SN_KEY, JSON.stringify(snPrefs)); } catch (e) {} }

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

let snUnlocked = false;

function snEnsureCtx() {
  if (!snCtx) {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    snCtx = new AC();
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
  const h = location.hostname;
  if (h === 'localhost' || h === '127.0.0.1' || h === '::1') return;
  // Show it only when sound is on and not yet unlocked for this page load - a fresh page load
  // always needs a new click, even if it was unlocked before an earlier reload.
  if (snPrefs.on && !snUnlocked) btn.classList.remove('hidden');
  btn.addEventListener('click', snEnsureCtx);
}
document.addEventListener('DOMContentLoaded', snInitUnlockBtn);

// Volume for one alert level (0-100). Each level has its own.
function snLevelVol(lvl) { return Number(snPrefs['vol' + lvl]) || 0; }

// Play one sound by key at the given volume (0-100). Respects the On/Off switch; volume 0 is silent.
function snPlayKey(key, vol) {
  if (!snPrefs.on || !(vol > 0) || !SN_SOUNDS[key]) return;
  const ctx = snEnsureCtx();
  if (!ctx) return;
  SN_SOUNDS[key].play(ctx, ctx.currentTime + 0.05, Math.min(1, vol / 100));
}

// Called by bell.js when new alerts arrive during auto-refresh.
// level: 'Low' (hourly ping), 'Medium' (Bangladesh), 'High' (govt/military/big attack).
function soundOnNewAlerts(count, level) {
  if (!snPrefs.on) return;
  const lvl = (level && SN_LEVELS.includes(level)) ? level : 'Medium';
  const vol = snLevelVol(lvl);
  if (!(vol > 0)) return;
  snPlayKey(snPrefs[lvl], vol);
}

// ---------- Settings panel controls ----------
function snInitSettings() {
  const on = document.getElementById('snOn');
  if (!on) return;
  on.checked = !!snPrefs.on;
  document.getElementById('snOnTxt').textContent = snPrefs.on ? 'On' : 'Off';

  SN_LEVELS.forEach((lvl) => {
    const sel = document.getElementById('sn' + lvl);
    sel.innerHTML = '';
    Object.keys(SN_SOUNDS).forEach((k) => {
      const o = document.createElement('option');
      o.value = k; o.textContent = SN_SOUNDS[k].name;
      sel.appendChild(o);
    });
    sel.value = snPrefs[lvl];
    sel.addEventListener('change', () => { snPrefs[lvl] = sel.value; snSave(); });
    const range = document.getElementById('snVol' + lvl), txt = document.getElementById('snVol' + lvl + 'Txt');
    range.value = snLevelVol(lvl); txt.textContent = range.value + '%';
    range.addEventListener('input', () => { snPrefs['vol' + lvl] = Number(range.value); txt.textContent = range.value + '%'; snSave(); });
    document.getElementById('snTest' + lvl).addEventListener('click', () => snPlayKey(snPrefs[lvl], snLevelVol(lvl)));
  });

  on.addEventListener('change', () => {
    snPrefs.on = on.checked;
    document.getElementById('snOnTxt').textContent = snPrefs.on ? 'On' : 'Off';
    snSave();
    const btn = document.getElementById('soundUnlockBtn');
    const h = location.hostname;
    const isLocal = h === 'localhost' || h === '127.0.0.1' || h === '::1';
    if (btn) {
      if (snPrefs.on && !snUnlocked && !isLocal) btn.classList.remove('hidden');
      else btn.classList.add('hidden');
    }
  });
}
document.addEventListener('DOMContentLoaded', snInitSettings);
