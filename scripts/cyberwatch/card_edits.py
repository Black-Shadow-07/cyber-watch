"""Corrections made by hand with the Edit button (local admin site only).

They are kept in local_data/card_edits.json, apart from the cards, so the next collection, a merge or the AI never
loses them: the collector puts them on the cards at the end of every run, and the page puts them on at once."""
import datetime as dt
import json
import os
import tempfile
import threading
import time
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "local_data" / "card_edits.json"
LIMITS = {"country": 60, "target": 160, "group": 120, "attacker": 160, "impact": 600}
STATUSES = {"Reported", "Claimed", "Verified"}
_LOCK = threading.Lock()


def key_of(card):
    return (card.get("source") or "") + "|" + (card.get("title") or "")


def load(path=None):
    """{card key: {"fields": {...}, "at": time}}. A missing or damaged file is no edits."""
    try:
        data = json.loads(Path(path or FILE).read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if isinstance(v, dict) and isinstance(v.get("fields"), dict)}
    except (OSError, ValueError, AttributeError):
        return {}


def clean(fields):
    if not isinstance(fields, dict) or not fields:
        raise ValueError("Nothing was changed.")
    out = {}
    for name, value in fields.items():
        if name == "status":
            if value not in STATUSES:
                raise ValueError("Choose a status from the list.")
            out[name] = value
        elif name not in LIMITS or not isinstance(value, str):
            raise ValueError("This field cannot be edited.")
        else:
            value = " ".join(value.split())
            if len(value) > LIMITS[name]:
                raise ValueError(f"{name.capitalize()} is too long: {LIMITS[name]} letters at most.")
            out[name] = value
    return out


def _write(data, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".edits-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        for attempt in range(10):   # Windows refuses to replace a file that is open at that moment
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.1)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def save(key, fields, path=None):
    """Add the changed fields to the card's edits."""
    if not isinstance(key, str) or not 3 < len(key) < 4000 or "|" not in key:
        raise ValueError("The card was not found.")
    fields, path = clean(fields), Path(path or FILE)
    with _LOCK:
        data = load(path)
        old = data.get(key, {}).get("fields", {})
        data[key] = {"fields": {**old, **fields}, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        _write(data, path)
    return data


def apply(cards, path=None):
    """Put the edits on the cards. Returns how many cards have one."""
    edits, n = load(path), 0
    if not edits:
        return 0
    for c in cards:
        e = edits.get(key_of(c))
        if e:
            c.update(e["fields"])
            for name in ("target", "group", "impact"):   # the coloured words belonged to the old text
                if name in e["fields"]:
                    c[name + "_key"] = e["fields"][name] if name != "impact" else ""
            if "country" in e["fields"]:
                c.pop("country_likely", None)
            c["edited"] = True
            n += 1
    return n
