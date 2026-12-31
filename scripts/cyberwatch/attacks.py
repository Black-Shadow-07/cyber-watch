"""Which reports tell of one and the same attack, so that every page counts an attack once.

Papers tell one attack in many ways, and each becomes its own card. The cards stay as they are; they only get two marks:

    "attack"  the same number on every report of one attack (only when there are two reports or more)
    "kind"    "new", "update" or "talk" (newstype.py). Only "new" counts

The numbers of past days stay as they are: after SETTLED_HOURS a card keeps its kind, whatever the AI writes later, and
reports that were joined stay joined.

Two reports belong together when they come within a few days and share a rare name, or several rare words, or a large
number. Reports joined by events.py stay joined. An attack in Bangladesh is never joined with one elsewhere, and news
about Bangladesh is never marked as talk, so nothing about Bangladesh disappears from a count."""
import datetime as dt
import math
import re
from collections import Counter, defaultdict

from .dates import publish_date
from .forecast.categories import sector
from .merge import link_id
from .newstype import FRESH_RE, VICTIM_RE, is_update

SETTLED_HOURS = 48
NEAR_DAYS = 5         # reports further apart are not compared
QUIET_CARDS = 12      # a country with this few cards is seldom in the news
MANY_SOURCES = 8      # news that so many papers bring is an attack, whatever its headline sounds like
BANGLADESH = "Bangladesh"

# Words that say nothing about which attack it is.
COMMON = set("""cyber cyberattack cyberattacks attack attacks attacked attacker attackers hack hacks hacked hacker hackers
hacking breach breaches breached data security cybersecurity ransomware malware group groups gang claims claim claimed says
said after over into from with that this have been amid their more than about million billion thousand people personal
information customer customers user users account accounts records record member members details exposed exposes exposing
stolen steal steals theft leak leaked leaks affected affects affecting impacts impacted report reports reported reportedly
confirms confirmed confirm discloses disclosed suffers suffered following hits targeted targets company companies firm firms
service services system systems online website websites government national state federal police bank banks banking financial
hospital health healthcare school schools university college ministry minister council city county court courts department
agency office were what when where which while will your would could should first last latest week weeks month months year
years days hours incident incidents compromised access accessed unauthorized investigation investigates probe warns warning
alert alleged allegedly suspected linked major massive wave surge down offline news today update updates live private public
digital internet network networks software server servers platform platforms vendor third party number numbers social names
addresses email emails passwords password january february march april june july august september october november december
monday tuesday wednesday thursday friday saturday sunday east west north south early next back still some most many other
several another including against between under before during through since until being does they them then there these those
source code crore fraud funds fund transfer transfers transaction transactions payment payments card cards malicious cloud
workstation employees staff retail site sites apps shares stock market emergency traveler travelers immigration bureau
widespread temporary temporarily suspends suspended halt restored restore reveals revealed login credentials credential
suspect suspects thousands hundreds possible potentially fear feared concern issue issues issued crisis largest second three
four five seven eight nine supermarket insurer insurance airline airport airlines telecom crypto cryptocurrency hotel
retailer giant biggest chain medical patient patients""".split())
SHORT_WORDS = {"THE", "AND", "FOR", "CEO", "CTO", "SSN", "API", "NEW", "ALL", "NOT", "WHO", "HOW", "WHY", "USD", "CVE", "APT", "USA"}

TALK_RE = re.compile("|".join([
    r"\b(?:statistics|opinion|explained|how to|what (?:it|to|a|you)|lessons?|guide|webinar|seminar|podcast|predicts?|prediction|"
    r"outlook|watchlists?|year in review|top stories|tracking|roundup|round-up)\b",
    r"\b(?:surges?|jumps?|doubles?|doubled|rises?|rising|increase[sd]?|soar\w*|record \$|\d+ ?(?:%|percent|per cent)|\d+-fold)\b"
    r"(?=.*\b(?:20\d\d|yoy|attacks|breaches|hacks|cyberattacks)\b)",
    r"\b(?:cyber ?attacks|breaches|hacks|losses)\b.*\b(?:surge|jump|double|rise|soar|increase|in 20\d\d)\b",
    r"\b(?:wave of|waves of|episode|year of|so far this year|\d+ (?:major|biggest|top)|attacks? in 20\d\d|in 202\d:|no one was|"
    r"more than \d+ in \d+|ai-era|nothing is safe|lost \$[\d.]+ ?(?:b|billion))\b",
    r"\b(?:calls? for|urges?|urged|wants? to|vows?|pledges?|strengthen\w*|tighten\w*|roll out|ramps? up|shor\w+ up|"
    r"new (?:security )?rules|precaution|guardrails|blames?)\b"]), re.I)
# Our own line, and the ways the AI words it.
NO_ATTACK_RE = re.compile(r"^No (?:(?:single|specific|actual|new|cyber)[ -])*(?:cyber[ -]?)?(?:attack|incident|breach) (?:is|was) (?:reported|described|stated)", re.I)
_OUTLET = re.compile(r"\s+[|–—-]\s+[^|–—]{2,40}$")       # " - Name of the paper" at the end of a headline
_WORD = re.compile(r"[^\W_][\w'’]{2,}")
_NUMBER = re.compile(r"\d[\d,.]*\d")


def is_talk(card):
    """News that is no attack of its own."""
    if card.get("country") == BANGLADESH:
        return False
    return bool(TALK_RE.search(card.get("title", ""))) and (card.get("source_count") or 1) < MANY_SOURCES


def kind_of(card):
    """A first look at one card alone. The AI's word when it has read the news."""
    if card.get("ai_kind"):
        return card["ai_kind"]
    if is_talk(card) or NO_ATTACK_RE.match(card.get("impact") or "") and not (
            card.get("country") == BANGLADESH and VICTIM_RE.search(card.get("title") or "")):
        return "talk"
    return "update" if is_update(card) else "new"


def _stem(word):
    return re.sub(r"(?:ed|ing|es|s)$", "", word)[:8] if len(word) > 5 else word


def _words(title):
    """(words that can tell one attack from another, those written with a capital, or None for a headline all in capitals)."""
    raw = _WORD.findall(_OUTLET.sub("", title or ""))
    telling = set()
    for w in raw:
        low = re.sub(r"['’]s?$", "", w.lower())
        short_name = len(w) == 3 and w.isascii() and w.isupper() and w.isalpha() and w not in SHORT_WORDS   # DGT, BOI
        if (len(low) > 3 or short_name) and low not in COMMON and not low.isdigit():
            telling.add(_stem(low))
    capital = [w for w in raw if w[0].isupper() or w[0].isdigit() and not w.isdigit()]
    if sum(w[0].isupper() for w in raw) > .75 * len(raw):
        return telling, None
    return telling, {_stem(re.sub(r"['’]s?$", "", w.lower())) for w in capital}


def _large_numbers(text):
    found = (re.sub(r"[,.]", "", n) for n in _NUMBER.findall(text or ""))
    return {n for n in found if len(n) >= 4 and not re.fullmatch(r"20[23]\d", n)}


class _Report:
    """What is compared of one card, worked out once."""
    __slots__ = ("day", "words", "names", "keys", "numbers", "country", "talk")

    def __init__(self, card):
        title = card.get("title", "")
        self.day = publish_date(card)
        self.words, self.names = _words(title)
        self.words -= _words(card.get("group") or "")[0]      # the same hackers do not make it the same attack
        self.keys = {k for k in card.get("keywords") or [] if k not in COMMON}
        self.numbers = _large_numbers(f"{title} {card.get('impact') or ''}")
        self.country = card.get("country") or ""
        self.talk = (card.get("kind") or kind_of(card)) == "talk"


class _Groups:
    """Reports put together step by step; the lowest position stands for its group."""

    def __init__(self, size):
        self.up = list(range(size))

    def root(self, n):
        while self.up[n] != n:
            self.up[n] = n = self.up[self.up[n]]
        return n

    def join(self, a, b):
        a, b = self.root(a), self.root(b)
        self.up[max(a, b)] = min(a, b)


def _same_attack(a, b, weight, rare):
    """How alike two reports are (more than 0), or 0 when they are not about one attack."""
    if (a.country == BANGLADESH) != (b.country == BANGLADESH):
        return 0
    shared = a.words & b.words
    lighter = min(sum(map(weight.get, a.words)), sum(map(weight.get, b.words))) or 1
    alike = sum(map(weight.get, shared)) / lighter
    rare_shared = shared & rare
    n_rare, n_keys, number = len(rare_shared), len(a.keys & b.keys), bool(a.numbers & b.numbers)
    if a.country == b.country or not a.country or not b.country:
        name = any((a.names is None or w in a.names) and (b.names is None or w in b.names) for w in rare_shared)
        same = (n_rare >= 2 and alike >= (.3 if name else .5)
                or name and (alike >= .3 and n_keys >= 2 or n_keys >= 3)
                or number and (n_rare or n_keys >= 2))
    else:   # the country is sometimes wrong, so a strong likeness still counts
        same = number and (n_rare or n_keys >= 3) or n_rare >= 3 and alike >= .6
    return max(alike, .01) if same else 0


def group(cards, before=None):
    """Lists of card positions, one list per attack with two reports or more. before: {position: number of the last run}."""
    reports = [_Report(c) for c in cards]
    size, groups = len(reports), _Groups(len(reports))
    seen_in = Counter(w for r in reports for w in r.words)
    weight = {w: math.log(size / n) for w, n in seen_in.items()}
    rare = {w for w, n in seen_in.items() if n <= max(12, size * .006)}

    first_of_event = {}
    for n, card in enumerate(cards):
        if card.get("event"):
            groups.join(n, first_of_event.setdefault(card["event"], n))

    first_of_number = {}
    for n, number in (before or {}).items():   # joined before: stays joined, unless one of them turned out to be in Bangladesh
        groups.join(n, first_of_number.setdefault((number, reports[n].country == BANGLADESH), n))

    where = defaultdict(list)
    for n, r in enumerate(reports):
        for w in r.words | r.numbers:
            where[w].append(n)
    compared, talk_pairs = set(), []
    for positions in where.values():
        if len(positions) > max(60, size * .03):
            continue
        for k, x in enumerate(positions):
            a = reports[x]
            for y in positions[k + 1:]:
                b = reports[y]
                if a.day is None or b.day is None or abs((a.day - b.day).days) > NEAR_DAYS or (x, y) in compared:
                    continue
                compared.add((x, y))
                alike = _same_attack(a, b, weight, rare)
                if not alike:
                    continue
                if a.talk or b.talk:
                    talk_pairs.append((alike, x, y))
                else:
                    groups.join(x, y)

    # A country seldom in the news: two reports of an attack on its government within two days are one attack.
    cards_of = Counter(r.country for r in reports)
    quiet = defaultdict(list)
    for n, r in enumerate(reports):
        if (r.country and r.country not in (BANGLADESH, "Multiple countries") and cards_of[r.country] <= QUIET_CARDS and not r.talk
                and r.day and sector(cards[n].get("title", ""), cards[n].get("target", "")).startswith("Government")):
            quiet[r.country].append(n)
    for positions in quiet.values():
        for k, x in enumerate(positions):
            for y in positions[k + 1:]:
                if abs((reports[x].day - reports[y].day).days) <= 2:
                    groups.join(x, y)

    # Talk about an attack goes with the attack it is most like, but never ties two attacks together.
    members = Counter(groups.root(n) for n in range(size))
    placed = set()
    for _, x, y in sorted(talk_pairs, key=lambda p: -p[0]):
        talk, other = (x, y) if reports[x].talk else (y, x)
        if talk in placed or reports[other].talk and other in placed:
            continue
        placed.add(talk)
        if members[groups.root(talk)] == 1:
            groups.join(talk, other)
            members[groups.root(talk)] += 1

    out = defaultdict(list)
    for n in range(size):
        out[groups.root(n)].append(n)
    return [g for g in out.values() if len(g) > 1]


def _settled(card, now):
    try:
        return bool(card.get("kind")) and now - dt.datetime.fromisoformat(card["found_iso"]) > dt.timedelta(hours=SETTLED_HOURS)
    except (KeyError, TypeError, ValueError):
        return bool(card.get("kind"))


def _older_attack(card, first_day):
    """A later report about Bangladesh that itself says the attack was days ago. Only then: a wave can bring a new victim every day."""
    try:
        attack = dt.datetime.strptime(card.get("attack_date") or "", "%d %b %Y").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return False
    day = publish_date(card)
    return bool(day) and (day - attack).days >= 2 and (day - first_day).days >= 2 and not FRESH_RE.search(card.get("title") or "")


def mark(cards, now=None):
    """Write the marks on the cards. A known attack keeps its number. Returns the number of attacks with two reports or more."""
    now = now or dt.datetime.now(dt.timezone.utc)
    before = {n: c.pop("attack") for n, c in enumerate(cards) if c.get("attack")}
    open_ = [not _settled(c, now) for c in cards]
    for n, c in enumerate(cards):
        c.pop("talk", None)     # the mark of the first version
        if open_[n]:
            c["kind"] = kind_of(c)
    used, found = set(), sorted(group(cards, before), key=len, reverse=True)
    for g in found:
        days = [d for d in (publish_date(cards[n]) for n in g) if d]
        for n in g:
            c = cards[n]
            if open_[n] and c["kind"] == "new" and not c.get("ai_kind") and c.get("country") == BANGLADESH and _older_attack(c, min(days)):
                c["kind"] = "update"
    for g in found:
        old = [k for k, _ in Counter(before[n] for n in g if n in before).most_common() if k not in used]
        oldest = cards[g[-1]]
        number = old[0] if old else "a" + link_id((oldest.get("source") or "") + (oldest.get("title") or ""))
        used.add(number)
        for n in g:
            cards[n]["attack"] = number
    return len(found)


def attack_of(card):
    """What a card is counted by."""
    return card.get("attack") or card.get("event") or f"{card.get('source') or ''}|{card.get('title') or ''}"


def counts(card):
    return (card.get("kind") or kind_of(card)) == "new"


def count_once(cards):
    """One card per attack: the one with the most sources. Updates and news that is no attack are left out."""
    best = {}
    for c in cards:
        key = attack_of(c)
        if counts(c) and (key not in best or (c.get("source_count") or 1) > (best[key].get("source_count") or 1)):
            best[key] = c
    return list(best.values())
