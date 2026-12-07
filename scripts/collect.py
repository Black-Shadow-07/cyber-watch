"""Cyber Watch collector.

Reads free cyber-news RSS feeds, keeps items that match government / military
keywords, skips items already stored in data.json, and appends new incidents.

Free: no API key needed. Runs on GitHub Actions three times a day.
"""

import datetime as dt
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data.json"
KEYWORDS_FILE = ROOT / "scripts" / "keywords.json"

FEEDS = [
    "https://www.bleepingcomputer.com/feed/",
    "https://feeds.feedburner.com/TheHackersNews",
    "https://dig.watch/feed/",
]

UA = {"User-Agent": "Mozilla/5.0 (cyber-watch collector)"}


def load_json(path, default):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_items(xml_bytes):
    root = ET.fromstring(xml_bytes)
    for item in root.iter("item"):
        yield {
            "title": clean(item.findtext("title")),
            "link": (item.findtext("link") or "").strip(),
            "summary": clean(item.findtext("description")),
            "pub": (item.findtext("pubDate") or "").strip(),
        }


def matches(item, keywords):
    text = (item["title"] + " " + item["summary"]).lower()
    return any(k.lower() in text for k in keywords)


def key_of(item):
    return item["link"] or item["title"]


def main():
    keywords = load_json(KEYWORDS_FILE, {}).get("keywords", [])
    store = load_json(DATA, {"incidents": [], "seen": []})
    seen = set(store.get("seen", []))

    new = []
    for feed in FEEDS:
        try:
            for item in parse_items(fetch(feed)):
                k = key_of(item)
                if not k or k in seen:
                    continue
                seen.add(k)
                if matches(item, keywords):
                    new.append(item)
        except Exception as e:  # keep going if one feed fails
            print(f"feed failed: {feed}: {e}", file=sys.stderr)

    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=6)))
    run_time = now.strftime("%d %b %Y, %H:%M (Dhaka)")

    for item in new:
        store["incidents"].insert(0, {
            "found_at": run_time,
            "title": item["title"],
            "source": item["link"],
            "summary": item["summary"][:400],
            "country": "",
            "target": "",
            "group": "",
            "impact": "",
        })

    store["seen"] = sorted(seen)[-2000:]
    store["last_run"] = run_time
    store["last_new_count"] = len(new)
    DATA.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"new items: {len(new)}")


if __name__ == "__main__":
    main()
