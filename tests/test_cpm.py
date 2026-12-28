"""Bangladesh Coverage: the top 10 from all media, how it changes from hour to hour, and the 24-hour rule. No network."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import cpm_crawl as c
import cpm_top as t

bad = []


def ok(name, cond):
    if not cond:
        bad.append(name)
        print("FAIL", name)


NOW = datetime(2026, 12, 24, 15, 0, tzinfo=c.DHAKA)


def page(name, *titles):
    return {"name": name, "status": "ok", "scanned": [
        {"title": x, "url": f"https://{name}.com/{'world' if x.startswith('~') else 'national'}/{abs(hash(x)) % 10**8}"} for x in titles]}


QUAKE = ["ঢাকাসহ দেশের বিভিন্ন স্থানে ভূমিকম্প অনুভূত", "Magnitude 5.1 earthquake jolts Dhaka, several parts", "রাজধানীসহ দেশের বিভিন্ন এলাকায় ভূমিকম্প"]
JET = ["চীন থেকে ২০টি যুদ্ধবিমান কিনছে বাংলাদেশ, চুক্তি সই", "Bangladesh signs deal with China to buy 20 fighter jets", "চীনের যুদ্ধবিমান কিনতে চুক্তি করলো বাংলাদেশ"]
own = lambda n: [f"{w} এলাকায় {v} উদ্বোধন করলেন মেয়র" for w, v in zip(("খুলনা", "রাজশাহী", "সিলেট", "রংপুর")[n:n + 1], ("পার্ক", "সেতু", "গ্রন্থাগার", "হাসপাতাল")[n:n + 1])]

# ordinary front pages around the big stories: the words are weighed by how rare they are, as on a real day
PLACES = "বরিশাল কুমিল্লা যশোর বগুড়া পাবনা ফেনী নোয়াখালী টাঙ্গাইল গাজীপুর নরসিংদী মাগুরা ভোলা".split()
THINGS = "ধান মাছ চাল আলু পেঁয়াজ লবণ ইলিশ শাড়ি পোশাক কলা লিচু মহিষ".split()
FILL = [page(f"f{i}", *[f"{a} {b} {w} ঘোষণা {i}{j}7" for j, (a, b) in enumerate(zip(PLACES[i:] + PLACES[:i], THINGS))])
        for i, w in enumerate(("মেলার তারিখ", "চাষিদের সহায়তা", "গবেষণা কেন্দ্র", "পরিবহন ভাড়া", "রান্নার উৎসব"))]

# one story in two languages, and a paper that stands first does not fill the list
P = [page("alo", "শহরে আজ বইমেলার প্রস্তুতি নিয়ে বৈঠক হয়েছে", "নদী থেকে বালু তোলায় তিনজনকে জরিমানা করা হয়েছে", QUAKE[0], JET[0]),
     page("star", QUAKE[1], JET[1]), page("post", QUAKE[2]), page("ntv", *own(0)), *FILL, page("mail", JET[2], "~ফ্রান্সে নতুন সরকার গঠন নিয়ে সংকট চলছে")]
r = t.top_stories(P, [], NOW)
ok("two biggest first", {len(s["media"]) for s in r[:2]} == {3})
ok("one entry per story", sum("ভূমিকম্প" in s["title"] or "earthquake" in s["title"] for s in r) == 1)
ok("media in other languages counted", {"alo", "star"} <= set(r[0]["media"]))

# an hour later: the same news again -> the same list
r2 = t.top_stories(P, r, NOW + timedelta(hours=1))
ok("nothing new, nothing changes", [s["url"] for s in r2] == [s["url"] for s in r])

# the quake leaves the front pages: it stays for hours, sinks, and is gone after 24 hours
Q = [page("alo", JET[0]), page("star", JET[1]), page("post", "ঢাকা ওয়াসার পানির দাম বাড়ানোর প্রস্তাব নাকচ করা হয়েছে"), page("mail", JET[2])]
hist, prev = [], r
for h in range(1, 27):
    prev = t.top_stories(Q, prev, NOW + timedelta(hours=h))
    hist.append(next((i for i, s in enumerate(prev) if "ভূমিকম্প" in s["title"] or "earthquake" in s["title"]), None))
ok("big news stays after leaving the pages", hist[0] is not None and hist[5] is not None)
ok("but not for ever", hist[-1] is None)


def days(pages_at, hours):
    """Run hour after hour like the real crawler; returns the list of each hour."""
    lists, prev, links = [], [], {}
    for h in range(hours):
        now, pages = NOW + timedelta(hours=h), pages_at(h)
        links = t.link_ages(pages, links, now)
        prev = t.top_stories(pages, prev, now, links)
        lists.append(prev)
    return lists


is_quake = lambda l: any("ভূমিকম্প" in s["title"] or "earthquake" in s["title"] for s in l)
stuck = days(lambda h: [page("alo", QUAKE[0], f"{PLACES[h % 12]} শহরে {THINGS[h // 12 % 12]} বাজারে অভিযান {h}77"), page("star", QUAKE[1]), page("post", QUAKE[2]), *FILL], 60)
ok("a story left on the front pages for days is gone after 24 hours", is_quake(stuck[20]) and not any(map(is_quake, stuck[25:])))
ok("and new ones keep coming", stuck[50] and all(s["day"] >= "2026-12-25" for s in stuck[50]) and not {s["url"] for s in stuck[50]} & {s["url"] for s in stuck[10]})
going_on = days(lambda h: [page("alo", QUAKE[0] + (" আবারও" if h > 20 else "")), page("star", QUAKE[1] + (" again" if h > 20 else "")), page("post", QUAKE[2]), *FILL], 50)
ok("a story that goes on with new reports stays", is_quake(going_on[30]) and not is_quake(going_on[48]))
back = days(lambda h: [page("alo", *([QUAKE[0]] if h < 5 or h > 40 else [])), *FILL], 45)
ok("an old link that comes back is not new", not is_quake(back[43]))
down = days(lambda h: [page("alo", *QUAKE)] if h < 2 else [{"name": "alo", "scanned": []}], 30)
ok("no internet: kept, but not for more than a day", down[10] and not down[27])

# ten at most; a new big story comes in and only some change
many = [page(f"m{i}", *[f"{a} জেলায় {b} নিয়ে বিশেষ সিদ্ধান্ত ঘোষণা" for a, b in zip(("বরিশাল", "কুমিল্লা", "যশোর", "বগুড়া", "পাবনা", "ফেনী", "নোয়াখালী", "টাঙ্গাইল", "গাজীপুর", "নরসিংদী", "মাগুরা", "ভোলা"),
        ("ধান", "মাছ", "চাল", "আলু", "পেঁয়াজ", "লবণ", "ইলিশ", "শাড়ি", "পোশাক", "কলা", "লিচু", "মহিষ"))]) for i in range(2)]
a = t.top_stories(many, [], NOW)
ok("ten at most", len(a) == 10)
b = t.top_stories([*many, page("x", QUAKE[0]), page("y", QUAKE[1]), page("z", QUAKE[2])], a, NOW + timedelta(hours=1))
ok("new big story on top, the others stay", len({s["url"] for s in a} & {s["url"] for s in b}) == 9 and len(b[0]["media"]) == 3)
ok("no site readable: list kept", t.top_stories([{"name": "alo", "scanned": []}], b, NOW + timedelta(hours=2)) == b)
ok("old kind of saved list is no problem", len(t.top_stories(P, [{"title": "x", "url": "u", "portal": "alo", "day": "2026-12-24"}], NOW)) > 2)

# other countries: 24 hours, mixed portals, "Not mentioned"
bdn = lambda n, *x: {"name": n, "status": "ok", "scanned": [{"title": y, "url": f"https://{n}/{i}", "bd_mention": "Bangladesh" in y} for i, y in enumerate(x)]}
C = {"IN": {"portals": [bdn("A", "Bangladesh one", "Bangladesh two", "Bangladesh three", "Bangladesh four", "Bangladesh five"), bdn("B", "Delhi", "Bangladesh six"), bdn("C", "Bangladesh seven")]}}
v = c.bd_coverage("IN", C, {}, NOW)
ok("mixed portals, five at most", [i["portal"] for i in v["items"]] == ["A", "B", "C", "A", "A"])
none = {"IN": {"portals": [bdn("A", "Delhi news")]}}
wrap = {"countries": {"IN": {"bd_coverage": v}}}
ok("kept for 24 hours", c.bd_coverage("IN", none, wrap, NOW + timedelta(hours=23)) == v)
ok("then renewed", c.bd_coverage("IN", none, wrap, NOW + timedelta(hours=24))["items"] == [])
ok("all sites down: kept", c.bd_coverage("IN", {"IN": {"portals": [{"name": "A", "status": "blocked_403", "scanned": []}]}}, wrap, NOW + timedelta(hours=30)) == v)

# the headline inside a link, without its summary
h = c.top_headlines("https://a.com/", '<a href="/national/1"><h3>ভূমিকম্পে কাঁপল দেশ, উৎপত্তি নেত্রকোনা</h3><p>আজ সকালে</p></a>', 5)
ok("headline without summary", h[0]["headline"] == "ভূমিকম্পে কাঁপল দেশ, উৎপত্তি নেত্রকোনা" and "আজ সকালে" in h[0]["title"])
# once an hour, also when it is asked every few minutes
import json, tempfile
from datetime import timezone
c.OUT = Path(tempfile.mkdtemp()) / "cpm.json"
T = datetime(2026, 12, 24, 9, 0, tzinfo=timezone.utc)
ok("first run", c.due(T))
c.OUT.write_text(json.dumps({"updated": "2026-12-24T09:00:00Z"}))
ok("not twice in an hour", not c.due(T + timedelta(minutes=50)))
ok("again after an hour", c.due(T + timedelta(minutes=57)))
# menu names go behind the news, and no news is lost
html = "".join(f'<a href="{u}">{x}</a>' for u, x in [
    ("/", "British Broadcasting Corporation"), ("/topic/iran/", "Israel-US strikes on Iran"), ("/politics", "Russian Politics & Diplomacy"),
    ("/bangladesh/iedr5sd81y", "US asked Iran for direct talks"), ("/info/policy.html", "Privacy policy and personal data"),
    ("/news/peace-talks-fail/", "Peace talks fail again today"), ("/a/33928245.html", "Iraqi delegation in Tehran now")])
got = [i["title"] for i in c.top_headlines("https://example.com/", html, 60)]
ok("news first", got[:3] == ["US asked Iran for direct talks", "Peace talks fail again today", "Iraqi delegation in Tehran now"])
ok("menu names last, nothing lost", len(got) == 6)
mirror = '<a href="/one-on-one-with-ayanthi-philip/380">One on One with Ayanthi Philip</a><a href="/breaking-news/IGP-urged/108-358120">IGP urged to submit report</a>'
ok("columns of Daily Mirror", [i["title"] for i in c.top_headlines("https://www.dailymirror.lk/", mirror)] == ["IGP urged to submit report"])
print("cpm: all passed" if not bad else f"cpm: {len(bad)} failed")
sys.exit(1 if bad else 0)
