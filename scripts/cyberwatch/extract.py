"""Fields of a card from its headline: victim country, attacker country, target, hacker group, impact."""

import re

from .places import CANON, COUNTRIES, DEMONYMS, region_country


TARGET_PATTERNS = [
    r"(?:Ministry of [A-Z][\w ]{2,40})",
    r"(?:[A-Z][\w]+ Ministry)",
    r"(?:Department of [A-Z][\w ]{2,40})",
    r"(?:[A-Z][\w]+ (?:Army|Navy|Air Force|Police|Parliament|Senate))",
    r"(?:Defen[cs]e [A-Z][\w ]{2,30})",
    r"(?:National [A-Z][\w ]{2,40}(?:Agency|Authority|Service|Bank))",
    # Companies and organisations named right before a verb such as "probes", "hit by", "hacked".
    r"(?:[A-Z][\w&.-]+(?: [A-Z][\w&.-]+){0,2}) (?:probes|probing|investigates|investigating|hit by|hacked|breached|suffers|suffered)",
    r"(?:[A-Z][\w&.-]+(?: [A-Z][\w&.-]+){0,2}) (?:Hospital|Bank|University|Airlines|Airways|Railways|Telecom|Insurance|Electricity)",
]


# Names of companies and organisations, e.g. "Acme Corp", "Sonali Bank", "Dhaka Medical Hospital".
ORG_SUFFIX = r"(?:Inc|Ltd|Limited|Corp|Corporation|Bank|Hospital|University|Airlines|Telecom|Electric|Energy|Insurance|Pharma|Systems|Technologies|Motors)"


TARGET_PATTERNS += [
    r"(?:[A-Z][\w&.-]+(?: [A-Z][\w&.-]+){0,3}) " + ORG_SUFFIX + r"\b",
    r"(?:attack on|attacks on|attack against|breach at|breach of|hit|targets|targeted) (?:the )?([A-Z][\w&.-]+(?: [A-Z][\w&.-]+){0,3})",
]


# Sector words used when no organisation name is in the headline, so the sector can still be counted.
SECTOR_WORDS = {"hospital": "Hospital", "bank": "Bank", "university": "University", "airline": "Airline",
                "power grid": "Power grid", "water utility": "Water utility", "telecom": "Telecom"}


TARGET_EXCLUDE = {"The", "Hackers", "Hacker", "Ransomware", "Cyber", "Cyberattack", "US", "Police", "Army"}


# Words that may start a match by accident ("Breach Air Force", "attack on ...") and are never part of a name.
TARGET_LEAD_WORDS = {"The", "A", "An", "We", "How", "What", "Why", "Hackers", "Hacker", "Ransomware", "Cyber",
                     "Cyberattack", "Cyberattacks", "Breach", "Breaches", "Attack", "Attacks", "Hit", "Targets",
                     "Targeted", "Data", "Major", "New", "Another", "Second", "Suspected", "Alleged", "Disrupts",
                     "Hits", "Says", "Could", "Soar", "Soars", "Triggers", "Causes", "Forces", "Exposes", "Raises"}


# A name stops at these words ("Canvas Could Cause ..." -> "Canvas").
TARGET_STOP_WORDS = {"Could", "Hit", "Hits", "Says", "Say", "Soar", "Soars", "Disrupts", "Triggers", "Raises",
                     "Causes", "Forces", "Exposes", "Is", "Are", "Was", "Were", "Part", "Highlights", "Leaves"}


# Not a target: plural nouns and news publishers that appear next to attack words.
TARGET_GENERIC = {"Companies", "Company", "Schools", "Systems", "Agencies", "Businesses", "Organizations",
                  "Organisations", "Government", "Governments", "Equipment", "Inc", "Ltd", "Corp", "Corporation", "Limited"}


TARGET_PUBLISHER_WORDS = {"Times", "Express", "Herald", "Reuters", "Tribune", "Journal", "Gazette", "News"}


TARGET_PUBLISHER_NAMES = {"Defense Post", "Defence Post", "Washington Post", "Jerusalem Post"}


# A hacker group is only taken from "<Name> group/gang/team". The old "by <Word>" rule named victims and
# countries as hackers, so it was removed. Names that are really countries, nationalities, companies or
# research teams are rejected.
GROUP_PATTERNS = [
    r"\b(?:[Hh]acker|[Hh]acking|[Rr]ansomware|[Tt]hreat|[Cc]ybercrime|[Hh]acktivist|[Ee]xtortion) (?:[Gg]roup|[Gg]ang|[Cc]rew|[Aa]ctor)"
    r"(?:,? (?:called|calling itself|named|known as))? ((?!The\b|That\b|Which\b|Behind\b)[A-Z][\w$-]+)",
    r"\b(?:group|gang) (?:calling itself|called|known as|named) ((?!The\b)[A-Z][\w$-]+(?: [A-Z][\w$-]+)?)",
    # "Woolworths Group", "IT team" and "Bon Group" are companies and staff, so the word group alone is not enough.
    r"\b((?!The\b)[A-Z][\w-]+(?: [A-Z][\w-]+)?) (?:ransomware|hacking|hacker|hacktivist|extortion|cybercrime|threat) (?:group|gang|team|crew)\b",
    r"\b((?!The\b)[A-Z][\w-]+(?: [A-Z][\w-]+)? (?:gang|Gang))\b",
    r"\b((?!The\b|It\b|He\b|She\b|They\b|We\b|Police\b|Officials?\b)[A-Z][\w$-]+) (?:has |have )?claimed responsibility\b",
]


GROUP_BAD_WORDS = {"threat", "hacking", "cyber", "ransomware", "hacker", "hackers", "criminal", "hacktivist",
                   "intelligence", "research", "response", "security", "analysis", "financial", "health",
                   "medical", "insurance", "bank", "energy", "retail", "media", "holdings", "capital",
                   "protection", "shipping", "unlimited", "disruptive", "stunning", "playbook", "recorded",
                   "record", "data", "black", "beacon", "canvas", "ingram", "ibm", "nyc", "fakti", "principal"}


IMPACT_WORDS = [
    "offline", "down", "leak", "leaked", "breach", "breached", "stolen", "wiped",
    "ransomware", "defaced", "disrupted", "outage", "exposed", "encrypted", "DDoS",
]


# A country named right before these words is the attacker ("Iran-linked hackers", "pro-Russia group",
# "Russia hacked cameras"), not the victim. "hit by" after a country means the country was the victim.
ATTACKER_AFTER_RE = re.compile(
    r"^[\s-]*(?:linked|backed|based|sponsored|affiliated|nexus|speaking|state[- ](?:sponsored|backed|linked|actors?|hackers?|affiliated)|"
    r"government hackers|hackers?|hacktivists?|cyber ?criminals?|actors?|groups?|gangs?|threat|apt|spies|spy|behind|"
    r"launched|launches|hacked|hacks|attacked|attacks|targeted|targets|breached|blamed|accused|used|uses|carried|"
    r"hit(?!\s+by))\b", re.I)


VICTIM_CUE_RE = re.compile(r"(?:\bon|\bagainst|\bin|\bat|\bof|\btargeting|\btargets?|\bhits?|\bto)\s+(?:the\s+)?$", re.I)


# Money amounts name a currency, not a country: "US$234 million" or "US dollars" must not make the
# victim the US (an Australian firm hit for "US$234 million" was read as US).
MONEY_RE = re.compile(r"(?:US\$|U\.S\.\$|USD|US\s?dollars?|U\.S\.\s?dollars?|US \$)\s?[\d.,]*\s*(?:million|billion|bn|m|k)?", re.I)


def strip_money(text):
    return MONEY_RE.sub(" ", text or "")


def pick_country(text):
    """The victim country of a headline.

    Takes the first country named in the text that is not the attacker. A country right after a
    victim word ("on", "against", "in", "targeting") is preferred. Countries and nationalities
    are tried in text order, names before nationalities. Returns "" when only attackers are named.
    """
    text = strip_money(text)

    def mentions(words):
        found = []
        for w in words:
            for m in re.finditer(r"\b" + re.escape(w) + r"\b", text):
                before = text[max(0, m.start() - 12):m.start()]
                after = text[m.end():m.end() + 30]
                attacker = bool(ATTACKER_AFTER_RE.match(after)) or before.lower().endswith("pro-")
                if w == "Britain" and before.lower().endswith("new "):
                    continue  # New Britain is a US city
                found.append((m.start(), w, attacker, bool(VICTIM_CUE_RE.search(before))))
        return sorted(found)

    for words, mapping in ((COUNTRIES, None), (list(DEMONYMS), DEMONYMS)):
        found = [f for f in mentions(words) if not f[2]]
        if not found:
            continue
        cued = [f for f in found if f[3]]
        pos, w, _, _ = (cued or found)[0]
        name = mapping[w] if mapping else w
        return CANON.get(name, name)
    return region_country(text)


def plain_text(text):
    """Money amounts ("US$80 million") are not the country US; U.S. and U.K. are written US and UK."""
    text = re.sub(r"[A-Z]{0,3}\$\s?\d[\d,.]*", " ", text or "")
    return re.sub(r"\bU\.S\.(?:A\.)?", "US", re.sub(r"\bU\.K\.", "UK", text))


def pick_target(text):
    target = ""
    for pat in TARGET_PATTERNS:
        m = re.search(pat, text)
        if not m:
            continue
        # Patterns with a capture group (attack on <Name>) name the target in the group, not the lead words.
        cand = (m.group(m.lastindex) if m.lastindex else m.group(0)).strip()
        cand = re.split(r"(?<!\.[A-Z])\.\s|[:;,]\s|\s+(?:in|on|of the|from|by)\s", cand)[0]  # stop at a sentence break
        cand = re.sub(r"\s+(?:probes|probing|investigates|investigating|hit by|hit|hacked|breached|suffers|suffered)$", "", cand).strip()
        words = cand.split()
        while words and words[0] in TARGET_LEAD_WORDS | TARGET_EXCLUDE:
            words = words[1:]
        for n, w in enumerate(words):
            if n and w in TARGET_STOP_WORDS:
                words = words[:n]
                break
        cand = " ".join(words).strip(" .,:;")
        if (cand and cand not in TARGET_EXCLUDE and cand not in TARGET_GENERIC and cand not in COUNTRIES
                and cand not in DEMONYMS and len(cand) > 2 and cand.split()[-1] not in TARGET_PUBLISHER_WORDS and cand not in TARGET_PUBLISHER_NAMES):
            target = cand
            break
    if not target:
        low = text.lower()
        target = next((label for word, label in SECTOR_WORDS.items() if re.search(r"\b" + word + r"\b", low)), "")
    return target


# Well-known groups named without the word "group" ("INC ransomware", "Emperador, the hacking group").
KNOWN_GROUP_RE = re.compile(
    r"\b(LockBit|BlackCat|ALPHV|Cl0p|Clop|Akira|Qilin|RansomHub|Lazarus|Scattered Spider|ShinyHunters|Emperador|"
    r"Black Basta|Medusa|Rhysida|8Base|Conti|REvil|DragonForce|Everest|APT\d+|INC(?= ransomware)|Handala|"
    r"Anonymous Sudan|NoName057\(16\)|NoName057|Killnet|Volt Typhoon|Salt Typhoon|Flax Typhoon|Sandworm|Fancy Bear|"
    r"Cozy Bear|Kimsuky|Andariel|Charming Kitten|MuddyWater|Cyber Av3ngers|CyberAv3ngers|Play(?= ransomware)|"
    r"Hunters International|SafePay|Interlock|Kraken|Lapsus\$|Scattered Lapsus\$ Hunters|Crimson Collective|"
    r"SideWinder|SideCopy|Transparent Tribe|Bitter APT|Mysterious Team Bangladesh|Team Insane PK|Indian Cyber Force|"
    r"Sector16|Azur(?= group| Group|,? the)|Silent Crow|Silent Ransom|Embargo|BianLian|Cicada3301|Fog(?= ransomware)|Lynx(?= ransomware)|Sinobi|Warlock)\b")


def pick_group(text):
    m = KNOWN_GROUP_RE.search(text)
    if m:
        return m.group(1)
    for pat in GROUP_PATTERNS:
        m = re.search(pat, text)
        if not m:
            continue
        name = m.group(1).strip()
        words = [w.lower() for w in re.split(r"[\s-]+", name)]
        first = name.split()[0]
        if any(w in GROUP_BAD_WORDS for w in words[:-1]) or first in COUNTRIES or first in DEMONYMS or first in {"New", "Targeted", "Listed", "Claims", "No", "Our", "Your", "Suspected"}:
            continue
        return name
    return ""


COMPANY_GROUP_RE = re.compile(r"\b(?:group|team)$", re.I)


def company_group(name):
    """True for a "... Group" or "... team" that is not a known attacker: older rules took companies for hackers."""
    return bool(COMPANY_GROUP_RE.search((name or "").strip())) and not KNOWN_GROUP_RE.search(name)


def impact_word(text):
    low = text.lower()
    return next((w for w in IMPACT_WORDS if re.search(r"\b" + re.escape(w.lower()) + r"(?:s|es|ed|d)?\b", low)), "")


def real_summary(title, summary):
    """The summary without the repeated headline and publisher name.

    Google News summaries are just "<headline> <publisher>", so they hold no extra facts, and the publisher
    ("The Times of India", "Yahoo News Canada") must never be read as the country of the attack.
    """
    t, s = (title or "").strip(), (summary or "").strip()
    if not s:
        return ""
    head = re.sub(r"\W+", " ", t.lower())[:40].strip()
    if head and re.sub(r"\W+", " ", s.lower()).strip().startswith(head):
        return ""
    return s


def attacker_country(text):
    """Country named as the attacker ("Iran-linked", "pro-Russian", "Chinese-speaking hackers"), or ""."""
    for words, mapping in ((COUNTRIES, None), (list(DEMONYMS), DEMONYMS)):
        hits = []
        for w in words:
            for m in re.finditer(r"\b" + re.escape(w) + r"\b", text):
                before = text[max(0, m.start() - 12):m.start()].lower()
                after = text[m.end():m.end() + 30]
                if ATTACKER_AFTER_RE.match(after) or before.endswith("pro-") or re.search(r"(?:attributed to|blamed on|behind it was)\s+$", before):
                    hits.append((m.start(), w))
        if hits:
            w = sorted(hits)[0][1]
            name = mapping[w] if mapping else w
            return CANON.get(name, name)
    return ""


# Short "what happened" phrases read from the headline when the feed gives no real summary.
_AMOUNT = r"\d[\d,.]*\s*(?:million|billion|thousand|lakh|crore|[mkb]n?|m|k)?\b"
_WHO = (r"(?:customers?|users?|people|patients?|records?|accounts?|members?|employees?|staff|students?|files?|"
        r"individuals?|clients?|citizens?|voters?|subscribers?|passengers?|households?|personal accounts?|"
        r"email addresses|emails|documents?|pages|merchants?|holders?|policyholders?|workers?|children)")
IMPACT_RULES = [
    (re.compile(r"(" + _AMOUNT + r"\s*(?:\w+\s){0,2}" + _WHO + r")", re.I), "{} affected"),
    (re.compile(r"(\d[\d,.]*\s*(?:gb|tb|mb))\b", re.I), "{} of data taken"),
    (re.compile(r"((?:us)?\$\s?\d[\d,.]*\s*(?:million|billion|m|bn)?)\s*(?:ransom|in (?:bitcoin|crypto))", re.I), "Ransom demand {}"),
    (re.compile(r"\b(?:data|records|information|details)\s+(?:was |were |has been )?(stolen|leaked|exposed|compromised|accessed|published|sold|for sale)\b", re.I), "Data {}"),
    (re.compile(r"\b(stole|steal|leak(?:ed|s)?|expos(?:ed|es)|publish(?:ed|es)?|dump(?:ed|s)?)\b", re.I), "Data {}"),
    (re.compile(r"\b((?<!go )(?<!goes )(?<!going )offline|outage|down|disrupt\w*|halt\w*|shut\w* down|shuts?|paused|suspend\w*|cancel\w*|closed|knocked out|crippled|paralys\w*)\b", re.I), "Services {}"),
    (re.compile(r"\b(encrypt\w*|ransomware)\b", re.I), "Systems hit by ransomware"),
    (re.compile(r"\b(defac\w*)\b", re.I), "Website defaced"),
    (re.compile(r"\b(ddos)\b", re.I), "Website flooded (DDoS)"),
    (re.compile(r"\b(hacked|breach(?:ed|es)?|intrusion|compromised)\b", re.I), "Systems breached"),
]
_WORDS = {"stole": "stolen", "steal": "stolen", "leak": "leaked", "leaks": "leaked", "exposes": "exposed", "publishes": "published",
          "publish": "published", "dump": "dumped", "dumps": "dumped", "shuts": "shut down", "down": "down", "halts": "halted",
          "disrupts": "disrupted", "disrupt": "disrupted", "suspends": "suspended", "cancels": "cancelled"}


def impact_line(title):
    """A short impact summary from the headline, e.g. "5.7 million users affected; Data leaked". "" when nothing is said."""
    parts = []
    for rx, fmt in IMPACT_RULES:
        m = rx.search(title)
        if not m:
            continue
        val = m.group(1).strip()
        val = re.sub(r"^shut\w* down$", "shut down", val.lower()) if fmt.startswith("Services") else val
        val = _WORDS.get(val.lower(), val.lower() if fmt.startswith(("Data", "Services")) else val)
        text = fmt.format(val) if "{}" in fmt else fmt
        if text.split()[0] not in {p.split()[0] for p in parts} and not (text == "Systems breached" and parts):
            parts.append(text)
        if len(parts) == 3:
            break
    return "; ".join(parts)


def extract_fields(item):
    summary = real_summary(item["title"], item["summary"])
    # Money amounts such as "US$80 million" must not be read as the country "US".
    text = plain_text(item["title"] + ". " + summary)
    target = pick_target(text)
    group = pick_group(text)
    return {
        "country": pick_country(text),
        "attacker": attacker_country(text),
        "target": target,
        "target_key": target,
        "group": group,
        "group_key": group,
        "impact": summary[:300] or impact_line(item["title"]),
        "impact_key": impact_word(text),
    }
