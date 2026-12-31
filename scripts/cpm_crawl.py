#!/usr/bin/env python3
"""CPM crawler: reads each portal's news page.

- data/cpm.json: the top 5 headlines per portal (display), plus each country's Bangladesh coverage:
  * Bangladesh: the top 10 stories of the whole country, from many media (cpm_top.py), every run (hourly);
  * other countries: up to 5 headlines about Bangladesh, mixed from that country's portals, looked for once
    in 24 hours. None found: an empty list, shown as "Not mentioned".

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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cpm_top
from cyberwatch.net import read_all

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "cpm.json"
DHAKA = timezone(timedelta(hours=6))
MAX_SCAN = 60          # headlines read per portal page (Bangladesh items are picked from these)
BD_COVERAGE_MAX = 5    # Bangladesh coverage items shown per country (Bangladesh itself: cpm_top.TOP)
COVERAGE_HOURS = 24    # how often the coverage of the other countries is renewed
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
    "IN": [("Times of India", "https://timesofindia.indiatimes.com/"), ("The Hindu", "https://www.thehindu.com/"), ("Hindustan Times", "https://www.hindustantimes.com/"), ("India Today", "https://www.indiatoday.in/"), ("Deccan Herald", "https://www.deccanherald.com/")],
    "PK": [("Dawn", "https://www.dawn.com/"), ("The News International", "https://www.thenews.com.pk/"), ("Geo News", "https://www.geo.tv/"), ("Express Tribune", "https://tribune.com.pk/"), ("Samaa", "https://www.samaa.tv/")],
    "CN": [("Xinhua", "https://english.news.cn/"), ("CGTN", "https://www.cgtn.com/"), ("South China Morning Post", "https://www.scmp.com/"), ("China Daily", "https://www.chinadaily.com.cn/"), ("Global Times", "https://www.globaltimes.cn/")],
    "MM": [("The Irrawaddy", "https://www.irrawaddy.com/"), ("Myanmar Now", "https://myanmar-now.org/"), ("DVB", "https://english.dvb.no/"), ("Eleven Myanmar", "https://elevenmyanmar.com/"), ("Global New Light of Myanmar", "https://www.gnlm.com.mm/")],
    "NP": [("The Kathmandu Post", "https://kathmandupost.com/"), ("The Himalayan Times", "https://thehimalayantimes.com/"), ("Republica", "https://myrepublica.nagariknetwork.com/"), ("Onlinekhabar English", "https://english.onlinekhabar.com/"), ("Nepali Times", "https://www.nepalitimes.com/")],
    "LK": [("Daily Mirror", "https://www.dailymirror.lk/"), ("Daily FT", "https://www.ft.lk/"), ("The Island", "https://island.lk/"), ("Sunday Times Sri Lanka", "https://www.sundaytimes.lk/"), ("Newswire", "https://www.newswire.lk/")],
    "US": [("CNN", "https://edition.cnn.com/"), ("NBC News", "https://www.nbcnews.com/"), ("LA Times", "https://www.latimes.com/"), ("Newsweek", "https://www.newsweek.com/")],
    "GB": [("BBC News", "https://www.bbc.com/news"), ("The Guardian", "https://www.theguardian.com/international"), ("The Independent", "https://www.independent.co.uk/"), ("Evening Standard", "https://www.standard.co.uk/"), ("Daily Mail", "https://www.dailymail.co.uk/")],
    "RU": [("TASS", "https://tass.com/"), ("RIA Novosti", "https://ria.ru/"), ("Interfax", "https://www.interfax.com/"), ("Kommersant", "https://www.kommersant.ru/"), ("Meduza", "https://meduza.io/")],
    "IL": [("Haaretz", "https://www.haaretz.com/"), ("The Jerusalem Post", "https://www.jpost.com/"), ("Ynetnews", "https://www.ynetnews.com/"), ("JNS", "https://www.jns.org/"), ("i24NEWS", "https://www.i24news.tv/en")],
    "IR": [("Tehran Times", "https://www.tehrantimes.com/"), ("IranWire", "https://iranwire.com/en/"), ("Kayhan Life", "https://kayhanlife.com/"), ("Iran International", "https://www.iranintl.com/"), ("Radio Farda", "https://en.radiofarda.com/")],
    "UA": [("Ukrinform", "https://www.ukrinform.net/"), ("The Kyiv Independent", "https://kyivindependent.com/"), ("Kyiv Post", "https://www.kyivpost.com/"), ("RFE/RL", "https://www.rferl.org/"), ("Euromaidan Press", "https://euromaidanpress.com/")],
    "TR": [("Hurriyet Daily News", "https://www.hurriyetdailynews.com/"), ("Daily Sabah", "https://www.dailysabah.com/"), ("Anadolu Agency", "https://www.aa.com.tr/en"), ("TRT World", "https://www.trtworld.com/"), ("Turkish Minute", "https://www.turkishminute.com/")],
    "SA": [("Saudi Gazette", "https://saudigazette.com.sa/"), ("Asharq Al-Awsat English", "https://english.aawsat.com/"), ("Okaz", "https://www.okaz.com.sa/"), ("Sabq", "https://sabq.org/en")],
    # Second row of Top Global Sources (added 30 Dec 2026). Each portal was tested: it lets us read it and shows real news.
    "JP": [("The Japan Times", "https://www.japantimes.co.jp/"), ("Kyodo News", "https://english.kyodonews.net/"), ("The Mainichi", "https://mainichi.jp/english/"), ("Nikkei Asia", "https://asia.nikkei.com/"), ("The Asahi Shimbun", "https://www.asahi.com/ajw/")],
    "DE": [("DW", "https://www.dw.com/en/"), ("Der Spiegel International", "https://www.spiegel.de/international/"), ("The Local Germany", "https://www.thelocal.de/"), ("Frankfurter Rundschau", "https://www.fr.de/"), ("Tagesspiegel", "https://www.tagesspiegel.de/")],
    "FR": [("Euronews", "https://www.euronews.com/"), ("Le Monde in English", "https://www.lemonde.fr/en/"), ("The Connexion", "https://www.connexionfrance.com/"), ("The Local France", "https://www.thelocal.fr/"), ("Le Figaro", "https://www.lefigaro.fr/")],
    "QA": [("Al Jazeera", "https://www.aljazeera.com/"), ("The Peninsula", "https://thepeninsulaqatar.com/"), ("Gulf Times", "https://www.gulf-times.com/"), ("Qatar Tribune", "https://www.qatar-tribune.com/"), ("Doha News", "https://dohanews.co/")],
    "KR": [("The Korea Herald", "https://www.koreaherald.com/"), ("The Korea Times", "https://www.koreatimes.co.kr/"), ("JoongAng Daily", "https://koreajoongangdaily.joins.com/"), ("Hankyoreh", "https://english.hani.co.kr/"), ("Chosun Ilbo English", "https://www.chosun.com/english/")],
    "CA": [("CBC News", "https://www.cbc.ca/news"), ("The Globe and Mail", "https://www.theglobeandmail.com/"), ("Toronto Star", "https://www.thestar.com/"), ("Global News", "https://globalnews.ca/"), ("National Post", "https://nationalpost.com/")],
    "AU": [("ABC News", "https://www.abc.net.au/news"), ("The Sydney Morning Herald", "https://www.smh.com.au/"), ("The Age", "https://www.theage.com.au/"), ("The Guardian Australia", "https://www.theguardian.com/au"), ("9News", "https://www.9news.com.au/")],
    "AE": [("Gulf News", "https://gulfnews.com/"), ("Khaleej Times", "https://www.khaleejtimes.com/"), ("The National", "https://www.thenationalnews.com/"), ("Gulf Today", "https://www.gulftoday.ae/"), ("Emirates 24|7", "https://www.emirates247.com/")],
}

# More Bangladeshi media, read only for the top 10 of Bangladesh Coverage (they have no button on the page).
# A site that refuses robots is recorded as blocked and left alone; if it opens up, it counts by itself.
MORE_BD = [("Dhaka Post", "https://www.dhakapost.com/"), ("UNB", "https://unb.com.bd/"), ("Channel i", "https://www.channelionline.com/"),
           ("Manab Zamin", "https://mzamin.com/"), ("BBC Bangla", "https://www.bbc.com/bengali"), ("Dhaka Mail", "https://dhakamail.com/"),
           ("Naya Diganta", "https://dailynayadiganta.com/"), ("Ajker Patrika", "https://www.ajkerpatrika.com/"), ("NTV", "https://www.ntvbd.com/"),
           ("Banglanews24", "https://www.banglanews24.com/"), ("Jugantor", "https://www.jugantor.com/"), ("Samakal", "https://samakal.com/"),
           ("Kaler Kantho", "https://www.kalerkantho.com/"), ("Ittefaq", "https://www.ittefaq.com.bd/"), ("Bangla Tribune", "https://www.banglatribune.com/"),
           ("Jago News", "https://www.jagonews24.com/"), ("Dhaka Tribune", "https://www.dhakatribune.com/"), ("New Age", "https://www.newagebd.net/")]


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self._href = None
        self._text = []
        self._head = []     # the text inside a heading (h1-h6) of the link: the headline without its summary
        self._in_head = False
        self.headlines = {}

    def handle_starttag(self, tag, attrs):
        if re.fullmatch(r"h[1-6]", tag):
            self._in_head = not self._head
        if tag == "a":
            href = dict(attrs).get("href")
            self._href = href
            self._text = []
            self._head = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)
            if self._in_head:
                self._head.append(data)

    def handle_endtag(self, tag):
        if re.fullmatch(r"h[1-6]", tag):
            self._in_head = False
        if tag == "a" and self._href is not None:
            text = re.sub(r"\s+", " ", "".join(self._text)).strip()
            self.links.append((self._href, text))
            head = re.sub(r"\s+", " ", "".join(self._head)).strip()
            if len(head) >= 15 and len(head) < len(text):
                self.headlines[text] = head
            self._href = None


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en,bn;q=0.8"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        charset = r.headers.get_content_charset() or "utf-8"
        return read_all(r, MAX_BYTES, 60).decode(charset, errors="replace")


# Links of these papers that are not news: writers' pages, columns and sections. By address, so no other paper loses news.
NOT_NEWS = {
    "dailymirror.lk": re.compile(r"^/Weekend_Online/|^/[^/]+/\d{1,3}/?$", re.I),   # news: /breaking-news/<title>/<number>
    "jns.org": re.compile(r"^/(?:[a-z-]+/?$|jns-tv/|opinion/)"),
    "en.radiofarda.com": re.compile(r"^/(?!a/)"),
    "indiatoday.in": re.compile(r"^/elections/.*schedule"),
    "ft.lk": re.compile(r"^/[^/]+/\d{1,5}/?$"),              # news: /<section>/<title>/<number>-<number>
    "hindustantimes.com": re.compile(r"^/brandstories/"),
    "latimes.com": re.compile(r"^/(?:newsletters|things-to-do|streaming|business/?$|food/list|about|b2b|homeless-housing/newsletter)|howtosubmit|/0000[0-9a-f]{4}-", re.I),
    "deccanherald.com": re.compile(r"^/premium/?$"),
}


# Menu entries, sections and service pages. They go to the end of the list, so a wrong guess never loses a story.
MENU_PATH_RE = re.compile(r"/(?:topics?|tags?|category|categories|sections?|authors?|columnists?|writers?|search|subscri\w*|newsletters?|login|"
                          r"sign-?in|about(?:-us)?|contact(?:-us)?|privacy[\w-]*|terms[\w-]*|advertis\w*|conferences?|live-?tv|e-?paper|donate|schedule|morearticles)(?:/|$)", re.I)


def looks_like_menu(title, parsed):
    """A short name whose address is only a section: no number, no date and no long name of a story."""
    path = parsed.path.rstrip("/")
    if not path or MENU_PATH_RE.search(path + "/"):
        return True
    if re.search(r"\d{3,}", path + parsed.query) or path.lower().endswith((".html", ".htm", ".ece", ".cms", ".article")):
        return False
    slug = re.findall(r"[a-z0-9]+", path.rsplit("/", 1)[-1].lower())
    words = re.findall(r"[a-z0-9]+", title.lower())
    # the address repeats the name; a longer address with a longer title is a short story
    return any(w in words for w in slug) and (len(slug) <= 2 and len(title.split()) <= 8 or len(slug) <= 4 and len(words) <= 4)


# Texts that are no headline: photo credits, service pages, own events.
MENU_TITLE_RE = re.compile(r"^[^.!?]{0,60}(?:/ ?(?:AP|AFP|Reuters|Getty|Pool)\b|via Getty|Getty Images)|^(?:The .{3,25} )?Best Places to Work$|\bTerms of (?:Use|Service)\b|\bPrivacy (?:and|policy)\b|^Advertising\b|\bHelp us keep\b|прямой эфир|"
                           r"^(?:Submit|Media Kit|Air Quality in|Выпуск газеты|This Evening.s Big)\b|\bReal Estate Expo\b|^Search for\b|"
                           r"^Subscribe (?:for|to|now)\b|\bcustomer service\b|editorial guiding principles|^Interactive: Search\b|^Horoscopes\b|^Breaking News Alerts\b", re.I)


def top_headlines(page_url, html, limit=TOP_N):
    host = urlparse(page_url).netloc.lower().removeprefix("www.")
    parser = LinkParser()
    parser.feed(html)
    seen, items, menu = set(), [], []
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
        if host in NOT_NEWS and NOT_NEWS[host].search(parsed.path):
            continue
        if absolute in seen or absolute.rstrip("/") == page_url.rstrip("/"):
            continue
        seen.add(absolute)
        item = {"title": text, "url": absolute, "bd_mention": mentions_bangladesh(text)}
        if text in parser.headlines:
            item["headline"] = parser.headlines[text]
        (menu if MENU_TITLE_RE.search(text) or looks_like_menu(text, parsed) else items).append(item)
        if len(items) == limit:
            break
    return (items + menu)[:limit]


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


def _show(portal):
    """What cpm.json keeps of a portal: its top 5, as before."""
    portal["items"] = [{k: i[k] for k in ("title", "url", "bd_mention")} for i in portal["items"]]
    portal.pop("scanned", None)
    return portal


def _old_coverage(code, previous):
    old = (previous.get("countries", {}).get(code, {}) or {}).get("bd_coverage")
    return old if isinstance(old, dict) and isinstance(old.get("items"), list) else {"items": []}


def bd_top(portals, previous, now):
    """Bangladesh: the top 10 of the whole country. Important stories stay from hour to hour (see cpm_top.py)."""
    old = _old_coverage("BD", previous)
    links = cpm_top.link_ages(portals, old.get("links"), now)
    items = cpm_top.top_stories(portals, old["items"], now, links)
    return {"latest_day": now.strftime("%Y-%m-%d") if items else None, "items": items,
            "checked_at": now.isoformat(timespec="seconds"), "links": links, "media_read": [p["name"] for p in portals if p["status"] == "ok"],
            "media_refused": [p["name"] for p in portals if p["status"] != "ok"]}


def bd_coverage(code, countries, previous, now):
    """Another country: up to 5 headlines about Bangladesh, one from each portal in turn, renewed every 24 hours."""
    old = _old_coverage(code, previous)
    try:
        age = (now - datetime.fromisoformat(old["checked_at"])).total_seconds() / 3600
    except (KeyError, TypeError, ValueError):
        age = COVERAGE_HOURS
    if 0 <= age < COVERAGE_HOURS - 0.5:      # half an hour of room, because runs are not exactly an hour apart
        return old
    portals = countries[code]["portals"]
    if not any(p["status"] == "ok" for p in portals):
        return old                            # no site could be read: keep the list and try again next hour
    found = [[{"title": it["title"], "url": it["url"], "portal": p["name"], "day": now.strftime("%Y-%m-%d")}
              for it in p.get("scanned", []) if it.get("bd_mention")] for p in portals]
    items = [row[n] for n in range(max(map(len, found), default=0)) for row in found if n < len(row)][:BD_COVERAGE_MAX]
    return {"latest_day": items[0]["day"] if items else None, "checked_at": now.isoformat(timespec="seconds"), "items": items}


def due(now):
    """True when the last run was about an hour ago or more (or there was none)."""
    try:
        last = datetime.strptime(json.loads(OUT.read_text(encoding="utf-8"))["updated"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (OSError, ValueError, KeyError, TypeError):
        return True
    minutes = (now - last).total_seconds() / 60
    return minutes >= 56 or minutes < 0      # the rounds are some minutes apart


def main():
    if "--if-due" in sys.argv and not due(datetime.now(timezone.utc)):
        return 0
    print("== [Collect] CPM headlines", flush=True)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    jobs = [(code, name, url) for code, portals in SOURCES.items() for name, url in portals]
    more = [("+BD", name, url) for name, url in MORE_BD]
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(lambda job: crawl_portal(job[1], job[2]), jobs + more))  # keeps the list order
    more_bd = results[len(jobs):]
    countries = {code: {"portals": []} for code in SOURCES}
    for (code, _, _), portal in zip(jobs, results):
        countries[code]["portals"].append(portal)
    for code, country in countries.items():
        print(code, ", ".join(f"{p['name']}: {p['status']} ({len(p['items'])})" for p in country["portals"]))
    print("More Bangladesh media:", ", ".join(f"{p['name']}: {p['status']}" for p in more_bd))
    now_dt = datetime.now(DHAKA)
    previous = {}
    if OUT.exists():
        try:
            previous = json.loads(OUT.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            previous = {}
    for code, country in countries.items():
        country["bd_coverage"] = (bd_top(country["portals"] + more_bd, previous, now_dt) if code == "BD"
                                  else bd_coverage(code, countries, previous, now_dt))
        for portal in country["portals"]:
            _show(portal)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"updated": now, "countries": countries}, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(OUT)
    print("wrote", OUT, "at", now)
    return 0


if __name__ == "__main__":
    sys.exit(main())
