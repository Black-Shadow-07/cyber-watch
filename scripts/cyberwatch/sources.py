"""Where news comes from: RSS feeds, Google News searches, fetching and parsing feed items."""

import datetime as dt
import email.utils
import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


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
BD_QUERIES = ["Bangladesh cyberattack", "Bangladesh hackers", "Bangladesh data breach", "Dhaka cyberattack",
              "Bangladesh hacked", "Bangladesh website hacked", "Bangladesh ransomware", "Bangladesh Bank cyber",
              "bKash hack", "Nagad hack", "Bangladesh NID data leak", "Bangladesh phishing", "gov.bd hacked",
              "Bangladesh hacktivist", "Bangladesh malware", "Bangladesh cyber alert"]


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


def gn_url(query, window, hl="en-US", gl="US", ceid="US:en"):
    q = f"{query} when:{window}"
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": hl, "gl": gl, "ceid": ceid})


UA = {"User-Agent": "Mozilla/5.0 (cyber-watch collector)"}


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


def normal_date(pub, fallback):
    """Turn an RSS pubDate into a plain Dhaka date such as '06 Dec 2026'.

    `fallback` must itself be a plain date; a time-of-day text could not be read by the archive step.
    """
    try:
        d = email.utils.parsedate_to_datetime(pub)
        return d.astimezone(dt.timezone(dt.timedelta(hours=6))).strftime("%d %b %Y")
    except Exception:
        return fallback
