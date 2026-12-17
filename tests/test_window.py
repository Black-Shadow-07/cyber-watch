"""Collecting only the news since the last run. Run: python tests/test_window.py"""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch.collect import give_up, published_before, queue_item, since_last_run  # noqa: E402


def run():
    ok = True
    def check(cond, msg):
        nonlocal ok
        if not cond:
            ok = False
            print("FAIL", msg)
    now = dt.datetime(2026, 12, 17, 8, 0, tzinfo=dt.timezone.utc)
    w, cut = since_last_run([(now - dt.timedelta(minutes=5)).isoformat()], now)
    check(w == "4h" and cut == now - dt.timedelta(hours=3, minutes=5), f"5 minutes after the last run: {w} {cut}")
    w, cut = since_last_run([(now - dt.timedelta(days=5)).isoformat()], now)
    check(w == "6d", f"5 days after the last run: {w}")
    w, _ = since_last_run([], now)
    check(w == "2d", "first run: 2 days")
    check(published_before({"pub": "Wed, 17 Dec 2026 01:00:00 GMT"}, now - dt.timedelta(hours=3)), "older item is skipped")
    check(not published_before({"pub": "Wed, 17 Dec 2026 07:30:00 GMT"}, now - dt.timedelta(hours=3)), "new item is kept")
    check(not published_before({"pub": ""}, now), "an item without a date is kept")
    item = {"title": "X hacked", "link": "https://news.google.com/rss/articles/A", "publisher": "P", "pub": "",
            "summary": "s" * 500, "body": "", "lang": "en", "_k": "https://news.google.com/rss/articles/A", "_date": ""}
    q = queue_item(item, "id1", now)
    check(len(q["summary"]) == 300 and "body" not in q and q["google_link"], "the queue keeps no article text")
    check(not give_up(q, now, False), "a new item waits for its article")
    q["tries"] = 3
    check(give_up(q, now, False), "after 3 tries it becomes a card from its headline")
    q["tries"] = 0
    check(give_up(q, now + dt.timedelta(hours=25), False), "after a day of waiting it becomes a card")
    check(give_up(q, now, True), "during a backfill nothing waits")
    print("window:", "all passed" if ok else "failures above")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
