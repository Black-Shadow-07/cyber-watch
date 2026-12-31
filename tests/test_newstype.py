"""Old news and the aftermath of an attack are not counted as an attack of today, with the AI on or off, and past numbers stay."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch import ai, article, attacks as a, collect as c, newstype as n  # noqa: E402

bad = []


def ok(name, good):
    if not good:
        bad.append(name)
        print("FAILED:", name)


def card(title, country="", day="31 Dec 2026", **more):
    return {"title": title, "country": country, "date": day, "found_iso": "2026-12-31T07:10:00+00:00", "source": "https://x.example/" + title, "impact": "", **more}


# the date
page = article._Text()
page.feed('<meta property="article:published_time" content="2026-12-30T15:57:25+06:00">')
now = dt.datetime(2026, 12, 31, 13, 10, tzinfo=c.DHAKA)
x = card("Banks restore digital services in phases after cyberattacks", "Bangladesh")
ok("the page's own date is read", page.published.startswith("2026-12-30"))
ok("and wins over a later date of the feed", c.date_by_page(x, page.published, now) and x["date"] == "30 Dec 2026" and "late" not in x)
x = card("Bank hacked")
c.date_by_page(x, "2026-11-28", now)
ok("news of a month ago counts for its own day and is not new", x["date"] == "28 Nov 2026" and x["late"] and x["found_iso"] < "2026-11-29")
for wrong in ("", "yesterday", "2027-03-01T00:00:00Z", None):
    x = card("Bank hacked")
    ok(f"no date is made up from {wrong!r}", not c.date_by_page(x, wrong, now) and x["date"] == "31 Dec 2026")
day = dt.date(2026, 12, 31)
ok("day of the attack", n.attack_day("The ministry was hit on 24 December, officials said.", day) == dt.date(2026, 12, 24))
ok("last year when the day has not come yet", n.attack_day("The breach occurred on Dec 31, 2025.", day) == dt.date(2025, 12, 31))
ok("the day of a statement is not the day of the attack", n.attack_day("The bank said on 30 December that it is safe.", day) is None)

# the kind
kinds = {"Banks restore digital services in phases after cyberattacks": "update", "Hacker arrested after ministry data breach": "update",
         "Customers sue bank over data breach": "update", "Krishi Bank hit by cyberattack": "new",
         "Bank restores services after cyberattack, hit by another breach": "new", "Cyberattacks steal Tk54cr from four banks; Tk20cr recovered": "new"}
for title, kind in kinds.items():
    ok(f"{kind}: {title}", a.kind_of(card(title, "Bangladesh")) == kind)
general = "No single attack is reported. The news is about cyber risks."
ok("in doubt, Bangladesh counts", a.kind_of(card("BB investigates cyberattacks at 12 banks", "Bangladesh", impact=general)) == "new")
ok("no attack, in the AI's words", a.kind_of(card("Leader never compromised on independence: PM", "Bangladesh", impact="No cyber attack is reported in the headline.")) == "talk")
ok("the AI's word comes first", a.kind_of(card("Krishi Bank hit by cyberattack", "Bangladesh", ai_kind="update")) == "update")

# numbers stay
utc = dt.datetime(2026, 12, 31, 9, tzinfo=dt.timezone.utc)
old = card("Alpha Bank hacked", "India", "20 Dec 2026", found_iso="2026-12-20T07:00:00+00:00")
new = card("Beta Bank hacked", "India")
a.mark([new, old], utc)
new["ai_kind"] = old["ai_kind"] = "talk"
a.mark([new, old], utc)
ok("the AI corrects news of today, but not the numbers of past days", (new["kind"], old["kind"]) == ("talk", "new"))
ok("updates are not counted", len(a.count_once([card("Hacker arrested after data breach"), card("Bank hacked")])) == 1)
two = [card("Quorvex told of trouble", "India", attack="a1", kind="new"), card("Something else entirely", "India", attack="a1", kind="new")]
a.mark(two, utc)
ok("joined reports stay joined", two[0].get("attack") == two[1].get("attack") == "a1")

# the AI's answer
rec = card("Krishi Bank hit by cyberattack", "Bangladesh")
ai.apply(rec, {"kind": "new", "attack_date": "2026-12-22", "provider": "claude"})
ok("the AI gives the day of the attack", rec["attack_date"] == "22 Dec 2026" and rec["ai_kind"] == "new")
rec.pop("attack_date")
ai.apply(rec, {"attack_date": "2027-01-05"})
ok("but no day after the news", "attack_date" not in rec)

print("newstype: all passed" if not bad else f"newstype: {len(bad)} FAILED")
sys.exit(1 if bad else 0)
