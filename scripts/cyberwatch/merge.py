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


def shared_entity_match(ents_a, ents_b, toks_a, toks_b):
    """Both headlines name the same organisation. Big names alone also need three shared words."""
    shared = ents_a & ents_b
    if not shared:
        return False
    if shared <= BIG_NAMES:
        return len(toks_a & toks_b) >= 3
    return True


def same_entity_story(card_a, card_b, toks_a, toks_b):
    """Same named organisation, published within a week."""
    if not within_days(card_a, card_b):
        return False
    return shared_entity_match(entities(card_a.get("title", "")), entities(card_b.get("title", "")), toks_a, toks_b)


# Second word rule, for the same story told in different words ("Cyberattack hits Canadian government networks"
# and "Canadian Government Data Compromised by AI-Enabled Hackers"): published within CLOSE_DAYS of each other,
# sharing at least 3 distinctive words and a quarter of them, and at least 2 of the shared words rare in the news
# (in at most RARE_SHARE of all headlines). Measured on 2,734 cards (16 Dec 2026): about 17 in 18 of the pairs it
# joins are the same story. Question and filler words never count as rare.
CLOSE_DAYS = 3
RARE_SHARE = 0.015
FILLER_WORDS = set("""
what how why who when where which know need more than about your you are was were will can could would should
not but all one two out off now today week year first last latest report reports update updates
class action lawsuit lawsuits settle settles settlement proposed alleged alleges
""".split())
_RARE_WORDS = set()  # set by collapse() from the cards being compared


def rare_vocabulary(token_sets):
    counts = {}
    for toks in token_sets:
        for w in toks:
            counts[w] = counts.get(w, 0) + 1
    limit = max(10, int(len(token_sets) * RARE_SHARE))
    return {w for w, n in counts.items() if n <= limit and w not in FILLER_WORDS}


def close_retelling(toks_a, toks_b, published_a, published_b):
    """Same story in different words, published within a few days (the second word rule above)."""
    if published_a is None or published_b is None or abs((published_a - published_b).days) > CLOSE_DAYS:
        return False
    shared = toks_a & toks_b
    if len(shared) < 3 or len(shared) / len(toks_a | toks_b) < 0.25:
        return False
    return len(shared & _RARE_WORDS) >= 2


class _Sig:
    """What collapse() compares, worked out once per card instead of once per pair of cards."""
    __slots__ = ("card", "tokens", "places", "entities", "published")

    def __init__(self, card):
        title = card.get("title", "")
        self.card = card
        self.tokens = distinct_tokens(title)
        self.places = places_in(title)
        self.entities = entities(title)
        self.published = publish_date(card)

    def same_story_as(self, other):
        # Rules in order: different countries never merge; then word overlap; then same organisation in a week.
        if self.places and other.places and not (self.places & other.places):
            return False
        if same_story(self.tokens, other.tokens):
            return True
        if self.published is None or other.published is None:
            return False
        if close_retelling(self.tokens, other.tokens, self.published, other.published):
            return True
        if abs((self.published - other.published).days) > ENTITY_WINDOW_DAYS:
            return False
        return shared_entity_match(self.entities, other.entities, self.tokens, other.tokens)


def collapse(cards):
    """Merge cards that describe the same story. Oldest card stays; input and output are newest first.

    Two cards are one story when the headlines overlap by words (same_story), tell the same story in other
    words within a few days (close_retelling), or name the same organisation within a week (same_entity_story). Each card's words, places, names and date are worked out
    once, so a run over thousands of cards takes about a second.
    """
    global _LOWER_WORDS, _RARE_WORDS
    _LOWER_WORDS = lower_vocabulary(cards)
    _RARE_WORDS = rare_vocabulary([distinct_tokens(c.get("title", "")) for c in cards])
    kept = []
    by_title = {}
    for card in reversed(cards):  # oldest first
        title = card.get("title", "").lower()
        target = by_title.get(title)
        if target is None:
            sig = _Sig(card)
            target = next((k.card for k in kept if sig.same_story_as(k)), None)
        if target is None:
            kept.append(sig)
            by_title[title] = card
        else:
            merge_card(target, card)
    return [k.card for k in reversed(kept)]
