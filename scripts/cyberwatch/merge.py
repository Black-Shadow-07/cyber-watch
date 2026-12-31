"""Link ids, source counting and merging reports of the same story into one card."""

import functools
import hashlib
import re

from .places import CANON, COUNTRIES, DEMONYMS, REGIONS, region_country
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


_PUB_NOISE = re.compile(r"^(the|www)\s*|\.(com|net|org|co|io|in|uk|bd|au|ca)\b|[\W_]+")  # \W keeps letters of any script


def is_google_link(link):
    return "news.google.com" in (link or "")


def publisher_key(link, name=""):
    """One key per news outlet: its name ("BleepingComputer"), else its web address. A Google News link with
    no publisher name cannot be matched to an outlet, so it counts on its own."""
    if name and name.strip():
        key = _PUB_NOISE.sub("", name.strip().lower())
        if key:
            return key
    m = re.match(r"https?://(?:www\.)?([^/:?#]+)", link or "")
    if m and not is_google_link(link):
        return _PUB_NOISE.sub("", m.group(1).lower())
    return "link:" + link_id(link or "")


def card_publishers(card, links=None, names=None):
    """The outlets counted for this card. Cards saved before outlets were counted get them worked out once:
    one per outlet among their links, plus one for each counted link that is no longer shown (its outlet is unknown)."""
    if card.get("publishers") is not None:
        return set(card["publishers"])
    known = dict(card.get("source_names") or {})
    known.update(names or {})
    links = [l for l in (links if links is not None else card_links(card)) if l]
    pubs = {publisher_key(l, known.get(l, "")) for l in links}
    shown_ids = {link_id(l) for l in links}
    pubs |= {"id:" + i for i in (card.get("link_ids") or []) if i not in shown_ids}
    return pubs


def one_link_per_outlet(links, names):
    """Keep one link per news outlet, in order; the outlet's own link wins over a Google News link."""
    chosen = {}
    for l in links:
        if not l:
            continue
        k = publisher_key(l, names.get(l, ""))
        if k not in chosen or (is_google_link(chosen[k]) and not is_google_link(l)):
            chosen[k] = l
    return list(chosen.values())


def set_sources(card, links, ids, names=None, publishers=None):
    """Up to 3 shown links (one per outlet), every counted link id, the outlets counted, the count, the status,
    and the publisher of each shown link. The count is the number of different outlets, not of links."""
    known = dict(card.get("source_names") or {})
    known.update(names or {})
    pubs = set(publishers) if publishers is not None else card_publishers(card, links, known)
    pubs |= {publisher_key(l, known.get(l, "")) for l in links if l}
    links = one_link_per_outlet(links, known)
    card["sources"] = links[:3]
    card["source_names"] = {l: known[l] for l in card["sources"] if known.get(l)}
    card["link_ids"] = sorted(ids)
    card["publishers"] = sorted(pubs)
    card["source_count"] = max(1, len(pubs))
    if card.get("status") not in MANUAL_STATUS:
        card["status"] = f"Confirmed by {card['source_count']} sources" if card["source_count"] >= 2 else "Reported"


def add_link(card, link, name=""):
    """Attach one more source report to an existing card (one incident, up to 3 links shown).

    Returns True when the report came from an outlet not yet counted for this card. A link already counted
    changes nothing. A second link from an outlet already counted is remembered (so it is not added again)
    but not shown or counted twice; if it is the outlet's own link, it replaces that outlet's Google News link.
    """
    if not link:
        return False
    ids = card_ids(card)
    lid = link_id(link)
    if lid in ids:
        return False
    ids.add(lid)
    pubs = card_publishers(card)
    is_new_outlet = publisher_key(link, name) not in pubs
    links = card_links(card) + [link]
    # The publisher's own link goes first, ahead of a Google News link, so the card opens on the original report.
    if not is_google_link(link) and links[0] and is_google_link(links[0]):
        links = [link] + [l for l in links if l != link]
    set_sources(card, links, ids, {link: name} if name else None, pubs)
    return is_new_outlet


# Fields a merged card takes from the other card when its own value is empty.
FILL_FIELDS = ("country", "attacker", "target", "target_key", "group", "group_key", "impact", "impact_key", "attack_date")


# Impact text that is background (other victims, an earlier report), not what this attack did.
BACKGROUND_RE = re.compile(r"\b(?:\d[\d,]*\s+(?:organi[sz]ations|companies|agencies|entities|victims)|report (?:published|released)|"
                           r"over the past|in (?:a|its) report|according to (?:a|the) report|researchers (?:found|said))\b", re.I)


def background_impact(text):
    return bool(BACKGROUND_RE.search(text or ""))


# Fields read from the article. A merged card takes them from the other card when only the other was read.
ARTICLE_FIELDS = ("impact", "impact_key", "impact_src", "purpose", "keywords", "audience", "numbers")


def merge_card(keep, other):
    for f in FILL_FIELDS:
        if not keep.get(f) and other.get(f):
            keep[f] = other[f]
    if keep.get("details") and other.get("details"):  # cards made before the current reading rules stay as they were
        if background_impact(keep.get("impact", "")) and other.get("impact") and not background_impact(other["impact"]):
            for f in ("impact", "impact_key", "impact_src"):
                if other.get(f):
                    keep[f] = other[f]
        if other.get("read") == "article" and keep.get("read") != "article":
            for f in ARTICLE_FIELDS:
                if other.get(f):
                    keep[f] = other[f]
            keep["read"] = "article"
            keep.pop("read_note", None)
        # The AI's fields replace the word rules' fields when only the other card has them.
        if other.get("ai") and (not keep.get("ai") or (keep.get("ai_from") == "headline" and other.get("ai_from") == "article")):
            for f in ("country", "country_likely", "target", "target_key", "group", "group_key", "impact", "impact_src", "ai", "ai_from", "ai_status", "ai_kind", "attack_date"):
                if other.get(f):
                    keep[f] = other[f]
            keep.pop("ai_try", None)
            if not other.get("country_likely"):
                keep.pop("country_likely", None)
    links = card_links(keep)
    for l in card_links(other):
        if l and l not in links:
            links.append(l)
    pubs = card_publishers(keep) | card_publishers(other)
    set_sources(keep, links, card_ids(keep) | card_ids(other), other.get("source_names"), pubs)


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


# Third rule: the same victim named in different words ("DOJ" and "Justice Department"; "Alberta confirms breach" and
# "Alberta government data breach claim") within VICTIM_DAYS, when both headlines say the victim was attacked.
# A headline where the victim is the one acting (seizes, charges, warns) names no victim. Only cards made with the
# current reading rules (they carry "details") are joined this way; older cards stay as they were.
VICTIM_DAYS = 4
VICTIM_WORDS_RE = re.compile(r"\b(?:hit|hits|breach\w*|hack(?:ed|s)?|cyber ?attack\w*|attack on|targeted|targets|compromised|"
                             r"investigat\w*|probe|exposed|data theft|stolen|incident|outage|intrusion|ransomware)\b", re.I)
ACTOR_WORDS_RE = re.compile(r"\b(?:seiz\w*|charg\w*|indict\w*|arrest\w*|sentenc\w*|extradit\w*|disrupts?|takedown|dismantl\w*|"
                            r"sanction\w*|warns?|advis\w*|guidance|reward|prosecut\w*|pleads?|convict\w*|used in)\b", re.I)
JUSTICE_RE = re.compile(r"\b(?:DOJ|Justice Department|Department of Justice|justice department)\b")
_CITIES = set("Ottawa Toronto Vancouver Montreal Calgary Edmonton Winnipeg Canberra Sydney Melbourne Brisbane Perth Adelaide "
              "London Delhi Mumbai Bengaluru Bangalore Kolkata Chennai Hyderabad Berlin Tokyo Osaka Pentagon".split())
_STATE_NAMES = [n for names in REGIONS.values() for n in names.split("|")
                if n.replace("\\", "") == n and n.split()[0] not in _CITIES and n not in {"Qld", "NSW", "Capitol Hill", "Washington DC"}]
_STATE_RE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, _STATE_NAMES), key=len, reverse=True)) + r")(?:['’]s)?\s+"
                       r"(?i:government|provincial|state government|minister|premier|province|health|confirms|says|admits)\b")


def victims(title):
    """Keys of the victim a headline names: a justice department by country, or a state or province government."""
    if not VICTIM_WORDS_RE.search(title) or ACTOR_WORDS_RE.search(title):
        return set()
    keys = set()
    if JUSTICE_RE.search(title):
        keys.add("justice:" + (region_country(title) or next(iter(places_in(title)), "") or "US"))
    m = _STATE_RE.search(title)
    if m:
        keys.add("state:" + m.group(1).lower())
    elif re.search(r"\b(?:Province|provincial government)\b", title):
        for n in _STATE_NAMES:
            if re.search(r"\b" + re.escape(n) + r"\b", title):
                keys.add("state:" + n.lower())
                break
    return keys


_SECTORS = {"hospital", "bank", "university", "airline", "power grid", "water utility", "telecom", "government", "police",
            "company", "school"}


class _Sig:
    """What collapse() compares, worked out once per card instead of once per pair of cards."""
    __slots__ = ("card", "tokens", "places", "entities", "published", "victims", "target_key")

    def keys(self):
        """Everything two reports of one story can have in common."""
        yield from self.tokens
        yield from (("name", x) for x in self.entities)
        yield from (("victim", x) for x in self.victims)
        if self.target_key:
            yield ("target", self.target_key)

    def __init__(self, card):
        title = card.get("title", "")
        self.card = card
        self.tokens = distinct_tokens(title)
        self.places = places_in(title)
        self.entities = entities(title)
        self.published = publish_date(card)
        self.victims = victims(title)
        # The organisation already picked out for this card (by AI or the word-rules), independent of
        # headline wording. A headline often names its organisation past the first few words (or not at
        # all, e.g. "Over Tk1 crore reportedly stolen from Krishi Bank"), where entities() cannot see it.
        key = (card.get("target_key") or card.get("target") or "").strip().lower()
        # A guess ("Suspected: financial institution") or a bare sector ("Bank") is not the name of one victim:
        # joining on it put different attacks on one card.
        guess = key.startswith(("suspected", "unknown", "not confirmed")) or key in _SECTORS
        self.target_key = key if len(key) >= 3 and not guess else ""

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
        if (self.card.get("details") and other.card.get("details") and self.victims & other.victims
                and abs((self.published - other.published).days) <= VICTIM_DAYS):
            return True
        if abs((self.published - other.published).days) > ENTITY_WINDOW_DAYS:
            return False
        if (self.target_key and self.target_key == other.target_key
                and self.card.get("country", "") == other.card.get("country", "")):
            return True
        return shared_entity_match(self.entities, other.entities, self.tokens, other.tokens)


def collapse(cards):
    """Merge cards that describe the same story. Oldest card stays; input and output are newest first.

    Two cards are one story when the headlines overlap by words (same_story), tell the same story in other
    words within a few days (close_retelling), or name the same organisation within a week (shared_entity_match). Every rule needs a shared
    word, name or victim, so a card is only compared with the cards that have one in common.
    """
    global _LOWER_WORDS, _RARE_WORDS
    _LOWER_WORDS = lower_vocabulary(cards)
    _RARE_WORDS = rare_vocabulary([distinct_tokens(c.get("title", "")) for c in cards])
    kept = []
    by_title = {}
    where = {}  # word, name or victim -> positions in kept
    for card in reversed(cards):  # oldest first
        title = card.get("title", "").lower()
        target = by_title.get(title)
        if target is None:
            sig = _Sig(card)
            near = sorted({n for key in sig.keys() for n in where.get(key, ())})
            target = next((kept[n].card for n in near if sig.same_story_as(kept[n])), None)
        if target is None:
            for key in sig.keys():
                where.setdefault(key, []).append(len(kept))
            kept.append(sig)
            by_title[title] = card
        else:
            merge_card(target, card)
    return [k.card for k in reversed(kept)]
