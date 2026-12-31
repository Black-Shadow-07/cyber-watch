"""Reads the full text of a news article for a new card: the page's description and its paragraphs.

Only new cards are read, one page each per run. A Google News link is first turned into the publisher's
own link (see gnews.py). Any failure (blocked, paywalled, link not found, no text) returns ok=False so the
card falls back to headline-based fields and says so.
"""

import json
import re
import urllib.request
from html.parser import HTMLParser

from .gnews import is_google_news, real_link
from .net import read_all

TIMEOUT = 8
MAX_BYTES = 400_000
PUBLISHED = {"article:published_time", "og:article:published_time", "datepublished", "article.published", "publish-date", "parsely-pub-date"}
SKIP_TAGS = {"script", "style", "nav", "header", "footer", "aside", "form", "noscript", "svg", "button"}
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.desc = ""
        self.paras = []
        self._skip = 0
        self._in_p = False
        self._buf = []
        self.body = ""       # the article text many news pages publish for search engines (JSON-LD)
        self._ld = None
        self.published, self._ld_dates = "", []   # when the page says it was published

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and not self.desc and (a.get("name") or a.get("property") or "").lower() in ("description", "og:description"):
            self.desc = (a.get("content") or "").strip()
        if tag == "meta" and not self.published and (a.get("property") or a.get("name") or a.get("itemprop") or "").lower() in PUBLISHED:
            self.published = (a.get("content") or "").strip()
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self._ld = []
        if tag in SKIP_TAGS:
            self._skip += 1
        if tag == "p" and not self._skip:
            self._in_p, self._buf = True, []

    def handle_endtag(self, tag):
        if tag == "script" and self._ld is not None:
            self._read_ld("".join(self._ld))
            self._ld = None
        if tag in SKIP_TAGS and self._skip:
            self._skip -= 1
        if tag == "p" and self._in_p:
            self._in_p = False
            text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            if len(text) > 40:
                self.paras.append(text)

    def _read_ld(self, raw):
        """Take articleBody from the page's own JSON-LD. A page marked as not free to read is left alone."""
        try:
            todo = [json.loads(raw, strict=False)]
        except ValueError:
            return
        while todo:
            x = todo.pop()
            if isinstance(x, list):
                todo += x
            elif isinstance(x, dict):
                if isinstance(x.get("datePublished"), str) and "article" in str(x.get("@type")).lower():
                    self._ld_dates.append(x["datePublished"])
                body = x.get("articleBody")
                if isinstance(body, str) and str(x.get("isAccessibleForFree", True)).lower() != "false":
                    body = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body)).strip()
                    if len(body) > len(self.body):
                        self.body = body
                todo += [v for v in x.values() if isinstance(v, (list, dict))]

    def handle_data(self, data):
        if self._ld is not None:
            self._ld.append(data)
        if self._in_p and not self._skip:
            self._buf.append(data)


def fetch_article(url):
    """Returns {"ok", "text", "desc", "reason", "url"} and, when the page was read, "published" (its own date, or "").

    url is the publisher's own link when a Google News link was resolved (else ""). text is the article
    paragraphs joined; it is used to fill the card and is not stored in the data.
    """
    resolved = ""
    if is_google_news(url):
        resolved = real_link(url) or ""
        if not resolved:
            return {"ok": False, "text": "", "desc": "", "reason": "google news link not resolved", "url": ""}
        url = resolved
    result = _read_page(url)
    result["url"] = resolved
    return result


def _read_page(url):
    if not url or not url.startswith("http"):
        return {"ok": False, "text": "", "desc": "", "reason": "no link"}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml",
                                                   "Accept-Language": "en;q=0.9,*;q=0.5"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            final = r.geturl()
            ctype = r.headers.get("Content-Type", "")
            raw = read_all(r, MAX_BYTES, 20)
    except Exception as e:  # blocked (403), timeout, DNS, TLS
        return {"ok": False, "text": "", "desc": "", "reason": f"fetch failed: {str(e)[:60]}"}
    if "news.google.com" in final:
        return {"ok": False, "text": "", "desc": "", "reason": "google news redirect not resolved"}
    if "html" not in ctype.lower():
        return {"ok": False, "text": "", "desc": "", "reason": "not a web page"}
    p = _Text()
    try:
        p.feed(raw.decode("utf-8", "replace"))
    except Exception:
        pass
    published = p.published or next(iter(p._ld_dates), "")
    text = " ".join(p.paras)
    if len(text) < 200 and len(p.body) >= 200:
        text = p.body
    if len(text) < 200:
        return {"ok": False, "text": text, "desc": p.desc, "published": published,
                "reason": "too little text (paywall or script page)"}
    return {"ok": True, "text": text, "desc": p.desc, "published": published, "reason": ""}
