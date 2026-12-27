"""Puts the reports of one attack together. Papers tell one event in many ways ("Krishi Bank hit", "12 banks probed", "money
refunded"), and each becomes its own card. Cards stay as they are; each only gets the number of its event.

Two cards belong to one event when, a few days apart, they name the same organisation, or when a country that is seldom in
the news suddenly has many reports. When in doubt they stay apart: two attacks on one event would hide one of them."""
import datetime as dt
import re
from collections import Counter, defaultdict

from .dates import publish_date
from .forecast.categories import sector
from .forecast.data import military_body
from .merge import BIG_NAMES, GENERIC_WORDS, NOT_NAMES, link_id
from .places import CANON, COUNTRIES, DEMONYMS, REGIONS

KEEP_DAYS = 90       # cards looked at
GAP_DAYS = 4         # a pause longer than this ends an event
WAVE_DAYS = 3
WAVE_CARDS = 6       # this many reports in WAVE_DAYS, from a country that usually has few, are one wave
USUAL_MAX = 0.15     # reports a day that country and kind of target may usually have for the wave rule
# Only where the rule was checked on real news: elsewhere many bank stories in a week were separate attacks (27 Dec 2026).
WAVES = {("Bangladesh", "Bank & finance")}

_PLACE_WORDS = {w.lower() for n in [*COUNTRIES, *DEMONYMS, *CANON, *(p for v in REGIONS.values() for p in v.split("|"))] for w in re.findall(r"\w+", n)}
_COMMON = set("""bank banks police ministry minister government federal state states city county council court courts department agency
agencies hospital health school schools university college company companies customers customer users user patients officials report
reports news update updates live breaking exclusive latest second third week weeks month months year years day days hours million
billion thousand thousands hundreds records people personal information data leak leaked leaks stolen steal theft exposed exposes
suspected alleged former senior chief national international public private digital online internet website websites system systems
services service network networks server servers cloud software security probe investigation inquiry class action lawsuit
settlement claim claims group gang attackers threat actor actors ransom ransomware malware phishing incident incidents outage
offline disruption disrupted disrupts hits hit after amid over from with into against what how why when where which who
prime president white house says said warns warning confirms confirmed confirm reveals reveal launches launch investigates
january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday sunday
ssns social security-numbers trump biden harris vance albanese starmer carney modi macron hegseth poilievre anthony barnaby
black friday january consumer consumers bitcoin crypto passport passports pension american-style americans
labour finance patel cook free park blue expansion norton
hotel hôtel bill gates everywhere facing aussie aussies albo turns pressure giants asahi bercy asian
christmas holiday global world asia europe africa american european""".split())


_PEOPLE = re.compile(r"(?:ians?|ans|ers)$")   # Albertans, Australians, Hackers: people, not one organisation


def names_in(card):
    """Words that name one organisation: capitalised in the headline, or the organisation picked out as the target."""
    title = card.get("title", "")
    words = re.findall(r"[^\W\d_][\w'’&.-]*", title)
    shouting = sum(w.isupper() for w in words) > len(words) / 2 or sum(w[:1].isupper() for w in words) > .75 * len(words)
    outlets = {x for n in [*(card.get("source_names") or {}).values(), *(card.get("publishers") or [])] for x in re.findall(r"\w+", str(n).lower())}
    out = set()
    for w in words:
        k = re.sub(r"['’]s$", "", w).strip("'’&.-").lower()
        if (w[:1].isupper() and len(k) >= 4 and "-" not in k and not _PEOPLE.search(k) and k not in outlets and k not in _COMMON and k not in _PLACE_WORDS and k not in GENERIC_WORDS
                and k not in NOT_NAMES and k not in BIG_NAMES):
            out.add(k)
    return out, shouting


def _chains(rows, gap):
    """Split (day, index) pairs into runs without a pause longer than gap days."""
    run = []
    for day, i in sorted(rows):
        if run and (day - run[-1][0]).days > gap:
            yield run
            run = []
        run.append((day, i))
    if run:
        yield run


def group(cards, today=None):
    """Lists of card positions, one list per event with two reports or more. A card is in one event only, and events are
    never joined through a third card, so separate attacks do not run together."""
    dated = [(publish_date(c), i) for i, c in enumerate(cards)]
    dated = [(d.date() if isinstance(d, dt.datetime) else d, i) for d, i in dated if d]
    if not dated:
        return []
    last = today or max(d for d, _ in dated)
    dated = [(d, i) for d, i in dated if (last - d).days <= KEEP_DAYS]
    day_of = {i: d for d, i in dated}
    country = lambda i: (cards[i].get("country") or "").strip()
    events = []

    # 1. A wave: a country and a kind of target that are seldom in the news suddenly have many reports.
    by_place = defaultdict(list)
    for d, i in dated:
        kind = sector(cards[i].get("title", ""), cards[i].get("target", ""))
        if country(i) and country(i) != "Multiple countries":
            by_place[(country(i), kind)].append((d, i))
    span = max(1, (last - min(d for d, _ in dated)).days + 1)
    for (place, kind), rows in by_place.items():
        per_day = Counter(d for d, _ in rows)
        busy = {d + dt.timedelta(days=k) for d in per_day for k in range(WAVE_DAYS)
                if sum(per_day[d + dt.timedelta(days=j)] for j in range(WAVE_DAYS)) >= WAVE_CARDS}
        if (place, kind) not in WAVES or not busy or sum(n for d, n in per_day.items() if d not in busy) / span > USUAL_MAX:
            continue
        for run in _chains([r for r in rows if r[0] >= min(busy)], GAP_DAYS):
            if len({d for d, _ in run} & busy):
                events.append([i for _, i in run])

    # 2. The same military or intelligence body hit within days.
    bodies = defaultdict(list)
    for d, i in dated:
        b = military_body(cards[i].get("title", ""), "", "")
        if b and b["role"] == "hit" and b["home"]:
            bodies["US defence" if b["home"] == "United States" else b["name"]].append((d, i))
    for rows in bodies.values():
        events += [[i for _, i in run] for run in _chains(rows, 2)]

    # 3. The same organisation named in the headline.
    names, use, lower = {}, Counter(), Counter()
    for _, i in dated:
        names[i], shouting = names_in(cards[i])
        use.update(names[i])
        # Words also written in lower case somewhere are ordinary words ("Free", "Park"), not names.
        text = ("" if shouting else cards[i].get("title", "")) + " " + cards[i].get("impact", "") + " " + cards[i].get("purpose", "")
        lower.update(set(re.findall(r"\b[a-z]{4,}\b", text)))
    by_name = defaultdict(list)
    for d, i in dated:
        for n in names[i]:
            if use[n] > 1 and lower[n] * 8 <= use[n]:
                by_name[n].append((d, i))
    for rows in by_name.values():
        for run in _chains(rows, GAP_DAYS):
            places = Counter(country(i) for _, i in run if country(i) not in ("", "Multiple countries"))
            main = places.most_common(1)[0][0] if places else ""
            # one organisation, one place: a word that turns up in many countries is not the name of one victim
            if places and places[main] < 0.6 * sum(places.values()):
                continue
            events.append([i for _, i in run])

    taken, out = set(), []
    wave_first = sorted(range(len(events)), key=lambda k: -len(events[k]))
    for k in wave_first:
        g = [i for i in events[k] if i not in taken]
        if len(g) > 1:
            taken.update(g)
            out.append(sorted(g, key=lambda i: day_of[i], reverse=True))
    return out


def mark(cards, today=None):
    """Write "event" (a stable number) on every card that shares its event with another card. Returns the number of events."""
    found = group(cards, today)
    before = {i: c.pop("event") for i, c in enumerate(cards) if c.get("event")}
    used = set()
    for g in found:                         # the largest event first: it keeps its number from the last run
        first = cards[g[-1]]
        old = [k for k, _ in Counter(before[i] for i in g if i in before).most_common() if k not in used]
        key = old[0] if old else "e" + link_id((first.get("source") or "") + (first.get("title") or ""))
        used.add(key)
        for i in g:
            cards[i]["event"] = key
    return len(found)
