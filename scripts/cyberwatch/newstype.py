"""What kind of news a card is, and when the attack happened. Fixed rules, so it works the same with the AI off.

    "new"     an attack that is told for the first time
    "update"  what came after an attack: services are back, a refund, an arrest, a court case. It stays in the lists, but it
              is not counted as an attack of that day and rings no alarm
    "talk"    no attack of its own: advice, opinions, totals of a year (attacks.py)

In doubt news is "new", so an attack is never hidden."""
import datetime as dt
import re

_ATTACK = (r"(?:cyber ?-?attacks?|cyber ?-?incidents?|cyber ?-?heists?|hack(?:s|ing|ed)?|(?:data |security )?breach(?:es)?|"
           r"ransomware|data leak|stolen)")
_BACK = r"(?:restor\w+|resum(?:e[sd]?|ing)|back online|reopen\w*|recover(?:s|ed|ing|y)?|refund\w*|reassur\w+|reimburs\w+|compensat\w+)"
_COURT = (r"(?:lawsuits?|sue[sd]?|suing|class[- ]action|settle[sd]?|settlements?|fined|sentenced|sentencing|pleads? guilty|"
          r"pleaded guilty|convicted|extradited|arrest(?:s|ed)?|charged|indicted|jailed)")
UPDATE_RE = re.compile("|".join([
    rf"\b{_BACK}\b.*\b(?:after|following|from|since|in|by|over|amid)\b.*\b{_ATTACK}\b", rf"\b{_ATTACK}\b.*\b{_BACK}\b",
    rf"\b{_COURT}\b.*\b{_ATTACK}\b", rf"\b{_ATTACK}\b.*\b{_COURT}\b"]), re.I)
# The headline also tells of a fresh attack: then it is new.
FRESH_RE = re.compile(r"\b(?:another|again|fresh|second|also (?:hit|targeted)|new (?:wave|(?:cyber ?|data )?(?:attack|breach))|hits|steals?|targets|strikes)\b", re.I)

# A headline that names an attack on someone. For Bangladesh it weighs more than our own line "No single attack is reported".
VICTIM_RE = re.compile(rf"^(?!no\b).*(?:\b{_ATTACK}\b.*\b(?:at|on|hits?|steals?|suspend\w*|drain\w*)\b|\b(?:hit by|stolen in|steals?)\b.*\b{_ATTACK}\b)", re.I)


def is_update(card):
    """By the headline."""
    title = card.get("title") or ""
    return bool(UPDATE_RE.search(title)) and not FRESH_RE.search(title)


MONTHS = {m: n for n, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_MONTH = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_DAY = r"(\d{1,2})(?:st|nd|rd|th)?"
_DATE = re.compile(rf"\b(?:{_DAY} (?:of )?{_MONTH}|{_MONTH} {_DAY})(?!\d)(?:,? (20\d\d))?\b", re.I)
# "was hit on 22 December", "the attack took place on ...": the words must stand close before the date.
_HAPPENED = re.compile(
    r"\b(?:(?:was|were|been|being) (?:hit|hacked|breached|attacked|targeted|compromised|struck)|"
    r"(?:attack|incident|breach|intrusion|hack|heist)s?(?: \w+){0,3} (?:happened|occurred|took place|began|started|was (?:detected|discovered|identified))|"
    r"(?:detected|discovered|identified|suffered|experienced)(?: \w+){0,5} (?:attack|incident|breach|intrusion|activity|access)|"
    r"(?:gained|had) (?:unauthori[sz]ed )?access)\b[^.;]{0,60}?\b(?:on|since|from|as of)\s+(?:(?:mon|tues|wednes|thurs|fri|satur|sun)day,? ?)?(?:the )?$", re.I)


def attack_day(text, published):
    """The day the attack happened, when the article says it plainly near the date ("was hit on 22 December"), else None.
    Never after the day the news was published, and not more than two years before it."""
    found = []
    for m in _DATE.finditer(text or ""):
        if not _HAPPENED.search(text[max(0, m.start() - 160):m.start()]):
            continue
        day, month = int(m.group(1) or m.group(4)), MONTHS[(m.group(2) or m.group(3))[:3].lower()]
        for year in ([int(m.group(5))] if m.group(5) else [published.year, published.year - 1]):
            try:
                d = dt.date(year, month, day)
            except ValueError:
                break
            if d <= published:
                if (published - d).days <= 730:
                    found.append(d)
                break
    return found[0] if found and len(set(found)) <= 2 else None   # a later date often belongs to an older attack


def read_day(value):
    """A day written by a web page or the AI ("2026-12-30T15:57:25+06:00", "2026-12-30") as a time, or None."""
    s = str(value or "").strip().replace("Z", "+00:00")
    try:
        t = dt.datetime.fromisoformat(s)
    except ValueError:
        m = re.match(r"(20\d\d-\d\d-\d\d)", s)
        if not m:
            return None
        try:
            t = dt.datetime.fromisoformat(m.group(1))
        except ValueError:
            return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone(dt.timedelta(hours=6)))
