"""Cyber Watch collector.

Reads free cyber-news RSS feeds and Google News search feeds (English and
other languages), keeps items about cyber attacks anywhere in the world,
skips items already stored in data.json, translates the short fields of
non-English items into English with LibreTranslate, pulls out the key fields
(country, target, hacker group, impact) with simple rules, and appends new
incidents. Runs on GitHub Actions three times a day.

Optional: LIBRETRANSLATE_KEY (GitHub secret). Without it, non-English items
are kept in their original language and are not translated.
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

LT_URL = os.environ.get("LIBRETRANSLATE_URL", "https://libretranslate.com/translate")
LT_KEY = os.environ.get("LIBRETRANSLATE_KEY", "")
MAX_TRANSLATIONS = 80  # per run, so a burst of foreign news cannot run up many calls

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

# Google News search feeds (English). The first 14 are the original government/military searches (kept as a backup);
# the last 4 are general searches for all cyber attacks.
# The time window comes from the BACKFILL_WINDOW env var (set by the workflow); default is the last 2 days.
# Searches for Bangladesh. A headline from these must also name Bangladesh or a Bangladeshi city.
BD_QUERIES = ["Bangladesh cyberattack", "Bangladesh hackers", "Bangladesh data breach", "Dhaka cyberattack"]
BD_NAME_RE = re.compile(r"\b(Bangladesh\w*|Bangla|Dhaka|Chattogram|Chittagong|Khulna|Rajshahi|Sylhet|Barishal|Barisal|Rangpur|Mymensingh|Cumilla|Comilla|Narayanganj|Gazipur|Bogura|Bogra)\b", re.I)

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
    "cyberattack",
    "data breach",
    "ransomware attack",
    "hackers breach",
]

# Google News searches in other languages: (search words, Google hl, gl, ceid, language code).
# Each search uses words in its own language; results are translated to English before they are shown.
ML_QUERIES = [
    ("সাইবার হামলা", "bn", "BD", "BD:bn", "bn"),
    ("হ্যাক তথ্য ফাঁস", "bn", "BD", "BD:bn", "bn"),
    ("साइबर हमला", "hi", "IN", "IN:hi", "hi"),
    ("हैकिंग डेटा लीक", "hi", "IN", "IN:hi", "hi"),
    ("网络攻击", "zh-CN", "CN", "CN:zh-Hans", "zh"),
    ("黑客攻击 数据泄露", "zh-CN", "CN", "CN:zh-Hans", "zh"),
    ("サイバー攻撃", "ja", "JP", "JP:ja", "ja"),
    ("ハッキング 情報漏えい", "ja", "JP", "JP:ja", "ja"),
    ("هجوم سيبراني", "ar", "SA", "SA:ar", "ar"),
    ("اختراق تسريب بيانات", "ar", "SA", "SA:ar", "ar"),
    ("ciberataque", "es", "ES", "ES:es", "es"),
    ("hackeo filtración de datos", "es", "ES", "ES:es", "es"),
    ("cyberaanval", "nl", "NL", "NL:nl", "nl"),
    ("hack datalek", "nl", "NL", "NL:nl", "nl"),
]


def gn_url(query, window, hl="en-US", gl="US", ceid="US:en"):
    q = f"{query} when:{window}"
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": hl, "gl": gl, "ceid": ceid})


UA = {"User-Agent": "Mozilla/5.0 (cyber-watch collector)"}

COUNTRIES = [
    "Afghanistan", "Albania", "Algeria", "Argentina", "Armenia", "Australia", "Austria",
    "Azerbaijan", "Bangladesh", "Myanmar", "Belarus", "Belgium", "Brazil", "Bulgaria", "Canada", "Chile",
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

# Adjective forms ("Canadian" -> Canada), used when the country name itself is not in the text.
DEMONYMS = {
    "Burmese": "Myanmar", "Afghan": "Afghanistan", "Albanian": "Albania", "Algerian": "Algeria", "Argentine": "Argentina",
    "Armenian": "Armenia", "Australian": "Australia", "Austrian": "Austria", "Azerbaijani": "Azerbaijan",
    "Bangladeshi": "Bangladesh", "Belarusian": "Belarus", "Belgian": "Belgium", "Brazilian": "Brazil",
    "Bulgarian": "Bulgaria", "Canadian": "Canada", "Chilean": "Chile", "Chinese": "China",
    "Colombian": "Colombia", "Croatian": "Croatia", "Cypriot": "Cyprus", "Czech": "Czech Republic",
    "Danish": "Denmark", "Egyptian": "Egypt", "Estonian": "Estonia", "Finnish": "Finland",
    "French": "France", "German": "Germany", "Ghanaian": "Ghana", "Greek": "Greece",
    "Hungarian": "Hungary", "Indian": "India", "Indonesian": "Indonesia", "Iranian": "Iran",
    "Iraqi": "Iraq", "Irish": "Ireland", "Israeli": "Israel", "Italian": "Italy", "Japanese": "Japan",
    "Jordanian": "Jordan", "Kazakh": "Kazakhstan", "Kenyan": "Kenya", "Latvian": "Latvia",
    "Lebanese": "Lebanon", "Lithuanian": "Lithuania", "Malaysian": "Malaysia", "Mexican": "Mexico",
    "Moroccan": "Morocco", "Nepali": "Nepal", "Dutch": "Netherlands", "New Zealander": "New Zealand",
    "Nigerian": "Nigeria", "North Korean": "North Korea", "Norwegian": "Norway", "Pakistani": "Pakistan",
    "Filipino": "Philippines", "Polish": "Poland", "Portuguese": "Portugal", "Qatari": "Qatar",
    "Romanian": "Romania", "Russian": "Russia", "Saudi": "Saudi Arabia", "Serbian": "Serbia",
    "Singaporean": "Singapore", "Slovak": "Slovakia", "Slovenian": "Slovenia", "South African": "South Africa",
    "South Korean": "South Korea", "Spanish": "Spain", "Sri Lankan": "Sri Lanka", "Swedish": "Sweden",
    "Swiss": "Switzerland", "Syrian": "Syria", "Taiwanese": "Taiwan", "Thai": "Thailand",
    "Tunisian": "Tunisia", "Turkish": "Turkey", "Ukrainian": "Ukraine", "Emirati": "United Arab Emirates",
    "British": "United Kingdom", "American": "United States", "Vietnamese": "Vietnam", "Yemeni": "Yemen",
}

TARGET_PATTERNS = [
    r"(?:Ministry of [A-Z][\w ]{2,40})",
    r"(?:[A-Z][\w]+ Ministry)",
    r"(?:Department of [A-Z][\w ]{2,40})",
    r"(?:[A-Z][\w]+ (?:Army|Navy|Air Force|Police|Parliament|Senate))",
    r"(?:Defen[cs]e [A-Z][\w ]{2,30})",
    r"(?:National [A-Z][\w ]{2,40}(?:Agency|Authority|Service|Bank))",
    # Companies and organisations named right before a verb such as "probes", "hit by", "hacked".
    r"(?:[A-Z][\w&.-]+(?: [A-Z][\w&.-]+){0,2}) (?:probes|probing|investigates|investigating|hit by|hacked|breached|suffers|suffered)",
    r"(?:[A-Z][\w&.-]+(?: [A-Z][\w&.-]+){0,2}) (?:Hospital|Bank|University|Airlines|Airways|Railways|Telecom|Insurance|Electricity)",
]
# Names of companies and organisations, e.g. "Acme Corp", "Sonali Bank", "Dhaka Medical Hospital".
ORG_SUFFIX = r"(?:Inc|Ltd|Limited|Corp|Corporation|Bank|Hospital|University|Airlines|Telecom|Electric|Energy|Insurance|Pharma|Systems|Technologies|Motors)"
TARGET_PATTERNS += [
    r"(?:[A-Z][\w&.-]+(?: [A-Z][\w&.-]+){0,3}) " + ORG_SUFFIX + r"\b",
    r"(?:attack on|attacks on|attack against|breach at|breach of|hit|targets|targeted) (?:the )?([A-Z][\w&.-]+(?: [A-Z][\w&.-]+){0,3})",
]
# Sector words used when no organisation name is in the headline, so the sector can still be counted.
SECTOR_WORDS = {"hospital": "Hospital", "bank": "Bank", "university": "University", "airline": "Airline",
                "power grid": "Power grid", "water utility": "Water utility", "telecom": "Telecom"}
TARGET_EXCLUDE = {"The", "Hackers", "Hacker", "Ransomware", "Cyber", "Cyberattack", "US", "Police", "Army"}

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


# An English headline must contain one of these phrases to be kept (matched on the headline only).
STRONG_PHRASES = [
    "cyberattack", "cyber attack", "hacked", "breached", "data breach", "data breaches",
    "ransomware attack", "DDoS attack",
]
# If the headline contains one of these words, the item is dropped (non-cyber stories).
EXCLUDE_WORDS = [
    "sanctions", "lawmakers", "bill", "guidance", "warns",
    "drone", "airspace", "missile", "border", "troops",
    "airstrike", "warship", "submarine", "fighter jet",
    "military exercise",
]


def normal_date(pub, fallback):
    """Turn an RSS pubDate into a plain Dhaka date such as '06 Dec 2026'."""
    try:
        d = email.utils.parsedate_to_datetime(pub)
        return d.astimezone(dt.timezone(dt.timedelta(hours=6))).strftime("%d %b %Y")
    except Exception:
        return fallback


# "hacked" and "breached" alone are used in non-cyber stories ("hacked to death"), so they need a cyber word too.
WEAK_PHRASES = {"hacked", "breached"}
CYBER_CONTEXT_RE = re.compile(
    r"\b(hackers?|hacking|cyber\w*|ransomware|breach\w*|websites?|sites?|servers?|systems?|databases?|data|"
    r"accounts?|networks?|portals?|platforms?|pages?|channels?|telegram|facebook|emails?|phishing|malware|leaks?|leaked|"
    r"banks?|apps?|groups?|claims?|government|police|military|army|ministry|agencies?|cameras?|devices?|computers?|phones?|"
    r"securities|depository|telecom|hospitals?|universities|airline|airports?|post office|"
    r"television|tv|broadcasts?|department|corporation|company|firm|cloud|vendor)\b", re.I)
# Hacked used as a violent act or a non-cyber idiom
NON_CYBER_RE = re.compile(
    r"\bhacked (?:to death|to pieces|down|off|apart|up)\b|"
    r"\bhacked (?:with|using) (?:a |an |the )?(?:machete|axe|knife|sword|dao|stick|rod)\b|"
    r"\bbreached the (?:border|fence|wall|barrier)\b|"
    r"\b(?:killed|shot|stabbed|murdered|slain|machete)\b", re.I)


def is_attack(title):
    """True if an English headline names an attack and has no excluded word."""
    t = title.lower()
    if any(re.search(r"\b" + re.escape(w) + r"\b", t) for w in EXCLUDE_WORDS):
        return False
    if any(re.search(r"\b" + re.escape(p.lower()) + r"\b", t) for p in STRONG_PHRASES if p not in WEAK_PHRASES):
        return True
    weak = any(re.search(r"\b" + re.escape(p) + r"\b", t) for p in WEAK_PHRASES)
    if not weak or NON_CYBER_RE.search(title):
        return False
    # "got hacked", "been hacked" and "hacked by ..." describe a hack of a company or service
    if re.search(r"\b(?:been|got|was|were|has been|have been|hacked by)\b.{0,12}\b(?:hacked|breached)\b|\bhacked by\b", t):
        return True
    return bool(CYBER_CONTEXT_RE.search(title))


def translate(text, lang):
    """Translate one short text to English with LibreTranslate.

    Returns (text, translated). On any failure the original text comes back unchanged.
    """
    if not text or lang == "en":
        return text, False
    if not LT_KEY:
        return text, False
    body = {"q": text, "source": lang, "target": "en", "format": "text", "api_key": LT_KEY}
    try:
        req = urllib.request.Request(
            LT_URL, data=json.dumps(body).encode("utf-8"),
            headers={**UA, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            out = json.loads(r.read().decode("utf-8")).get("translatedText", "")
        return (out or text), bool(out)
    except Exception as e:
        print(f"translate failed ({lang}): {e}", file=sys.stderr)
        return text, False


def extract_fields(item):
    # Money amounts such as "US$80 million" must not be read as the country "US".
    text = re.sub(r"[A-Z]{0,3}\$\s?\d[\d,.]*", " ", item["title"] + ". " + item["summary"])
    country = next((c for c in COUNTRIES if re.search(r"\b" + re.escape(c) + r"\b", text)), "")
    if not country:
        country = next((DEMONYMS[d] for d in DEMONYMS if re.search(r"\b" + re.escape(d) + r"\b", text)), "")

    target = ""
    for pat in TARGET_PATTERNS:
        m = re.search(pat, text)
        if m:
            cand = re.split(r"\s+(?:in|on|of the|from|by)\s", m.group(0).strip())[0]
            cand = re.sub(r"\s+(?:probes|probing|investigates|investigating|hit by|hit|hacked|breached|suffers|suffered)$", "", cand).strip()
            if cand and cand.split()[0] in TARGET_EXCLUDE:
                cand = " ".join(cand.split()[1:]).strip()
            if cand and cand not in TARGET_EXCLUDE:
                target = cand
                break

    if not target:
        low = text.lower()
        target = next((label for word, label in SECTOR_WORDS.items() if re.search(r"\b" + word + r"\b", low)), "")

    group = ""
    for pat in GROUP_PATTERNS:
        m = re.search(pat, text)
        if m:
            group = m.group(1).strip()
            break

    return {
        "country": country,
        "target": target,
        "target_key": target,
        "group": group,
        "group_key": group,
        "impact": item["summary"][:300] or item["title"],
        "impact_key": next((w for w in IMPACT_WORDS if w.lower() in text.lower()), ""),
    }


# Words that appear in almost every attack headline; they do not tell two stories apart.
GENERIC_WORDS = set("""
cyber cyberattack cyberattacks attack attacks attacked attackers hack hacks hacked hacker hackers
hacking breach breaches breached data security cybersecurity ransomware group groups claims claim
says said new after over into from with that this have has been amid former its the and for
""".split())


def distinct_tokens(title):
    """Words of a headline that can tell one story from another."""
    return {w for w in re.findall(r"\w+", title.lower()) if len(w) > 2 and w not in GENERIC_WORDS}


def same_story(a, b):
    """Two headlines are one story when they share at least two distinctive words and most of them."""
    if not a or not b:
        return False
    common = len(a & b)
    return common >= 2 and common / len(a | b) >= 0.35


def card_links(card):
    links = list(card.get("sources") or [])
    if not links and card.get("source"):
        links = [card["source"]]
    return links


def source_total(card):
    return card.get("source_count") or max(1, len(card_links(card)))


def set_sources(card, links, total):
    card["sources"] = links[:3]
    card["source_count"] = total
    card["status"] = f"Confirmed by {total} sources" if total >= 2 else "Reported"


def add_link(card, link):
    """Attach one more source report to an existing card (one incident, up to 3 links shown)."""
    links = card_links(card)
    if link and link in links:
        return
    if link:
        links.append(link)
    set_sources(card, links, source_total(card) + (1 if link else 0))


def merge_card(keep, other):
    links = card_links(keep)
    for l in card_links(other):
        if l and l not in links:
            links.append(l)
    set_sources(keep, links, source_total(keep) + source_total(other))


def collapse(cards):
    """Merge cards that describe the same story. Oldest card stays; input and output are newest first."""
    kept = []
    kept_tokens = []
    by_title = {}
    for card in reversed(cards):  # oldest first
        t = card.get("title", "").lower()
        toks = distinct_tokens(card.get("title", ""))
        target = by_title.get(t)
        if target is None:
            for i, kt in enumerate(kept_tokens):
                if same_story(toks, kt):
                    target = kept[i]
                    break
        if target is None:
            kept.append(card)
            kept_tokens.append(toks)
            by_title[t] = card
        else:
            merge_card(target, card)
    return list(reversed(kept))


KEEP_DAYS = 90
ARCHIVE_DIR = ROOT / "archive"


def publish_date(x):
    """The news publish date (the card's 'date' field), or None when it is missing or unreadable."""
    try:
        return dt.datetime.strptime((x.get("date") or "").strip(), "%d %b %Y").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def archive_old(incidents, now):
    """Keep news published in the last KEEP_DAYS days in data.json.

    Older news goes to archive/YYYY-MM.json by PUBLISH month, not by the time it was collected.
    Items without a readable publish date always stay in data.json (never archived by guess).
    """
    cutoff = now.astimezone(dt.timezone.utc) - dt.timedelta(days=KEEP_DAYS)
    keep, by_month = [], {}
    for x in incidents:
        pub = publish_date(x)
        if pub is None or pub >= cutoff:
            keep.append(x)
        else:
            by_month.setdefault(pub.strftime("%Y-%m"), []).append(x)
    ARCHIVE_DIR.mkdir(exist_ok=True)
    for month, items in by_month.items():
        path = ARCHIVE_DIR / f"{month}.json"
        existing = load_json(path, {"incidents": []})
        titles = {x.get("title", "").lower() for x in existing["incidents"]}
        links = {x.get("source", "") for x in existing["incidents"]}
        for x in items:
            if x.get("title", "").lower() not in titles and x.get("source", "") not in links:
                existing["incidents"].append(x)
        path.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    return keep, sum(len(v) for v in by_month.values())


def main():
    store = load_json(DATA, {"incidents": [], "seen": []})
    seen = set(store.get("seen", []))

    window = os.environ.get("BACKFILL_WINDOW", "2d")
    feeds = [(u, "en") for u in FEEDS]
    feeds += [(gn_url(q, window), "en") for q in GN_QUERIES]
    bd_feeds = {gn_url(q, window) for q in BD_QUERIES}
    feeds += [(f, "en") for f in bd_feeds]
    # Non-English searches are paused until a translation service is chosen (see the project task list).
    new = []
    for feed, lang in feeds:
        try:
            for item in parse_items(fetch(feed)):
                # Google News titles end with " - Publisher"; drop that part for matching and storage.
                item["title"] = re.sub(r"\s+-\s+[^-]{2,60}$", "", item["title"]) if "news.google.com" in feed else item["title"]
                k = item["link"] or item["title"]
                if not k or k in seen:
                    continue
                seen.add(k)
                if lang == "en" and not is_attack(item["title"]):
                    continue
                if feed in bd_feeds and not BD_NAME_RE.search(item["title"]):
                    continue
                # Non-English items come from a search in their own language, so they are kept here
                # and checked after translation.
                item["lang"] = lang
                new.append(item)
        except Exception as e:  # keep going if one feed fails
            print(f"feed failed: {feed[:80]}: {e}", file=sys.stderr)

    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=6)))
    run_time = now.strftime("%d %b %Y, %H:%M (Dhaka)")

    # Older items left in "pending" by earlier runs are moved to the page as well.
    store["incidents"] = [x for x in store["incidents"] if x.get("title")]
    for old in store.pop("pending", []):
        if is_attack(old.get("title", "")):
            new.insert(0, {"title": old["title"], "link": old.get("source", ""), "summary": old.get("impact", ""), "pub": "", "_date": old.get("date", ""), "lang": "en"})

    # Translate the short fields of non-English items (headline and first 300 characters of the summary).
    translated = 0
    attempted = 0
    for item in new:
        if item.get("lang", "en") == "en" or attempted >= MAX_TRANSLATIONS:
            continue
        attempted += 1
        orig = item["title"]
        item["title"], ok1 = translate(orig, item["lang"])
        item["summary"], ok2 = translate(item["summary"][:300], item["lang"])
        if ok1:
            item["orig_title"] = orig  # only when the headline really was translated
        translated += 1 if (ok1 or ok2) else 0

    # Merge duplicates already stored (one card per incident, up to 3 links each).
    store["incidents"] = collapse(store["incidents"])

    fresh = []
    for item in new:
        # After translation, the same story in another language may now match a card.
        # Look in this run's new cards first, then in the newest stored cards.
        t = item["title"].lower()
        toks = distinct_tokens(item["title"])
        card = None
        for c in fresh + store["incidents"][:400]:
            if c.get("title", "").lower() == t or same_story(toks, distinct_tokens(c.get("title", ""))):
                card = c
                break
        if card is not None:
            add_link(card, item["link"])
            continue
        fields = extract_fields(item)
        rec = {
            "found_at": run_time,
            "found_iso": now.astimezone(dt.timezone.utc).isoformat(),
            "date": item.get("_date") or normal_date(item["pub"], run_time),
            "title": item["title"],
            "source": item["link"],
            "sources": [item["link"]] if item["link"] else [],
            "source_count": 1,
            "status": "Reported",
            "lang": item.get("lang", "en"),
            **fields,
        }
        if item.get("orig_title"):
            rec["orig_title"] = item["orig_title"]
        fresh.append(rec)

    store["incidents"] = fresh + store["incidents"]
    # Archive after the new items are added, so older backfill items go to archive/ in the same run.
    store["incidents"], archived = archive_old(store["incidents"], now)
    if archived:
        print(f"archived {archived} older incidents")
    store["seen"] = sorted(seen)[-2000:]
    store["last_run"] = run_time
    store["runs"] = (store.get("runs", []) + [now.astimezone(dt.timezone.utc).isoformat()])[-200:]
    store["last_new_count"] = len(fresh)
    DATA.write_text(json.dumps(store, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"new incidents added: {len(fresh)} (translated: {translated})")


if __name__ == "__main__":
    main()
