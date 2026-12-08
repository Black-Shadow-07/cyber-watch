"""Cyber Watch collector.

Reads free cyber-news RSS feeds, keeps items that match government / military
keywords, skips items already stored in data.json, pulls out the key fields
(country, target, hacker group, impact) with simple rules, and appends new
incidents. No API key needed. Runs on GitHub Actions three times a day.
"""

import datetime as dt
import email.utils
import html
import json
import re
import sys
import os
import urllib.parse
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
    "https://therecord.media/feed/",
    "https://www.securityweek.com/feed/",
    "https://hackread.com/feed/",
    "https://cyberscoop.com/feed/",
    "https://www.darkreading.com/rss.xml",
    "https://krebsonsecurity.com/feed/",
    "https://www.cybersecuritydive.com/feeds/news/",
    "https://www.nytimes.com/svc/collections/v1/publish/https://www.nytimes.com/spotlight/cybersecurity/rss.xml",
]

# Google News search feeds catch stories from many publishers in one place.
# The time window comes from the BACKFILL_WINDOW env var (set by the workflow); default is the last 2 days.
GN_QUERIES = [
    "government cyberattack",
    "ministry hacked",
    "military cyberattack",
    "defence ministry hackers",
    "government website hacked",
    "hackers target government",
    "army hacked",
    "navy cyberattack",
    "air force hackers",
    "Bangladesh government hackers",
    "India government website hacked",
    "Pakistan government hackers",
    "Ukraine government cyberattack",
    "Ukraine military hackers",
]

def gn_url(query, window):
    q = f"{query} when:{window}"
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"})

UA = {"User-Agent": "Mozilla/5.0 (cyber-watch collector)"}

COUNTRIES = [
    "Afghanistan", "Albania", "Algeria", "Argentina", "Armenia", "Australia", "Austria",
    "Azerbaijan", "Bangladesh", "Belarus", "Belgium", "Brazil", "Bulgaria", "Canada", "Chile",
    "China", "Colombia", "Croatia", "Cyprus", "Czech Republic", "Denmark", "Egypt", "Estonia",
    "Finland", "France", "Georgia", "Germany", "Ghana", "Greece", "Hungary", "India",
    "Indonesia", "Iran", "Iraq", "Ireland", "Israel", "Italy", "Japan", "Jordan", "Kenya",
    "Latvia", "Lebanon", "Lithuania", "Malaysia", "Mexico", "Moldova", "Morocco", "Nepal",
    "Netherlands", "New Zealand", "Nigeria", "North Korea", "Norway", "Pakistan", "Philippines",
    "Poland", "Portugal", "Qatar", "Romania", "Russia", "Saudi Arabia", "Serbia", "Singapore",
    "Slovakia", "Slovenia", "South Africa", "South Korea", "Spain", "Sri Lanka", "Sweden",
    "Switzerland", "Syria", "Taiwan", "Thailand", "Tunisia", "Turkey", "Ukraine",
    "United Arab Emirates", "United Kingdom", "UK", "United States", "US", "USA", "Vietnam",
    "Yemen",
]

TARGET_PATTERNS = [
    r"(?:Ministry of [A-Z][\w ]{2,40})",
    r"(?:[A-Z][\w]+ Ministry)",
    r"(?:Department of [A-Z][\w ]{2,40})",
    r"(?:[A-Z][\w]+ (?:Army|Navy|Air Force|Police|Parliament|Senate))",
    r"(?:Defen[cs]e [A-Z][\w ]{2,30})",
    r"(?:National [A-Z][\w ]{2,40}(?:Agency|Authority|Service|Bank))",
]

GROUP_PATTERNS = [
    r"\b((?!The\b)[A-Z][\w-]+(?: [A-Z][\w-]+)? (?:group|Group|gang|Gang|team|Team))\b",
    r"\b(?:by|from) (?:the )?([A-Z][\w-]{2,30})\b(?! (?:hackers|group))",
]

IMPACT_WORDS = [
    "offline", "down", "leak", "leaked", "breach", "breached", "stolen", "wiped",
    "ransomware", "defaced", "disrupted", "outage", "exposed", "encrypted", "DDoS",
]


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


ATTACK_WORDS = [
    "hack", "breach", "attack", "ransomware", "cyberattack", "cyber attack", "leak",
    "ddos", "defac", "intrusion", "compromis", "malware", "espionage",
]


def normal_date(pub, fallback):
    """Turn an RSS pubDate into a plain Dhaka date such as '06 Dec 2026'."""
    try:
        d = email.utils.parsedate_to_datetime(pub)
        return d.astimezone(dt.timezone(dt.timedelta(hours=6))).strftime("%d %b %Y")
    except Exception:
        return fallback


def matches(item, keywords):
    """Keep an item only if it has both an attack word and a government/military target word."""
    text = (item["title"] + " " + item["summary"]).lower()
    has_attack = any(w in text for w in ATTACK_WORDS)
    has_target = any(k.lower() in text for k in keywords)
    return has_attack and has_target


def extract_fields(item):
    text = item["title"] + ". " + item["summary"]
    country = next((c for c in COUNTRIES if re.search(r"\b" + re.escape(c) + r"\b", text)), "")

    target = ""
    for pat in TARGET_PATTERNS:
        m = re.search(pat, text)
        if m:
            target = re.split(r"\s+(?:in|on|of the|from|by)\s", m.group(0).strip())[0]
            break

    group = ""
    for pat in GROUP_PATTERNS:
        m = re.search(pat, text)
        if m:
            group = m.group(1).strip()
            break

    impact_key = ""
    sentence = next((s for s in re.split(r"(?<=[.!?])\s+", text) if any(w.lower() in s.lower() for w in IMPACT_WORDS)), "")
    if sentence:
        impact_key = sentence.strip()[:80]

    return {
        "country": country,
        "target": target,
        "target_key": target,
        "group": group,
        "group_key": group,
        "impact": item["summary"][:300] or item["title"],
        "impact_key": next((w for w in IMPACT_WORDS if w.lower() in text.lower()), ""),
    }


def main():
    keywords = load_json(KEYWORDS_FILE, {}).get("keywords", [])
    store = load_json(DATA, {"incidents": [], "seen": []})
    seen = set(store.get("seen", []))

    window = os.environ.get("BACKFILL_WINDOW", "2d")
    feeds = FEEDS + [gn_url(q, window) for q in GN_QUERIES]
    known_titles = {x.get("title", "").lower() for x in store["incidents"]}

    new = []
    for feed in feeds:
        try:
            for item in parse_items(fetch(feed)):
                # Google News titles end with " - Publisher"; drop that part for matching and storage.
                item["title"] = re.sub(r"\s+-\s+[^-]{2,60}$", "", item["title"]) if "news.google.com" in feed else item["title"]
                k = item["link"] or item["title"]
                if not k or k in seen or item["title"].lower() in known_titles:
                    continue
                seen.add(k)
                known_titles.add(item["title"].lower())
                if matches(item, keywords):
                    new.append(item)
        except Exception as e:  # keep going if one feed fails
            print(f"feed failed: {feed[:80]}: {e}", file=sys.stderr)

    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=6)))
    run_time = now.strftime("%d %b %Y, %H:%M (Dhaka)")

    # New matched items go straight onto the page (top of the list).
    # Older items left in "pending" by earlier runs are checked against the same filter and moved too.
    store["incidents"] = [x for x in store["incidents"] if x.get("title")]
    for old in store.pop("pending", []):
        if matches({"title": old.get("title", ""), "summary": old.get("impact", "")}, keywords):
            new.insert(0, {"title": old["title"], "link": old.get("source", ""), "summary": old.get("impact", ""), "pub": "", "_date": old.get("date", "")})
    fresh = []
    for item in new:
        fields = extract_fields(item)
        fresh.append({
            "found_at": run_time,
            "found_iso": now.astimezone(dt.timezone.utc).isoformat(),
            "date": item.get("_date") or normal_date(item["pub"], run_time),
            "title": item["title"],
            "source": item["link"],
            **fields,
        })
    store["incidents"] = fresh + store["incidents"]

    store["seen"] = sorted(seen)[-2000:]
    store["last_run"] = run_time
    store["runs"] = (store.get("runs", []) + [now.astimezone(dt.timezone.utc).isoformat()])[-200:]
    store["last_new_count"] = len(fresh)
    DATA.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"new incidents added: {len(fresh)}")


if __name__ == "__main__":
    main()
