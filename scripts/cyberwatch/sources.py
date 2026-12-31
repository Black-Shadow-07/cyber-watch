"""Where news comes from: RSS feeds, Google News searches, fetching and parsing feed items."""

import datetime as dt
import email.utils
import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

from .net import read_all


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
# Searches for Bangladesh. A headline from these must also name Bangladesh or a Bangladeshi city, or come from
# a Bangladeshi publisher (their headlines often name only the agency, e.g. "NCTB website hacked, data deleted").
BD_QUERIES = ["Bangladesh cyberattack", "Bangladesh hackers", "Bangladesh data breach", "Dhaka cyberattack",
              "Bangladesh hacked", "Bangladesh website hacked", "Bangladesh ransomware", "Bangladesh Bank cyber",
              "bKash hack", "Nagad hack", "Bangladesh NID data leak", "Bangladesh phishing", "gov.bd hacked",
              "Bangladesh hacktivist", "Bangladesh malware", "Bangladesh cyber alert",
              "NCTB hacked", "National Savings cyberattack", "BTCL hacked", "Bangladesh Computer Council cyber"]

# Bangladeshi news publishers, as Google News names them after " - " in a headline (lower case).
BD_PUBLISHERS = {
    "daily sun", "new age bd", "new age", "the daily star", "daily star", "prothom alo", "prothom alo english",
    "bdnews24.com", "bdnews24", "the business standard", "tbs news", "the financial express",
    "financial express", "thefinancialexpress.com.bd", "dhaka tribune", "daily observer", "the daily observer",
    "dainik shiksha", "jagonews24", "jagonews24.com", "the daily ittefaq", "ittefaq", "kaler kantho", "samakal",
    "jugantor", "bss", "bangladesh sangbad sangstha", "unb", "united news of bangladesh", "bangladesh post",
    "the bangladesh post", "risingbd", "risingbd.com", "dhaka post", "banglanews24", "banglanews24.com",
    "somoy news", "channel 24", "ntv", "the daily messenger", "daily messenger", "the asian age",
    "daily asian age", "daily industry", "the daily industry", "news bangla 24", "bangla tribune",
    "dhakatribune.com", "bdnews24 english", "techshohor", "the daily new nation", "new nation",
}


MAX_TITLE = 200


def tidy_title(title):
    """A headline, not a social post: no links, no "Publisher. . " lead-in, at most about 200 characters.

    Some feeds send a whole post as the title ("The New York Times. . A New York Times investigation found
    ... https://nytimes.visitlink.me/x"). Keep the first sentence when it is that long.
    """
    t = re.split(r"\s*(?:https?://|www\.)\S*", title or "", maxsplit=1)[0]
    t = re.sub(r"^[^.!?]{2,40}\.\s*\.\s+(?=[A-Z])", "", t)  # "The New York Times. . " / "DW News. . "
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= MAX_TITLE:
        return t
    m = re.search(r"^(.{40,%d}?(?<![A-Z.])[.!?])\s+(?=[A-Z])" % MAX_TITLE, t)  # not "A.I." or "U.S."
    if m:
        return m.group(1)
    return t[:MAX_TITLE].rsplit(" ", 1)[0].rstrip(",;:—-") + "…"


def bangladeshi_publisher(name, link=""):
    """True for a Bangladeshi news site, by its Google News name or a .bd web address."""
    host = urllib.parse.urlparse(link or "").netloc.lower()
    return (name or "").strip().lower() in BD_PUBLISHERS or host.endswith(".bd")


# Searches for Myanmar. A headline from these must also name Myanmar or a Myanmar city.
MM_QUERIES = ["Myanmar cyberattack", "Myanmar hackers", "Myanmar data breach", "Myanmar website hacked"]


# Warnings from authorities (FBI, CISA, NCSC, CERT-In, BGD e-GOV CIRT). Items from these feeds are never
# counted as incidents; the headline classifier decides whether they are an advisory.
ADVISORY_QUERIES = ["FBI warns cyber", "CISA warns", "CISA advisory", "NCSC warns cyber", "CERT-In advisory",
                    "BGD e-GOV CIRT", "Bangladesh cyber security advisory", "cyber security alert government"]


ADVISORY_FEEDS = []  # cirt.gov.bd has no RSS feed (404 on 10 Dec 2026); it is searched through Google News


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


# Military and intelligence bodies by name, for the Military & intelligence part of the Risk Forecast
_ACT = "(hacked OR cyberattack OR breach OR leak)"
MIL_QUERIES = [
    f'(DGFI OR "Bangladesh Army" OR "Bangladesh Navy" OR "Bangladesh Air Force" OR "Bangladesh armed forces") {_ACT}',
    f'("Indian Army" OR "Indian Navy" OR DRDO OR "Pakistan Army" OR "Pakistani military") {_ACT}',
    f'("Myanmar military" OR Tatmadaw OR "Chinese military" OR "People\'s Liberation Army") {_ACT}',
    f'("Cyber Command" OR Pentagon OR "National Security Agency" OR CIA) {_ACT}',
    f'(FSB OR GRU OR SVR OR Mossad OR "Unit 8200" OR MI6 OR GCHQ) {_ACT}',
    f'("defence ministry" OR "defense ministry" OR "armed forces" OR "intelligence agency") {_ACT}',
]


def month_windows(spec):
    """"2026-01..2026-09" or "2026-03" -> ["month:2026-01", ...]: one search window per calendar month."""
    m = re.fullmatch(r"\s*(\d{4})-(\d{2})(?:\s*\.\.\s*(\d{4})-(\d{2}))?\s*", spec or "")
    if not m:
        return []
    y, mo = int(m.group(1)), int(m.group(2))
    y2, mo2 = (int(m.group(3)), int(m.group(4))) if m.group(3) else (y, mo)
    out = []
    while (y, mo) <= (y2, mo2):
        out.append(f"month:{y}-{mo:02d}")
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    return out


def gn_url(query, window, hl="en-US", gl="US", ceid="US:en"):
    """Google News search. window is "2d" (last 2 days) or "month:2026-03" (that calendar month only)
    or "day:2026-12-25" (that day only; Google lists at most 100 items per search, so a day at a time finds far more)."""
    if window.startswith("day:"):
        day = dt.date.fromisoformat(window[4:])
        return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": f"{query} after:{day} before:{day + dt.timedelta(days=1)}", "hl": hl, "gl": gl, "ceid": ceid})
    if window.startswith("month:"):
        y, mo = map(int, window[6:].split("-"))
        nxt = f"{y + 1}-01-01" if mo == 12 else f"{y}-{mo + 1:02d}-01"
        q = f"{query} after:{y}-{mo:02d}-01 before:{nxt}"
    else:
        q = f"{query} when:{window}"
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": hl, "gl": gl, "ceid": ceid})


UA = {"User-Agent": "Mozilla/5.0 (cyber-watch collector)"}
MAX_FEED_BYTES = 10_000_000  # a feed is a few hundred KB; this only stops a broken or hostile server


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return read_all(r, MAX_FEED_BYTES, 60)


def web_link(link):
    """Keep only http(s) links: the site shows them as clickable links, so "javascript:" and the like are dropped."""
    link = (link or "").strip()
    return link if urllib.parse.urlparse(link).scheme in ("http", "https") else ""


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _items(xml_bytes):
    """The <item> elements of a feed. When one broken item spoils the whole file (it happens with a few
    sites now and then), the items are read one by one and only the broken ones are skipped."""
    try:
        return list(ET.fromstring(xml_bytes).iter("item"))
    except ET.ParseError:
        text = xml_bytes.decode("utf-8", "replace")
        namespaces = " ".join(re.findall(r'xmlns:\w+="[^"]*"', text[:3000]))
        items = []
        for chunk in re.findall(r"<item\b.*?</item>", text, re.S):
            try:
                items.append(ET.fromstring(f"<rss {namespaces}>{chunk}</rss>").find("item"))
            except ET.ParseError:
                continue
        return items


def parse_items(xml_bytes):
    for item in _items(xml_bytes):
        yield {
            "title": clean(item.findtext("title")),
            "link": web_link(item.findtext("link")),
            "summary": clean(item.findtext("description")),
            "pub": (item.findtext("pubDate") or "").strip(),
            "body": next((clean(c.text) for c in item if c.tag.endswith("}encoded") and c.text), ""),
        }


def normal_date(pub, fallback):
    """Turn an RSS pubDate into a plain Dhaka date such as '06 Dec 2026'.

    `fallback` must itself be a plain date; a time-of-day text could not be read by the archive step.
    """
    try:
        d = email.utils.parsedate_to_datetime(pub)
        return d.astimezone(dt.timezone(dt.timedelta(hours=6))).strftime("%d %b %Y")
    except Exception:
        return fallback


# Readable names of the RSS sites; other sites show their address without "www.".
SITE_NAMES = {"bleepingcomputer.com": "BleepingComputer", "feeds.feedburner.com": "The Hacker News",
              "thehackernews.com": "The Hacker News", "dig.watch": "Dig.watch", "therecord.media": "The Record",
              "securityweek.com": "SecurityWeek", "hackread.com": "Hackread", "cyberscoop.com": "CyberScoop",
              "darkreading.com": "Dark Reading", "krebsonsecurity.com": "Krebs on Security",
              "cybersecuritydive.com": "Cybersecurity Dive", "nytimes.com": "The New York Times"}


def publisher_of(link):
    host = urllib.parse.urlparse(link or "").netloc.lower().removeprefix("www.")
    return SITE_NAMES.get(host, host if host and host != "news.google.com" else "")
