#!/usr/bin/env python3
"""CPM crawler: reads each portal's news page, keeps the top 5 headlines, writes data/cpm.json.

Standard library only. A portal that blocks us, times out or has no URL yet is recorded
with its status; one failing portal never stops the others.
"""
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "cpm.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) CyberWatchCPM/1.0"
TIMEOUT = 25
TOP_N = 5
MIN_TITLE_CHARS = 25
BD_RE = re.compile(r"bangladesh|বাংলাদেশ|dhaka|ঢাকা", re.I)

# country code -> list of (portal name shown on the page, news page URL or None if not set yet)
SOURCES = {
    "BD": [("Prothom Alo", "https://www.prothomalo.com/"), ("The Daily Star", "https://www.thedailystar.net/"), ("bdnews24.com", "https://bdnews24.com/"), ("Dhaka Tribune", "https://www.dhakatribune.com/"), ("The Business Standard", "https://www.tbsnews.net/")],
    "IN": [("Times of India", "https://timesofindia.indiatimes.com/"), ("NDTV", "https://www.ndtv.com/"), ("The Hindu", "https://www.thehindu.com/"), ("Hindustan Times", "https://www.hindustantimes.com/"), ("The Indian Express", "https://indianexpress.com/")],
    "PK": [("Dawn", "https://www.dawn.com/"), ("The News International", "https://www.thenews.com.pk/"), ("Geo News", "https://www.geo.tv/"), ("Express Tribune", "https://tribune.com.pk/"), ("Samaa", "https://www.samaa.tv/")],
    "CN": [("Xinhua", "https://english.news.cn/"), ("CGTN", "https://www.cgtn.com/"), ("South China Morning Post", "https://www.scmp.com/"), ("China Daily", "https://www.chinadaily.com.cn/"), ("Global Times", "https://www.globaltimes.cn/")],
    "MM": [("The Irrawaddy", "https://www.irrawaddy.com/"), ("Myanmar Now", "https://myanmar-now.org/"), ("Mizzima", "https://mizzima.com/"), ("Frontier Myanmar", "https://www.frontiermyanmar.net/"), ("DVB", "https://english.dvb.no/")],
    "NP": [("The Kathmandu Post", "https://kathmandupost.com/"), ("The Himalayan Times", "https://thehimalayantimes.com/"), ("Republica", "https://myrepublica.nagariknetwork.com/"), ("Onlinekhabar English", "https://english.onlinekhabar.com/"), ("Nepali Times", "https://www.nepalitimes.com/")],
    "LK": [("Daily Mirror", "https://www.dailymirror.lk/"), ("Daily FT", "https://www.ft.lk/"), ("The Island", "https://island.lk/"), ("Sunday Times Sri Lanka", "https://www.sundaytimes.lk/"), ("Ada Derana", "https://www.adaderana.lk/")],
    "US": [("The New York Times", "https://www.nytimes.com/"), ("The Washington Post", "https://www.washingtonpost.com/"), ("CNN", "https://edition.cnn.com/"), ("The Wall Street Journal", "https://www.wsj.com/"), ("AP News", "https://apnews.com/")],
    "GB": [("BBC News", "https://www.bbc.com/news"), ("The Guardian", "https://www.theguardian.com/international"), ("The Telegraph", "https://www.telegraph.co.uk/"), ("The Times", "https://www.thetimes.co.uk/"), ("Sky News", "https://news.sky.com/")],
    "RU": [("TASS", "https://tass.com/"), ("RIA Novosti", "https://ria.ru/"), ("Interfax", "https://www.interfax.com/"), ("Kommersant", "https://www.kommersant.ru/"), ("Meduza", "https://meduza.io/")],
    "IL": [("The Times of Israel", "https://www.timesofisrael.com/"), ("Haaretz", "https://www.haaretz.com/"), ("The Jerusalem Post", "https://www.jpost.com/"), ("Ynetnews", "https://www.ynetnews.com/"), ("Israel Hayom", "https://www.israelhayom.com/")],
    "IR": [("Tehran Times", "https://www.tehrantimes.com/"), ("IRNA English", "https://en.irna.ir/"), ("Press TV", "https://www.presstv.ir/"), ("Iran International", "https://www.iranintl.com/"), ("Tasnim", "https://www.tasnimnews.com/en")],
    "UA": [("Ukrinform", "https://www.ukrinform.net/"), ("The Kyiv Independent", "https://kyivindependent.com/"), ("Ukrainska Pravda", "https://www.pravda.com.ua/eng/"), ("Kyiv Post", "https://www.kyivpost.com/"), ("RFE/RL", "https://www.rferl.org/")],
    "TR": [("Hurriyet Daily News", "https://www.hurriyetdailynews.com/"), ("Daily Sabah", "https://www.dailysabah.com/"), ("Anadolu Agency", "https://www.aa.com.tr/en"), ("TRT World", "https://www.trtworld.com/"), ("Turkish Minute", "https://www.turkishminute.com/")],
    "SA": [("Arab News", "https://www.arabnews.com/"), ("Saudi Gazette", "https://saudigazette.com.sa/"), ("Al Arabiya English", "https://english.alarabiya.net/"), ("Asharq Al-Awsat English", "https://english.aawsat.com/"), ("SPA", "https://www.spa.gov.sa/en")],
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
        return r.read().decode(charset, errors="replace")


def top_headlines(page_url, html):
    host = urlparse(page_url).netloc.lower().removeprefix("www.")
    parser = LinkParser()
    parser.feed(html)
    seen, items = set(), []
    for href, text in parser.links:
        text = re.sub(r"^LIVE\s*", "", text).strip()
        if len(text) < MIN_TITLE_CHARS or "@" in text:
            continue
        absolute = urljoin(page_url, href.split("#")[0])
        parsed = urlparse(absolute)
        if parsed.scheme not in ("http", "https"):
            continue
        if parsed.netloc.lower().removeprefix("www.") != host:
            continue
        if absolute in seen or absolute.rstrip("/") == page_url.rstrip("/"):
            continue
        seen.add(absolute)
        items.append({"title": text, "url": absolute, "bd_mention": bool(BD_RE.search(text))})
        if len(items) == TOP_N:
            break
    return items


def crawl_portal(name, url):
    if not url:
        return {"name": name, "url": None, "status": "no_url", "items": []}
    try:
        items = top_headlines(url, fetch(url))
    except urllib.error.HTTPError as e:
        return {"name": name, "url": url, "status": f"blocked_{e.code}", "items": []}
    except Exception as e:  # timeouts, DNS, TLS, bad encodings
        return {"name": name, "url": url, "status": f"error_{type(e).__name__}", "items": []}
    status = "ok" if items else "no_headlines"
    return {"name": name, "url": url, "status": status, "items": items}


def main():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    countries = {}
    for code, portals in SOURCES.items():
        countries[code] = {"portals": [crawl_portal(n, u) for n, u in portals]}
        print(code, [(p["name"], p["status"], len(p["items"])) for p in countries[code]["portals"]])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"updated": now, "countries": countries}, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(OUT)
    print("wrote", OUT, "at", now)
    return 0


if __name__ == "__main__":
    sys.exit(main())
