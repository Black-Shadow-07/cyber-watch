"""Collecting only the news since the last run. Run: python tests/test_window.py"""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch.collect import published_before, since_last_run  # noqa: E402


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
    print("window:", "all passed" if ok else "failures above")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
