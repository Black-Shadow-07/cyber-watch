"""Reading and writing the data files.

All data lives in data/ at the top of the repository:

    data/incidents.json      cards shown on the site (last KEEP_DAYS days by publish date)
    data/advisories.json     warnings from authorities (kept one year)
    data/status.json         last run time, recent run times, new-card count, per-feed counts
    data/state.json          collector memory only, never loaded by the site: seen links
    data/predictions.json    written by scripts/predict.py
    data/archive/YYYY-MM.json   older cards, by publish month
    data/archive/index.json     which archive months exist and how many cards each holds

The site loads only incidents, advisories, status and predictions at start, and an archive month only
when the dashboard needs it (index.json tells it which months exist, so it never asks for a missing file).
A folder that still has the old single data.json is converted on the first run.
"""

import datetime as dt
import json
import os
import re
import time
from pathlib import Path

from . import attacks
from .dates import publish_date
from .merge import card_ids, link_id

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
ARCHIVE_DIR = DATA_DIR / "archive"
INCIDENTS = DATA_DIR / "incidents.json"
ADVISORIES = DATA_DIR / "advisories.json"
STATUS = DATA_DIR / "status.json"
STATE = DATA_DIR / "state.json"
PREDICTIONS = DATA_DIR / "predictions.json"
ARCHIVE_INDEX = ARCHIVE_DIR / "index.json"
LEGACY_DATA = ROOT / "data.json"          # layout before 10 Dec 2026
LEGACY_ARCHIVE = ROOT / "archive"

KEEP_DAYS = 90
KEEP_SEEN_DAYS = 400

STATUS_KEYS = ("last_run", "last_new_count", "runs", "feed_stats")
STATE_KEYS = ("seen", "pending", "days_due", "gaps_listed", "days_wait")  # pending: new items waiting for their article (collect.py)  # the old-filter comparison log ("filter_shadow") ended with filter v2 on 16 Dec 2026


# The last good copy of every data file. Not on GitHub (its history has them), and never sent to a browser.
LAST_GOOD = ROOT / "local_data" / "last-good"


def _good_copy(path):
    return LAST_GOOD / path.relative_to(DATA_DIR) if path.is_relative_to(DATA_DIR) else None


def load_json(path, default):
    """The content of a data file. When it is damaged or gone (a power cut while writing), its last good copy is used."""
    copy = _good_copy(path)
    has_copy = copy is not None and copy.exists()
    if not path.exists() and not has_copy:
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, FileNotFoundError):
        if not has_copy:
            raise
        print(f"  {path.name} is damaged or missing: its last good copy is used")
        return json.loads(copy.read_text(encoding="utf-8"))


# Big data files are written without indentation (about 15% smaller for visitors); small ones stay readable.
READABLE = {"status.json", "predictions.json", "index.json"}


def write_json(path, obj):
    """Write the file, and after it the last good copy, so that one of the two is always whole."""
    text = (json.dumps(obj, ensure_ascii=False, indent=2) if path.name in READABLE
            else json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    _write_text(path, text)
    copy = _good_copy(path)
    if copy is not None and not os.environ.get("GITHUB_ACTIONS"):
        try:
            _write_text(copy, text)
        except OSError as e:
            print(f"  no copy of {path.name} was kept: {type(e).__name__}")


def _write_text(path, text):
    """Through a temporary file that is on the disk before it takes the place of the old one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    for attempt in range(20):  # Windows refuses to replace a file while the site is reading it: wait a moment
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.25)


def load_store():
    """Everything the collector works on, as one dict (incidents, advisories, status keys, state keys)."""
    if not INCIDENTS.exists() and LEGACY_DATA.exists():
        return _load_legacy()
    store = {"incidents": load_json(INCIDENTS, {"incidents": []}).get("incidents", []),
             "advisories": load_json(ADVISORIES, {"advisories": []}).get("advisories", [])}
    store.update(load_json(STATUS, {}))
    store.update(load_json(STATE, {"seen": {}}))
    return store


def save_store(store):
    """Write the store back into its separate files and refresh the archive index."""
    write_json(INCIDENTS, {"incidents": store.get("incidents", [])})
    write_json(ADVISORIES, {"advisories": store.get("advisories", [])})
    write_json(STATUS, {k: store[k] for k in STATUS_KEYS if k in store})
    write_json(STATE, {k: store[k] for k in STATE_KEYS if k in store})
    write_archive_index()


def _load_legacy():
    """Read the old layout (data.json, archive/ and predictions.json at the top) and move it into data/."""
    store = load_json(LEGACY_DATA, {"incidents": [], "seen": {}})
    if LEGACY_ARCHIVE.exists():
        for f in LEGACY_ARCHIVE.glob("*.json"):
            cards = load_json(f, {"incidents": []}).get("incidents", [])
            if cards:
                write_json(ARCHIVE_DIR / f.name, {"incidents": cards})
            f.unlink()
        LEGACY_ARCHIVE.rmdir()
    old_pred = ROOT / "predictions.json"
    if old_pred.exists():
        old_pred.replace(PREDICTIONS)
    save_store(store)
    LEGACY_DATA.unlink()
    return store


def archive_files():
    return sorted(f for f in ARCHIVE_DIR.glob("*.json") if re.fullmatch(r"\d{4}-\d{2}\.json", f.name))


def load_archive():
    """All archived cards, oldest month first."""
    return [c for f in archive_files() for c in load_json(f, {"incidents": []}).get("incidents", [])]


def status_kind(card):
    """Confirmed (2+ sources or checked), Claimed, or Reported: the same three kinds the site shows."""
    s = card.get("status") or ""
    if s == "Claimed":
        return "Claimed"
    return "Confirmed" if s.startswith("Confirmed") or s == "Verified" else "Reported"


def month_summary(cards):
    """Counts the dashboard needs for a whole month without downloading the month file. An attack counts once.
    n/kinds: every attack; nb/kinds_nb: without backfilled ones (the dashboard's backfill switch);
    countries: attacks per country."""
    cards = attacks.count_once(cards)
    out = {"n": len(cards), "nb": 0, "kinds": {}, "kinds_nb": {}, "countries": {}}
    for c in cards:
        k = status_kind(c)
        out["kinds"][k] = out["kinds"].get(k, 0) + 1
        if not c.get("backfill"):
            out["nb"] += 1
            out["kinds_nb"][k] = out["kinds_nb"].get(k, 0) + 1
        if c.get("country"):
            out["countries"][c["country"]] = out["countries"].get(c["country"], 0) + 1
    return out


def write_archive_index():
    """List the archive months that hold cards, with their counts, so the site loads only what it needs."""
    months = {}
    for f in archive_files():
        month = load_json(f, {"incidents": []})
        cards = month.get("incidents", [])
        if cards and month.get("attacks_marked_2") != len(cards):   # new cards in this month: find the attacks again
            attacks.mark(cards)
            month.pop("attacks_marked", None)   # the count of the first version
            write_json(f, {**month, "attacks_marked_2": len(cards)})
        if cards:
            months[f.stem] = month_summary(cards)
        else:
            f.unlink()  # an empty month file is never needed
    write_json(ARCHIVE_INDEX, {"months": months})


def archive_old(incidents, now):
    """Keep news published in the last KEEP_DAYS days in incidents.json.

    Older news goes to data/archive/YYYY-MM.json by PUBLISH month, not by the time it was collected.
    Items without a readable publish date always stay live (never archived by guess).
    """
    cutoff = now.astimezone(dt.timezone.utc) - dt.timedelta(days=KEEP_DAYS)
    keep, by_month = [], {}
    for x in incidents:
        pub = publish_date(x)
        if pub is None or pub >= cutoff:
            keep.append(x)
        else:
            by_month.setdefault(pub.strftime("%Y-%m"), []).append(x)
    for month, items in by_month.items():
        path = ARCHIVE_DIR / f"{month}.json"
        existing = load_json(path, {"incidents": []})
        titles = {x.get("title", "").lower() for x in existing["incidents"]}
        links = {x.get("source", "") for x in existing["incidents"]}
        for x in items:
            if x.get("title", "").lower() not in titles and x.get("source", "") not in links:
                existing["incidents"].append(x)
                titles.add(x.get("title", "").lower())  # also guards against repeats inside this batch
                links.add(x.get("source", ""))
        write_json(path, existing)
    return keep, sum(len(v) for v in by_month.values())


def load_seen(store, today):
    """Links already counted: {link id: first-seen date}. Older files stored full links in a list."""
    raw = store.get("seen", {})
    if isinstance(raw, list):
        return {link_id(u): today for u in raw}
    return dict(raw)


def known_ids(store):
    """Ids of every report on a stored card, live and archived, so none is counted twice."""
    ids = set()
    for card in store["incidents"] + load_archive():
        ids |= card_ids(card)
    return ids


def window_days(window):
    m = re.match(r"(\d+)d$", window.strip())
    return int(m.group(1)) if m else 2
