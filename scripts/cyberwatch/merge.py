"""Link ids, source counting and merging reports of the same story into one card."""

import functools
import hashlib
import re

from .places import CANON, COUNTRIES, DEMONYMS
from .dates import publish_date


# Words that appear in almost every attack headline; they do not tell two stories apart.
GENERIC_WORDS = set("""
cyber cyberattack cyberattacks attack attacks attacked attackers hack hacks hacked hacker hackers
hacking breach breaches breached data security cybersecurity ransomware group groups claims claim
says said new after over into from with that this have has been amid former its the and for
""".split())


def distinct_tokens(title):
    """Words of a headline that can tell one story from another."""
    return {w for w in re.findall(r"\w+", title.lower()) if len(w) > 2 and w not in GENERIC_WORDS}


def same_story(a, b):
    """Two headlines are one story when they share at least two distinctive words and most of them."""
    if not a or not b:
        return False
    common = len(a & b)
    return common >= 2 and common / len(a | b) >= 0.35


_PLACE_RE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, list(COUNTRIES) + list(DEMONYMS)), key=len, reverse=True)) + r")\b")


@functools.lru_cache(maxsize=20000)
def places_in(title):
    """Countries a headline names (by name or nationality), as canonical names. One regex, cached per title."""
    out = set()
    for w in _PLACE_RE.findall(title):
        c = DEMONYMS.get(w, w)
        out.add(CANON.get(c, c))
    return frozenset(out)


def different_places(title_a, title_b):
    """True when both headlines name countries and share none: two separate incidents."""
    a, b = places_in(title_a), places_in(title_b)
    return bool(a) and bool(b) and not (a & b)


def link_id(link):
    """Short stable id of a link. Used so one report is counted once, however many links a card shows."""
    return hashlib.sha1(link.encode("utf-8")).hexdigest()[:12]


def card_links(card):
    links = list(card.get("sources") or [])
    if not links and card.get("source"):
        links = [card["source"]]
    return links


def card_ids(card):
    """Ids of every report counted for this card (the 3 shown links plus the ones only counted)."""
    return set(card.get("link_ids") or []) | {link_id(l) for l in card_links(card) if l}


# Statuses set by hand (a group's claim, a checked story). Counting new links never overwrites them.
MANUAL_STATUS = {"Claimed", "Verified"}


def set_sources(card, links, ids, names=None):
    """Up to 3 shown links, every counted link id, the count, the status, and the publisher of each shown link."""
    card["sources"] = links[:3]
    known = dict(card.get("source_names") or {})
    known.update(names or {})
    card["source_names"] = {l: known[l] for l in card["sources"] if known.get(l)}
    card["link_ids"] = sorted(ids)
    card["source_count"] = max(1, len(ids))
    if card.get("status") not in MANUAL_STATUS:
        card["status"] = f"Confirmed by {card['source_count']} sources" if card["source_count"] >= 2 else "Reported"


def add_link(card, link, name=""):
    """Attach one more source report to an existing card (one incident, up to 3 links shown).

    Returns True when the report was new for this card. A link already counted changes nothing.
    """
    if not link:
        return False
    ids = card_ids(card)
    lid = link_id(link)
    if lid in ids:
        return False
    ids.add(lid)
    links = card_links(card) + [link]
    # The publisher's own link goes first, ahead of a Google News link, so the card opens on the original report.
    if "news.google.com" not in link and links[0] and "news.google.com" in links[0]:
        links = [link] + [l for l in links if l != link]
    set_sources(card, links, ids, {link: name} if name else None)
    return True


# Fields a merged card takes from the other card when its own value is empty.
FILL_FIELDS = ("country", "attacker", "target", "target_key", "group", "group_key", "impact", "impact_key")


def merge_card(keep, other):
    for f in FILL_FIELDS:
        if not keep.get(f) and other.get(f):
            keep[f] = other[f]
    links = card_links(keep)
    for l in card_links(other):
        if l and l not in links:
            links.append(l)
    set_sources(keep, links, card_ids(keep) | card_ids(other), other.get("source_names"))


# Large vendors, agencies and security researchers appear in many unrelated headlines at once,
# so their name alone never joins two cards (they also need three shared distinctive words).
BIG_NAMES = set("""
microsoft google apple amazon oracle cisco ivanti fortinet meta facebook instagram whatsapp windows android
chrome linux github gitlab zoom vmware samsung intel nvidia adobe salesforce sap ibm dell tiktok twitter
telegram openai anthropic okta cloudflare crowdstrike sonicwall citrix atlassian apache mozilla firefox
fbi cisa nsa cia doj europol interpol nato ncsc gchq pentagon kremlin
kaspersky mandiant sophos eset socradar proofpoint checkpoint trellix unit42 talos
reuters bloomberg bbc cnn
""".split())


ENTITY_WINDOW_DAYS = 7


_LOWER_WORDS = set()  # words seen in lower case in the headlines being compared: ordinary words, not names


def lower_vocabulary(cards):
    words = set()
    for c in cards:
        words.update(re.findall(r"\b[a-z][a-z'’-]{2,}\b", c.get("title", "")))
    return words


# Capitalised words that are not the name of one organisation (places, titles, ordinary words).
NOT_NAMES = set("""
post force south north east west central july june august january texas florida california ohio york paris london
hong kong korean greek dutch french german thai swiss irish welsh scottish danish finnish polish turkish
threats threat exclusive health holdings surges third account java law center centre high school employee
markets prime inc corp ltd llc group systems services solutions national international
life college home auditor union university county district city office department board council clinic bank
""".split())


def entities(title, lead_only=True):
    """Names of organisations at the start of a headline: capitalised words never written in lower case."""
    country_words = {c.lower() for c in COUNTRIES} | {c.lower() for c in CANON}
    words = re.findall(r"[\w'’&-]+", title)
    out = set()
    for pos, w in enumerate(words):
        if lead_only and pos > 2:
            break
        if not w[:1].isupper() or "-" in w:
            continue
        k = re.sub(r"['’]s$", "", w.lower()).strip("'’&-")
        if len(k) < 3 or k in _LOWER_WORDS or k in GENERIC_WORDS or k in country_words or k in NOT_NAMES:
            continue
        if re.search(r"(ian|ians|ese|ish|ans)$", k):  # Canadian, Chinese, British, Americans
            continue
        out.add(k)
    return out


def within_days(a, b, days=ENTITY_WINDOW_DAYS):
    pa, pb = publish_date(a), publish_date(b)
    if pa is None or pb is None:
        return False
    return abs((pa - pb).days) <= days


def same_entity_story(card_a, card_b, toks_a, toks_b):
    """Same named organisation, published within a week. Big names also need three shared words."""
    if not within_days(card_a, card_b):
        return False
    shared = entities(card_a.get("title", "")) & entities(card_b.get("title", ""))
    if not shared:
        return False
    if shared <= BIG_NAMES:
        return len(toks_a & toks_b) >= 3
    return True


def collapse(cards):
    """Merge cards that describe the same story. Oldest card stays; input and output are newest first.

    Two cards are one story when the headlines overlap by words (same_story), or when they name the same
    organisation within a week (same_entity_story).
    """
    global _LOWER_WORDS
    _LOWER_WORDS = lower_vocabulary(cards)
    kept = []
    kept_tokens = []
    by_title = {}
    for card in reversed(cards):  # oldest first
        t = card.get("title", "").lower()
        toks = distinct_tokens(card.get("title", ""))
        target = by_title.get(t)
        if target is None:
            for i, kt in enumerate(kept_tokens):
                if different_places(card.get("title", ""), kept[i].get("title", "")):
                    continue
                if same_story(toks, kt) or same_entity_story(card, kept[i], toks, kt):
                    target = kept[i]
                    break
        if target is None:
            kept.append(card)
            kept_tokens.append(toks)
            by_title[t] = card
        else:
            merge_card(target, card)
    return list(reversed(kept))
