"""After a break every missed day is searched on its own; late news keeps its own day and rings no alarm."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch import ai, collect as c  # noqa: E402
from cyberwatch.sources import gn_url  # noqa: E402

bad = []


def ok(name, good):
    if not good:
        bad.append(name)
        print("FAILED:", name)


D = dt.timezone(dt.timedelta(hours=6))
now = dt.datetime(2027, 1, 10, 10, 0, tzinfo=D)
h = lambda n: now - dt.timedelta(hours=n)
s = {"runs": ["x"], "gaps_listed": ["dec-2026"]}
ok("no break, nothing to search again", c.list_missed_days(s, h(3), now) == [] and s["days_due"] == {})
s = {"runs": ["x"], "gaps_listed": ["dec-2026"]}
todo = c.list_missed_days(s, h(75), now)
ok("three days off: newest day first, a few searches", todo[0] == ("2027-01-10", 0) and len(todo) == c.SEARCHES_PER_RUN and sorted(s["days_due"]) == ["2027-01-07", "2027-01-08", "2027-01-09", "2027-01-10"])
s["days_due"]["2027-01-10"] = 20
ok("the next run goes on where it stopped", c.list_missed_days(s, h(3), now)[0] == ("2027-01-10", 20))
s["days_wait"] = "2027-01-10T04:30:00+00:00"
ok("a pause Google asked for is kept", c.list_missed_days(s, h(3), now) == [] and len(s["days_due"]) == 4)
s = {"runs": ["x"]}
c.list_missed_days(s, h(3), dt.datetime(2026, 12, 27, 11, 0, tzinfo=D))
ok("December gap is listed once", len(s["days_due"]) == 14 and s["gaps_listed"] == ["dec-2026"])
ok("a new installation searches nothing extra", c.list_missed_days({}, h(3), dt.datetime(2026, 12, 27, 11, 0, tzinfo=D)) == [])
ok("one day in the address", "after%3A2026-12-25+before%3A2026-12-26" in gn_url("x", "day:2026-12-25"))
r = {"found_iso": "now"}
c.date_late_card(r, {"late": True, "pub": "Thu, 07 Jan 2027 08:00:00 GMT"}, now)
ok("late news counts for its own day", r["found_iso"].startswith("2027-01-07T08:00"))
r = {"found_iso": "now"}
c.date_late_card(r, {"late": True, "pub": "Sun, 10 Jan 2027 01:00:00 GMT"}, now)
ok("news of the last 24 hours stays new", r["found_iso"] == "now")
ok("murder news is recognised", c.is_crime_news("Man hacked to death in Narsingdi") and not c.is_crime_news("Bank website hacked, data stolen"))
long = "The attack on the ministry exposed names, addresses and phone numbers of about 2 million residents, " + "stopped the online tax service for three days across the country, " * 3 + "and cost 4 million dollars."
short = ai.short_loss(long)
ok("one very long sentence is cut at a comma", 14 <= len(short.split()) <= ai.MAX_LOSS_WORDS and short.endswith("."))
print("missed days:", "all passed" if not bad else "%d failed" % len(bad))
sys.exit(1 if bad else 0)
