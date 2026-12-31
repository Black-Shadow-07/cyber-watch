"""The collector goes on when something is wrong: no internet, one odd news item, a damaged file, a server that never ends."""
import datetime as dt
import email.utils
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch import collect as c, net, store as s  # noqa: E402

os.environ.pop("GITHUB_ACTIONS", None)   # there no last good copies are kept, and this test needs them
bad = []
sys.stderr = open(os.devnull, "w")   # the failed searches of this test are meant to fail


def ok(name, good):
    if not good:
        bad.append(name)
        print("FAILED:", name)


# Everything below works in an empty folder, never on the real data.
root = Path(tempfile.mkdtemp())
s.ROOT, s.DATA_DIR, s.ARCHIVE_DIR, s.LAST_GOOD = root, root / "data", root / "data/archive", root / "local_data/last-good"
for name in ("INCIDENTS", "ADVISORIES", "STATUS", "STATE"):
    setattr(s, name, s.DATA_DIR / f"{name.lower()}.json")
s.ARCHIVE_INDEX, s.LEGACY_DATA = s.ARCHIVE_DIR / "index.json", root / "data.json"
c.ARTICLE_LOG, c.SEARCH_PAUSE, c.KNOWN_GAPS = root / "texts.jsonl", 0, {}
c.ai.config = lambda: None   # no AI in a test, so it never costs money

now = dt.datetime.now(dt.timezone.utc)
last = (now - dt.timedelta(hours=10)).isoformat()
s.write_json(s.STATUS, {"last_run": "before", "runs": [last]})
pub = email.utils.format_datetime(now)
NEWS = [("Zorgon Bank hit by ransomware attack, services offline", "https://a.example/1"),
        ("Kelvar Hospital confirms data breach after cyberattack", "https://b.example/2")]


def feed(url):
    items = "".join(f"<item><title>{t}</title><link>{u}</link><pubDate>{pub}</pubDate></item>" for t, u in NEWS) if "bleeping" in url else ""
    return f"<rss><channel>{items}</channel></rss>".encode()


def offline(url):
    raise OSError("no internet")


def run():
    c.main()
    return json.loads(s.STATUS.read_text()), [x["title"] for x in json.loads(s.INCIDENTS.read_text())["incidents"]]


c.fetch = offline
status, _ = run()
ok("without internet the run does not count", status["runs"] == [last] and status["last_run"] == "before")
ok("so the next search looks back to the last good run", c.since_last_run(status["runs"], now)[0] == "14h")

c.fetch = feed
c.fetch_article = lambda link: {"ok": True, "url": link, "text": "The victim said hackers stole records of 5,000 customers. " * 10, "desc": "", "reason": ""}
real = c.apply_article


def odd(rec, text, desc):
    if "Zorgon" in rec["title"]:
        raise RuntimeError("odd text")
    return real(rec, text, desc)


c.apply_article = odd
status, titles = run()
ok("one odd item does not stop the others", any("Kelvar" in t for t in titles) and not any("Zorgon" in t for t in titles) and len(status["runs"]) == 2)
run()
_, titles = run()
ok("after two errors the odd item becomes a card from its headline", any("Zorgon" in t for t in titles))
ok("and nothing waits any more", not json.loads(s.STATE.read_text())["pending"])

for path in (s.INCIDENTS, s.STATE, s.STATUS):
    path.write_bytes(b"\0" * 40)
status, after = run()
ok("damaged files come back from their last good copy", sorted(after) == sorted(titles) and len(status["runs"]) == 5)
s.INCIDENTS.unlink()
ok("a missing file too", len(s.load_json(s.INCIDENTS, {})["incidents"]) == len(titles))


class Slow:
    def read1(self, n):
        return b"x"


try:
    net.read_all(Slow(), 10 ** 9, .2)
    ok("an answer that never ends is given up", False)
except TimeoutError:
    pass

print("robust: all passed" if not bad else f"robust: {len(bad)} FAILED")
sys.exit(1 if bad else 0)
