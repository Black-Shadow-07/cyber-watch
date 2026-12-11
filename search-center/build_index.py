"""Build the search database from the collected data.

Reads:  data/incidents.json  and  data/archive/YYYY-MM.json  (all monthly archive files)
Writes: search-center/search.db  (SQLite, one file, no server needed)

Run from anywhere:
    python search-center/build_index.py  [path-to-repo]
The database is rebuilt from scratch each time, so running it again is safe.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import sqlite3
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(HERE)
DB_PATH = os.path.join(HERE, "search.db")

SCHEMA = """
CREATE TABLE incidents (
    id          TEXT PRIMARY KEY,
    date_iso    TEXT,            -- YYYY-MM-DD, used for date filters
    date_text   TEXT,            -- as collected, for display
    title       TEXT NOT NULL,
    country     TEXT,
    attacker    TEXT,
    group_name  TEXT,
    target      TEXT,
    impact      TEXT,
    status      TEXT,
    lang        TEXT,
    source_url  TEXT,
    sources     TEXT,            -- JSON list of links
    body        TEXT,            -- article text from the vault (empty when not readable)
    search_text TEXT NOT NULL    -- lower-case joined text used for matching
);
CREATE INDEX idx_date ON incidents(date_iso);
CREATE INDEX idx_country ON incidents(country);
"""


def norm(text: str) -> str:
    """Lower-case, ASCII digits, zero-width characters removed."""
    text = (text or "").translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789"))
    text = re.sub(r"[​-‏⁠﻿]", "", text)
    return text.lower().strip()


def parse_date(text: str, fallback: str) -> str:
    """Turn '10 Dec 2026' into '2026-12-10'. Uses the fallback (found time) when missing."""
    for candidate in (text, fallback):
        if not candidate:
            continue
        for fmt in ("%d %b %Y", "%d %B %Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(candidate.strip(), fmt).strftime("%Y-%m-%d")
            except ValueError:
                pass
        m = re.match(r"(\d{4}-\d{2}-\d{2})", candidate)
        if m:
            return m.group(1)
    return ""


def load_records() -> list[dict]:
    records = []
    main = os.path.join(REPO, "data", "incidents.json")
    if os.path.exists(main):
        records += json.load(open(main, encoding="utf-8")).get("incidents", [])
    for path in sorted(glob.glob(os.path.join(REPO, "data", "archive", "20*.json"))):
        records += json.load(open(path, encoding="utf-8")).get("incidents", [])
    return records


def record_id(rec: dict) -> str:
    key = "|".join([norm(rec.get("title", "")), rec.get("date", ""), rec.get("source", "")])
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def main() -> None:
    records = load_records()
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)

    from vault import load_bodies  # article text saved by vault.py, keyed by record id
    bodies = load_bodies()

    seen = set()
    rows = []
    for rec in records:
        title = (rec.get("title") or "").strip()
        if not title:
            continue
        rid = record_id(rec)
        if rid in seen:  # same story collected twice (main file and archive)
            continue
        seen.add(rid)
        sources = rec.get("sources") or ([rec["source"]] if rec.get("source") else [])
        source_names = " ".join(str(v) for v in (rec.get("source_names") or {}).values())
        body = bodies.get(rid, "")
        # Publisher names (e.g. "Canadian Press") are NOT searched, so "Canada" finds Canada stories only.
        text_parts = [title, rec.get("country", ""), rec.get("attacker", ""), rec.get("group", ""),
                      rec.get("target", ""), rec.get("impact", ""), body]
        rows.append((
            rid,
            parse_date(rec.get("date", ""), rec.get("found_iso", "")),
            rec.get("date", ""),
            title,
            rec.get("country", ""),
            rec.get("attacker", ""),
            rec.get("group", ""),
            rec.get("target", ""),
            rec.get("impact", ""),
            rec.get("status", ""),
            rec.get("lang", ""),
            rec.get("source", ""),
            json.dumps(sources, ensure_ascii=False),
            body,
            norm(" | ".join(text_parts)),
        ))

    con.executemany("INSERT INTO incidents VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    count = con.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
    con.close()
    print(f"search.db তৈরি হয়েছে: {count} টি ঘটনা ({len(records) - count} টি ডুপ্লিকেট বা খালি বাদ)")


if __name__ == "__main__":
    main()
