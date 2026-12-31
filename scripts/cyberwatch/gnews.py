"""Find the publisher's own link behind a Google News link.

Google News RSS links (news.google.com/rss/articles/<id>) open a Google page, not the article, so the
article text could not be read from them. Older ids hold the real link inside the id itself; newer ids are
looked up the same way the Google News page does it: read two values from the article page, then ask
Google's batchexecute endpoint for the link.

This is not an official Google service. Whenever anything fails (blocked, page changed, rate limit) the
answer is None and the card keeps its Google News link and headline-based fields, exactly as before.
"""

import base64
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from .net import read_all

TIMEOUT = 10
MAX_BYTES = 2_000_000
PAUSE = 2.0         # seconds between lookups; faster than this Google often answers "too many requests"
RETRY_WAIT = 10.0   # after such an answer, wait this long and ask once more
MAX_REFUSALS = 3    # this many refusals in a row and the run stops asking (the cards keep headline fields)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
BATCH_URL = "https://news.google.com/_/DotsSplashUi/data/batchexecute"

_refusals = 0  # refusals in a row during this run


def is_google_news(link):
    return urllib.parse.urlparse(link or "").netloc.lower() == "news.google.com"


def _article_id(link):
    m = re.search(r"/articles/([A-Za-z0-9_-]+)", urllib.parse.urlparse(link).path)
    return m.group(1) if m else ""


def _web_link(url):
    """Only a normal web page outside Google counts as the publisher's link."""
    p = urllib.parse.urlparse(url or "")
    return p.scheme in ("http", "https") and bool(p.netloc) and not p.netloc.lower().endswith("google.com")


def _from_old_id(article_id):
    """Older ids are base64 text that contains the link itself."""
    try:
        raw = base64.urlsafe_b64decode(article_id + "=" * (-len(article_id) % 4))
    except ValueError:
        return None
    if b"AU_yqL" in raw:  # newer id: the link is not inside
        return None
    m = re.search(rb"https?://[\x21-\x7e]+", raw)
    if not m:
        return None
    url = m.group(0).decode("ascii", "ignore")
    return url if _web_link(url) else None


def _get(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return read_all(r, MAX_BYTES, 20).decode("utf-8", "replace")


def _from_batchexecute(article_id):
    page = _get(f"https://news.google.com/rss/articles/{article_id}")
    sg = re.search(r'data-n-a-sg="([^"]+)"', page)
    ts = re.search(r'data-n-a-ts="([^"]+)"', page)
    if not (sg and ts):
        return None
    request = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
               f'"X","X",1,[1,1,1],1,1,null,0,0,null,0],"{article_id}",{ts.group(1)},"{sg.group(1)}"]')
    body = "f.req=" + urllib.parse.quote(json.dumps([[["Fbv4je", request, None, "generic"]]]))
    text = _get(BATCH_URL, body.encode("utf-8"),
                {"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    rows = json.loads(text.split("\n\n")[1])
    url = json.loads(rows[0][2])[1]
    return url if _web_link(url) else None


def real_link(link):
    """The publisher's link behind a Google News link, or None. Never raises."""
    global _refusals
    if not is_google_news(link):
        return None
    article_id = _article_id(link)
    if not article_id:
        return None
    url = _from_old_id(article_id)
    if url or _refusals >= MAX_REFUSALS:
        return url
    for attempt in range(2):  # Google sometimes says "too many requests"; wait once and ask again
        try:
            time.sleep(PAUSE if attempt == 0 else RETRY_WAIT)
            url = _from_batchexecute(article_id)
            _refusals = 0
            return url
        except urllib.error.HTTPError as e:
            if e.code not in (403, 429):
                return None
            _refusals += 1
            if _refusals >= MAX_REFUSALS:
                return None
        except Exception:  # timeout, DNS, changed page layout, unexpected answer
            return None
    return None
