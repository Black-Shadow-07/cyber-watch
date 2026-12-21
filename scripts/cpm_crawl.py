#!/usr/bin/env python3
"""CPM crawler: reads each portal's news page.

- data/cpm.json: the top 5 headlines per portal (display), plus each country's
  Bangladesh coverage: the latest items from the archive (or nothing = "Not found").
- data/cpm_archive.json: every headline seen on a portal's page, kept for ARCHIVE_DAYS
  days, so a story does not vanish when it leaves the top 5.

Standard library only. A portal that blocks us, times out or has no URL yet is recorded
with its status; one failing portal never stops the others.
"""
import json
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "cpm.json"
ARCHIVE = ROOT / "data" / "cpm_archive.json"
DHAKA = timezone(timedelta(hours=6))
ARCHIVE_DAYS = 30      # archive keeps this many days, then drops older items (size limit for GitHub)
MAX_SCAN = 60          # headlines read per portal page for the archive (display still uses TOP_N)
BD_COVERAGE_MAX = 10   # newest Bangladesh coverage items shown per country
UA = "Mozilla/5.0 (X11; Linux x86_64) CyberWatchCPM/1.0"
TIMEOUT = 25
MAX_BYTES = 5_000_000  # a news home page is well under this; stops a broken server from filling memory
WORKERS = 8            # portals read at the same time (each is a different website)
TOP_N = 5
MIN_TITLE_CHARS = 25
BD_RE = re.compile(r"bangladesh|বাংলাদেশ|dhaka|ঢাকা", re.I)
CITY_RE = re.compile(r"dhaka|ঢাকা", re.I)
# A capitalised word right before "Dhaka" is usually a person's name (e.g. "Rina Dhaka"),
# unless it is a common English word that comes before a place name ("in Dhaka").
PLACE_BEFORE = {"in", "of", "from", "at", "to", "near", "across", "inside", "outside", "and", "for", "about", "over", "after", "before", "into", "on", "the"}


def mentions_bangladesh(text):
    """True if the headline is about Bangladesh. Skips "Dhaka" used as a person's name."""
    if re.search(r"bangladesh|বাংলাদেশ", text, re.I):
        return True
    for m in CITY_RE.finditer(text):
        prev = re.search(r"([A-Za-z]+)\s+$", text[:m.start()])
        if prev is None or prev.group(1).lower() in PLACE_BEFORE or prev.group(1).islower():
            return True
        if not prev.group(1)[0].isupper():
            return True
    return False

# country code -> list of (portal name shown on the page, news page URL or None if not set yet)
SOURCES = {
    "BD": [("Prothom Alo", "https://www.prothomalo.com/"), ("The Daily Star", "https://www.thedailystar.net/"), ("bdnews24.com", "https://bdnews24.com/"), ("The Business Standard", "https://www.tbsnews.net/"), ("The Financial Express", "https://thefinancialexpress.com.bd/")],
    "IN": [("Times of India", "https://timesofindia.indiatimes.com/"), ("The Hindu", "https://www.thehindu.com/"), ("Hindustan Times", "https://www.hindustantimes.com/"), ("The Indian Express", "https://indianexpress.com/"), ("The Print", "https://theprint.in/")],
    "PK": [("Dawn", "https://www.dawn.com/"), ("The News International", "https://www.thenews.com.pk/"), ("Geo News", "https://www.geo.tv/"), ("Express Tribune", "https://tribune.com.pk/"), ("Samaa", "https://www.samaa.tv/")],
    "CN": [("Xinhua", "https://english.news.cn/"), ("CGTN", "https://www.cgtn.com/"), ("South China Morning Post", "https://www.scmp.com/"), ("China Daily", "https://www.chinadaily.com.cn/"), ("Global Times", "https://www.globaltimes.cn/")],
    "MM": [("The Irrawaddy", "https://www.irrawaddy.com/"), ("Myanmar Now", "https://myanmar-now.org/"), ("DVB", "https://english.dvb.no/"), ("Eleven Myanmar", "https://elevenmyanmar.com/"), ("Global New Light of Myanmar", "https://www.gnlm.com.mm/")],
    "NP": [("The Kathmandu Post", "https://kathmandupost.com/"), ("The Himalayan Times", "https://thehimalayantimes.com/"), ("Republica", "https://myrepublica.nagariknetwork.com/"), ("Onlinekhabar English", "https://english.onlinekhabar.com/"), ("Nepali Times", "https://www.nepalitimes.com/")],
    "LK": [("Daily Mirror", "https://www.dailymirror.lk/"), ("Daily FT", "https://www.ft.lk/"), ("The Island", "https://island.lk/"), ("Sunday Times Sri Lanka", "https://www.sundaytimes.lk/"), ("Ada Derana", "https://www.adaderana.lk/")],
    "US": [("CNN", "https://edition.cnn.com/"), ("NBC News", "https://www.nbcnews.com/"), ("LA Times", "https://www.latimes.com/"), ("Newsweek", "https://www.newsweek.com/")],
    "GB": [("BBC News", "https://www.bbc.com/news"), ("The Guardian", "https://www.theguardian.com/international"), ("The Independent", "https://www.independent.co.uk/"), ("Evening Standard", "https://www.standard.co.uk/"), ("Daily Mail", "https://www.dailymail.co.uk/")],
    "RU": [("TASS", "https://tass.com/"), ("RIA Novosti", "https://ria.ru/"), ("Interfax", "https://www.interfax.com/"), ("Kommersant", "https://www.kommersant.ru/"), ("Meduza", "https://meduza.io/")],
    "IL": [("Haaretz", "https://www.haaretz.com/"), ("The Jerusalem Post", "https://www.jpost.com/"), ("Ynetnews", "https://www.ynetnews.com/"), ("Israel National News", "https://www.israelnationalnews.com/"), ("i24NEWS", "https://www.i24news.tv/en")],
    "IR": [("Tehran Times", "https://www.tehrantimes.com/"), ("IranWire", "https://iranwire.com/en/"), ("Kayhan Life", "https://kayhanlife.com/"), ("Iran International", "https://www.iranintl.com/"), ("Tasnim", "https://www.tasnimnews.com/en")],
    "UA": [("Ukrinform", "https://www.ukrinform.net/"), ("The Kyiv Independent", "https://kyivindependent.com/"), ("Kyiv Post", "https://www.kyivpost.com/"), ("RFE/RL", "https://www.rferl.org/"), ("Euromaidan Press", "https://euromaidanpress.com/")],
    "TR": [("Hurriyet Daily News", "https://www.hurriyetdailynews.com/"), ("Daily Sabah", "https://www.dailysabah.com/"), ("Anadolu Agency", "https://www.aa.com.tr/en"), ("TRT World", "https://www.trtworld.com/"), ("Turkish Minute", "https://www.turkishminute.com/")],
    "SA": [("Saudi Gazette", "https://saudigazette.com.sa/"), ("Asharq Al-Awsat English", "https://english.aawsat.com/"), ("Okaz", "https://www.okaz.com.sa/"), ("Sabq", "https://sabq.org/en")],
}


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self._href = None
        self._text = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            self._href = href
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            text = re.sub(r"\s+", " ", "".join(self._text)).strip()
            self.links.append((self._href, text))
            self._href = None


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en,bn;q=0.8"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        charset = r.headers.get_content_charset() or "utf-8"
        return r.read(MAX_BYTES).decode(charset, errors="replace")


def top_headlines(page_url, html, limit=TOP_N):
    host = urlparse(page_url).netloc.lower().removeprefix("www.")
    parser = LinkParser()
    parser.feed(html)
    seen, items = set(), []
    for href, text in parser.links:
        text = re.sub(r"^LIVE\s*", "", text).strip()
        if len(text) < MIN_TITLE_CHARS or "@" in text or re.search(r"[{};]|function\s*\(", text):
            continue
        absolute = urljoin(page_url, href.split("#")[0])
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https"):
            continue
        if parsed.netloc.lower().removeprefix("www.") != host:
            continue
        if re.search(r"/(podcasts?|audio|shows?)(/|$)", parsed.path, re.I):
            continue
        if absolute in seen or absolute.rstrip("/") == page_url.rstrip("/"):
            continue
        seen.add(absolute)
        items.append({"title": text, "url": absolute, "bd_mention": bool(BD_RE.search(text))})
        if len(items) == limit:
            break
    return items


def crawl_portal(name, url):
    if not url:
        return {"name": name, "url": None, "status": "no_url", "items": [], "scanned": []}
    try:
        scanned = top_headlines(url, fetch(url), MAX_SCAN)
    except urllib.error.HTTPError as e:
        return {"name": name, "url": url, "status": f"blocked_{e.code}", "items": [], "scanned": []}
    except Exception as e:  # timeouts, DNS, TLS, bad encodings
        return {"name": name, "url": url, "status": f"error_{type(e).__name__}", "items": [], "scanned": []}
    status = "ok" if scanned else "no_headlines"
    return {"name": name, "url": url, "status": status, "items": scanned[:TOP_N], "scanned": scanned}


def load_archive():
    if ARCHIVE.exists():
        try:
            return json.loads(ARCHIVE.read_text(encoding="utf-8")).get("items", [])
        except (ValueError, OSError):
            return []
    return []


def update_archive(old_items, countries, now_dt):
    """Add newly seen Bangladesh-related headlines, keep the first seen time, drop items older than ARCHIVE_DAYS."""
    by_key = {(it["country"], it["url"]): it for it in old_items}
    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    for code, country in countries.items():
        for portal in country["portals"]:
            for it in portal.get("scanned", []):
                is_bd = True if code == "BD" else mentions_bangladesh(it["title"])
                if not is_bd:
                    continue  # the archive keeps only Bangladesh-related headlines
                key = (code, it["url"])
                if key in by_key:
                    by_key[key]["title"] = it["title"]  # title may be corrected on the site
                    by_key[key]["bd_mention"] = True if code == "BD" else mentions_bangladesh(it["title"])
                    continue
                seen_day = now_dt.astimezone(DHAKA).strftime("%Y-%m-%d")
                by_key[key] = {
                    "country": code,
                    "portal": portal["name"],
                    "title": it["title"],
                    "url": it["url"],
                    "bd_mention": is_bd,
                    "seen": now_iso,
                    "day": seen_day,
                }
    cutoff = (now_dt.astimezone(DHAKA) - timedelta(days=ARCHIVE_DAYS)).strftime("%Y-%m-%d")
    for it in by_key.values():  # re-check every stored title with the current rule
        if it["country"] != "BD":
            it["bd_mention"] = mentions_bangladesh(it["title"])
    kept = [it for it in by_key.values() if it["day"] >= cutoff and it["bd_mention"]]
    kept.sort(key=lambda it: it["seen"], reverse=True)
    return kept


def bd_coverage(code, archive):
    """Newest Bangladesh coverage for a country. Empty list means "Not found"."""
    items = [it for it in archive if it["country"] == code and it.get("bd_mention")]
    items = items[:BD_COVERAGE_MAX]
    return {
        "latest_day": items[0]["day"] if items else None,
        "items": [{"title": it["title"], "url": it["url"], "portal": it["portal"], "day": it["day"]} for it in items],
    }


def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    jobs = [(code, name, url) for code, portals in SOURCES.items() for name, url in portals]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(lambda job: crawl_portal(job[1], job[2]), jobs))  # keeps the list order
    countries = {code: {"portals": []} for code in SOURCES}
    for (code, _, _), portal in zip(jobs, results):
        countries[code]["portals"].append(portal)
    for code, country in countries.items():
        print(code, ", ".join(f"{p['name']}: {p['status']} ({len(p['items'])})" for p in country["portals"]))
    now_dt = datetime.now(timezone.utc)
    archive = update_archive(load_archive(), countries, now_dt)
    for code, country in countries.items():
        country["bd_coverage"] = bd_coverage(code, archive)
        for portal in country["portals"]:
            portal.pop("scanned", None)  # archive holds the full list; cpm.json keeps the top 5
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"updated": now, "countries": countries}, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(OUT)
    tmp_a = ARCHIVE.with_suffix(".json.tmp")
    tmp_a.write_text(json.dumps({"updated": now, "items": archive}, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp_a.replace(ARCHIVE)
    print("wrote", OUT, "and", ARCHIVE, "at", now)
    return 0


if __name__ == "__main__":
    sys.exit(main())
