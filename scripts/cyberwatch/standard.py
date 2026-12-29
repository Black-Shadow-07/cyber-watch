"""The card standard without AI: Country, Target and Loss / impact written by fixed rules.

Used for a new card when AI is off, has no key or budget left, or gave no answer. The text is built from facts found in
the headline and article (who, what kind of attack, which data, how many), never copied from the article, and every
missing fact is named as missing. The same standard as the AI prompt (ai.py):
  country  one country, or "Multiple countries"; empty when the news gives no hint at all
  target   the organisation's name, else "Suspected: <kind of victim>"
  loss     one to three short sentences, about 12 to 35 words
"""

import re

from .extract import SECTOR_WORDS, company_group, TARGET_GENERIC, TARGET_LEAD_WORDS, attacker_country, pick_country, plain_text
from .merge import GENERIC_WORDS, NOT_NAMES, places_in
from .reading import CONTEXT_RE, _sentences

MAX_WORDS = 35

# Kind of victim, by words in the headline first, then in the start of the article. First match wins.
SECTORS = [
    ("military/armed forces", r"army|navy|air force|military|armed forces|defen[cs]e ministry|ministry of defen[cs]e|pentagon"),
    ("hospital/healthcare", r"hospitals?|clinics?|health ?care|patients?|medical|dental|fertility"),
    ("financial institution", r"banks?|banking|insurers?|insurance|brokerages?|credit unions?|financial (?:firm|institution|company|services)\w*|payments? (?:firm|provider|company)|lenders?"),
    ("cryptocurrency platform", r"crypto\w*|bitcoin|blockchain|defi"),
    ("education", r"schools?|universit(?:y|ies)|colleges?|students?|education"),
    ("law enforcement/police", r"police|law enforcement|sheriff"),
    ("local government/municipality", r"city (?:council|hall|government)|count(?:y|ies)|municipal\w*|town|councils?"),
    ("government/state agency", r"governments?|ministr(?:y|ies)|federal|state agenc(?:y|ies)|department of|parliament|embass(?:y|ies)"),
    ("water utility", r"water (?:utility|utilities|company|system)s?|namwater"),
    ("energy/oil & gas", r"power (?:grid|company|giant|plant)s?|electric\w*|energy|oil|gas|utilit(?:y|ies)"),
    ("telecom/ISP", r"telecoms?|mobile operators?|broadband|internet provider"),
    ("airline", r"airlines?|airways"), ("transportation hub", r"airports?|railways?|ports?|transit"),
    ("shipping/logistics", r"logistics|shipping|courier|freight"),
    ("retail/e-commerce", r"retail\w*|supermarkets?|stores?|shoppers?|e-commerce"),
    ("hotel/hospitality", r"hotels?|restaurants?|hospitality"),
    ("news/media outlet", r"newspapers?|broadcasters?|news site|journalists?"),
    ("cloud/SaaS platform", r"cloud|saas|software (?:firm|company|provider)|it (?:vendor|provider|firm)"),
    ("gaming company", r"gam(?:e|es|ing|ers)"), ("social media/consumer tech platform", r"social media|app users"),
    ("manufacturing/industrial", r"factor(?:y|ies)|manufactur\w*|industrial"),
    ("general public/individuals", r"residents|citizens|people|users|customers|consumers"),
]
SECTORS = [(n, re.compile(r"\b(?:" + p + r")\b", re.I)) for n, p in SECTORS]

# (words, sentence about the victim, needs the word "attack" to have really happened)
KINDS = [
    (r"ransomware", "was hit by a ransomware attack"),
    (r"\bddos\b|denial[- ]of[- ]service", "was flooded with traffic in a DDoS attack"),
    (r"defac\w+", "had its website defaced"),
    (r"(?:stole|stolen|steals?|stealing|theft|heist)\b.{0,40}(?:\$|tk\b|taka|crore|million|money|funds|crypto|bitcoin)|(?:\$|tk ?)\d.{0,40}(?:stolen|stole|heist)", "lost money in a cyberattack"),
    (r"data (?:breach|leak|theft)|breach\w*|leak(?:ed|s)?|exposed?|exposes|stolen|stole|compromised", "had a data breach"),
    (r"phish\w+", "was targeted by a phishing attack"),
    (r"malware|spyware|trojan|botnet", "was attacked with malware"),
    (r"offline|outage|disrupt\w*|shut ?down|crippl\w*|knocked out", "had its services disrupted by a cyberattack"),
    (r"hack\w*|cyber[- ]?attack\w*|intrusion|attack\w*", "was hit by a cyberattack"),
]
KINDS = [(re.compile(p, re.I), s) for p, s in KINDS]

# A headline about risk, not about one attack.
WARNING_RE = re.compile(r"\b(?:braces?|bracing|on alert|high alert|warns?|warning|urges?|surges?|rising|on the rise|fears?|a day|threats? (?:mount|grow|rise)|"
                        r"how to|tips|what is|trends?|report finds|survey|study|expected|could|may|might|incident response|guard against|to review|review (?:of|in)|calls for)\b", re.I)
HAPPENED = re.compile(r"\b(?:hit (?:by|with)|hits \d|hacked|breached|stolen|stole|leaked|exposed|exposes|confirms?|confirmed|admits?|disclos\w+|suffers?|suffered|"
                      r"after (?:a |an |the )?(?:cyber\w*|ransomware|hack\w*|data breach)|knocked|taken offline|attack on [A-Z]|under investigation|breach (?:at|of|hits|affects|exposes)|affected)\b", re.I)

DATA = [("names", r"\bnames(?:,| and\b)"), ("contact details", r"e-?mail addresses|phone numbers|contact (?:details|information|data)|postal addresses|home addresses"),
        ("dates of birth", r"dates? of birth|birth ?dates?"),
        ("ID numbers", r"social security|passports?|driver'?s licen[cs]e|(?:national |government )?id(?:entity)? (?:numbers?|cards?|documents?)"),
        ("medical records", r"medical (?:records?|information|data|histor\w+)|health (?:records?|information|data)|patient (?:data|records?|information)"),
        ("bank or card details", r"bank (?:account|details)|credit cards?|payment (?:card|details|data)|financial (?:data|information|records?)"),
        ("passwords", r"passwords|login credentials|credentials"), ("staff records", r"employee (?:data|records?|information)|payroll|staff (?:data|records?|details)"),
        ("internal documents", r"internal (?:documents|files)|confidential (?:documents|files)|blueprints|source code|contracts"),
        ("customer data", r"customer (?:data|records?|information|details)|customers['’] (?:data|personal)|user data|personal (?:data|information|details)")]
DATA = [(n, re.compile(p, re.I)) for n, p in DATA]
_NUM = r"(?:(?:more than|over|about|around|nearly|almost|up to|at least|some|approximately)\s+)?\d[\d,.]*(?:\s?(?:million|billion|thousand|lakh|crore|m|k)\b)?\+?"
PEOPLE_RE = re.compile(r"(?<![\d$€£])(" + _NUM + r")\s+(?:[A-Za-z'’-]+\s+){0,3}?(people|customers|users|patients|records|accounts|members|employees|staff|students|"
                       r"residents|citizens|clients|individuals|passengers|voters|subscribers|files|documents|jobseekers|donors|journalists)\b", re.I)
SIZE_RE = re.compile(r"\b(\d[\d,.]*\s?(?:GB|TB|MB|gigabytes|terabytes))\b", re.I)
NOT_RE = re.compile(r"\b(?:no|not|never|without|neither|nor|denied|denies|didn't|wasn't)\b", re.I)
# A sentence that turns to other cases.
OTHERS_RE = re.compile(r"\b(?:earlier (?:in|this|last)|last (?:year|month)|also (?:reported|confirmed|hit|suffered)|other (?:companies|firms|victims)|meanwhile|wave of|similar)\b", re.I)
DOWN_RE = re.compile(r"\b(?:systems?|services?|websites?|networks?|servers?|portals?|operations)\b.{0,60}\b(?:offline|shut down|disrupted|suspended|halted|unavailable|down)\b", re.I)
CONFIRMED_RE = re.compile(r"\b(?:confirms?|confirmed|acknowledges?|admits?|admitted|discloses?|disclosed|notifies|alerts its)\b", re.I)
CLAIMED_RE = re.compile(r"\b(?:hackers?|attackers?|gang|group|ransomware)\b.{0,60}\b(?:claims|claimed) (?!data|records|file)", re.I)
DENIES_RE = re.compile(r"\bden(?:y|ies|ied)\b|\bno (?:evidence of )?(?:data )?breach\b|\brefutes?\b", re.I)

# How the victim is called in the sentence when no name is given.
WHO = {"military/armed forces": "A military body", "hospital/healthcare": "A health care provider", "financial institution": "A bank or financial company",
       "cryptocurrency platform": "A cryptocurrency platform", "education": "A school or university", "law enforcement/police": "A police body",
       "local government/municipality": "A local government", "government/state agency": "A government body", "water utility": "A water company",
       "energy/oil & gas": "An energy company", "telecom/ISP": "A telecom company", "airline": "An airline", "transportation hub": "A transport operator",
       "shipping/logistics": "A logistics company", "retail/e-commerce": "A retail company", "hotel/hospitality": "A hospitality company",
       "news/media outlet": "A media organisation", "cloud/SaaS platform": "A software or IT provider", "gaming company": "A gaming company",
       "social media/consumer tech platform": "A social media platform", "manufacturing/industrial": "A manufacturer",
       "general public/individuals": "An organisation that holds people's data"}
RISK = {"general public/individuals": "ordinary people", "": "organisations", "government/state agency": "government bodies",
        "financial institution": "banks and financial companies", "hospital/healthcare": "health care providers", "education": "schools and universities"}

# A name in the headline, in the places where headlines put the victim.
_NAME = r"((?:[A-Z][\w&.'’-]*|1Password)(?: (?:[A-Z][\w&.'’-]*|of|and|de|du)(?= )){0,4}?)"
_VERB = (r"(?:cuts?|says?|said|admits?|confirms?|suffers?|suffered|alerts?|warns its|traces|hit|hacked|breached|discloses?|disclosed|reports?|notifies|denies|"
         r"investigates|investigating|probes|restores?|shuts?|falls|announced|steadies|targeted|loses|lost|leaks?|customers|users)")
NAME_RES = [re.compile(r"^" + _NAME + r" " + _VERB + r"\b"),
            re.compile(r"^" + _NAME + r" (?:(?:[Cc]ustomer|[Uu]ser|[Pp]atient|[Ee]mployee|[Cc]lient) )?(?:[Dd]ata|[Cc]yber|[Ss]ecurity) ?(?:[Bb]reach|[Ll]eak|[Aa]ttack|[Hh]ack|[Ii]ncident)"),
            re.compile(r"\b(?:attack|breach|hack|leak) (?:on|at|of|hits) ([A-Z][\w&.'’-]+(?: [A-Z][\w&.'’-]+){0,3})")]
_BAD = {w.lower() for w in TARGET_GENERIC | TARGET_LEAD_WORDS} | GENERIC_WORDS | NOT_NAMES | set(
    "police pm us uk government governments officials experts agency agencies minister ministers president company companies firm firms hackers people man men woman "
    "suspect councillor regulator authorities researchers small critical key japan's stole said it".split())


def headline_name(title):
    """The organisation a headline names, or "". Unsure means "": a wrong name is worse than none."""
    for rx in NAME_RES:
        m = rx.search(title or "")
        if not m:
            continue
        name = re.sub(r"(?:['’]s)?$", "", re.sub(r"\s+(?:of|and|de|du)$", "", m.group(1).strip()))
        words = name.split()
        if any(w.lower() in {"to", "our", "your", "my", "the", "for", "with"} for w in words) or any(w.lower().strip(".'’") in _BAD for w in words) or pick_country(name) or places_in(name) or len(name) < 3 or "-" in words[0]:
            continue
        return name
    return ""


def bad_target(name):
    """Pieces of a sentence that the older word rules sometimes take for a name."""
    return any(w.lower() in {"stole", "said", "it", "steal", "hackers", "behind", "breach", "breaches", "email", "reportedly",
                               "linked", "attack", "cyberattack", "attacks"} for w in (name or "").split())

# Endings that belong to one country's web addresses, for a last hint when the news names no place at all.
TLD = {"au": "Australia", "nz": "New Zealand", "in": "India", "uk": "UK", "ca": "Canada", "bd": "Bangladesh", "pk": "Pakistan", "lk": "Sri Lanka",
       "np": "Nepal", "my": "Malaysia", "sg": "Singapore", "ph": "Philippines", "za": "South Africa", "ng": "Nigeria", "ke": "Kenya", "ie": "Ireland",
       "dk": "Denmark", "de": "Germany", "fr": "France", "it": "Italy", "es": "Spain", "nl": "Netherlands", "jp": "Japan", "kr": "South Korea", "il": "Israel"}


_PEOPLE = "general public/individuals"

# Countries that the older list (places.py) does not hold.
MORE = {n: n for n in ("Belize|Namibia|Zimbabwe|Uganda|Tanzania|Ethiopia|Zambia|Botswana|Mozambique|Angola|Rwanda|Sudan|Libya|Senegal|Cameroon|"
        "Ivory Coast|Mauritius|Kuwait|Bahrain|Oman|Kazakhstan|Uzbekistan|Mongolia|Cambodia|Laos|Bhutan|Maldives|Brunei|Fiji|Papua New Guinea|"
        "Peru|Ecuador|Bolivia|Paraguay|Uruguay|Venezuela|Costa Rica|Guatemala|Honduras|El Salvador|Nicaragua|Cuba|Jamaica|Haiti|"
        "Dominican Republic|Iceland|Luxembourg|Malta|Monaco|Montenegro|North Macedonia|Kosovo").split("|")}
MORE.update({"Hong Kong": "Hong Kong", "Macau": "Macau"})
MORE_RE = re.compile(r"\b(" + "|".join(MORE) + r")\b")


def sector(title, text=""):
    """The kind of victim: from the headline, else from the first sentences, else just "people"."""
    first = " ".join(_sentences(text)[:3])
    for source, skip in ((title or "", {_PEOPLE}), (first, {_PEOPLE, "law enforcement/police", "government/state agency"})):
        for name, rx in SECTORS:
            if name not in skip and rx.search(source):
                return name
    return _PEOPLE if SECTORS[-1][1].search(title or "") else ""


def country_hint(link):
    """The country of the outlet's web address (cphpost.dk is Denmark), or ""."""
    m = re.match(r"https?://[^/]*\.([a-z]{2})(?=[/:?#]|$)", link or "", re.I)
    return TLD.get(m.group(1).lower(), "") if m else ""


# One attack, in the words headlines use for it. "AI hacks" or "cyberattacks" in general are not one attack.
ONE_ATTACK = re.compile(r"\b(?:data|cyber|security|customer)?[- ]?(?:breach|leak)\b|\b(?:cyber[- ]?|ransomware |ddos |phishing )attack\b|\bcyberattack\b|"
                        r"unauthori[sz]ed access|\bgang claims\b|\bcaught in\b|\bhack\b|\bhacked\b|\bheist\b|\bintrusion\b|\boutage\b|\bstolen?\b|\bsteals?\b|\bhackers? (?:\w+ )?(?:access\w*|hit|steal|breach|target|exploit)\w*|"
                        r"\b(?:cyberattacks?|hackers|ransomware)\b.{0,30}\b(?:hits?|hit|exposes?|disrupts?|on)\b", re.I)


def is_warning(title):
    """True when the headline is about risk, advice or opinion and does not say that one attack happened."""
    t = title or ""
    return not HAPPENED.search(t) and (bool(WARNING_RE.search(t)) or not ONE_ATTACK.search(t))


def _join(words):
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _affected(facts):
    m = re.search(r"\b(?:affect(?:s|ing|ed)?|impact(?:s|ing|ed)?|hits?)\s+(" + _NUM + r")(?![\d,.]*\d)(?=\s*(?:$|[.:;|]|,\s))", facts[0], re.I) or \
        re.search(r"(" + _NUM + r")\s+(?-i:[A-Z][a-z]+ns)\b", facts[0], re.I)
    if m:
        n = m.group(1).strip()
        return n[0].upper() + n[1:], "people"
    for f in facts:
        for m in PEOPLE_RE.finditer(f):
            n = m.group(1).strip()
            if not re.fullmatch(r"(?:19|20)\d\d", n) and n not in {"1", "2"}:
                return n[0].upper() + n[1:], m.group(2).lower()
    return None


def loss(title, text="", target="", country=""):
    """The Loss / impact text, built from facts in the headline and the start of the article."""
    title = title or ""
    name = re.sub(r"\s*\(.*?\)", "", target or "").strip()
    named = bool(name) and not name.lower().startswith("suspected") and name not in SECTOR_WORDS.values()
    kind = sector(title, text)
    place = f" in {country}" if country and country != "Multiple countries" and country.lower() not in name.lower() else ""
    place = re.sub(r" in (US|UK|Netherlands|Philippines)$", r" in the \1", place)
    who = name if named else WHO.get(kind, "An organisation") + place
    if DENIES_RE.search(title):
        return f"{who} denies that an attack or data breach took place. The news does not confirm any loss or any number of people affected."
    if is_warning(title):
        about = (f"describes a higher risk of cyberattacks{place} for {RISK.get(kind, 'organisations')}" if WARNING_RE.search(title)
                 else "is about cyber risks in general and names no victim")
        return f"No single attack is reported. The news {about}. No amount of loss is given."
    if named:
        who += place
    # The headline decides the kind of attack. A headline that only says "hacked" is made more exact by the article's start.
    what = next((w for rx, w in KINDS if rx.search(title)), "was hit by a cyberattack")
    if not text and what == "was hit by a cyberattack" and not re.search(r"cyber|intrusion|hackers?\b", title, re.I):
        what = "was reported hacked"   # only the word "hacked" is known: nothing more is claimed
    # Facts of this attack only: later parts of an article, sentences about other victims and denials are left out.
    sents = [s for s in _sentences(text)[:7] if not CONTEXT_RE.search(s) and not NOT_RE.search(s) and not OTHERS_RE.search(s)]
    facts = [title] + sents
    parts, missing = [f"{who} {what}."], []
    hit = _affected(facts)
    if hit:
        parts.append(f"{hit[0]} {hit[1]} are affected.")
    else:
        missing.append("the number affected")
    size = next((m.group(1) for m in (SIZE_RE.search(f) for f in facts) if m), "")
    data = [n for n, rx in DATA if any(rx.search(f) for f in facts)]
    if len(data) > 1 and "customer data" in data:
        data.remove("customer data")
    if data:
        parts.append(f"The report mentions {_join(data[:4])}" + (f", {size} in all." if size else "."))
    elif size:
        parts.append(f"{size} of data was taken.")
    else:
        missing.append("what was taken")
    if any(DOWN_RE.search(f) for f in facts) and "disrupted" not in what:
        parts.append("Some services stopped.")
    if missing:
        parts.append(f"The {'news' if text else 'headline'} does not state {' or '.join(missing)}.")
    if CLAIMED_RE.search(title):
        parts.append("Claimed by attacker.")
    elif CONFIRMED_RE.search(title):
        parts.append("Confirmed by victim.")
    out = []
    for p in parts:
        if not out or len(" ".join(out + [p]).split()) <= MAX_WORDS:
            out.append(p)
    return " ".join(out)


def fill(rec, text="", link=""):
    """Bring a card to the standard without AI. A name the headline gave stays as it is."""
    title = rec.get("title", "")
    if company_group(rec.get("group")):
        rec["group"] = rec["group_key"] = ""
    placed = MORE_RE.search(title)
    if placed and rec.get("country") and not places_in(title):  # "Hong Kong: Zurich Insurance ..." is not Switzerland
        rec["country"] = ""
    if not rec.get("country"):
        body = plain_text(" ".join([title] + _sentences(text)[:25]))
        extra = MORE_RE.search(plain_text(title)) or (None if pick_country(plain_text(title)) else MORE_RE.search(body[:700]))
        found = MORE[extra.group(1)] if extra else pick_country(body)
        if not found and len(places_in(title)) > 1:
            found = "Multiple countries"
        if not found and country_hint(link) and not attacker_country(plain_text(title)):
            found, rec["country_likely"] = country_hint(link), True
        if found:
            rec["country"] = found
    target = (rec.get("target") or "").strip()
    # Without AI only a name that is in the headline counts as the victim: names deeper in the text are often
    # the police, a ministry or another company.
    if target and target not in SECTOR_WORDS.values() and (bad_target(target) or (rec.get("attacker") and pick_country(target) == rec["attacker"]) or target.split()[0].lower() not in title.lower()):
        target = rec["target"] = rec["target_key"] = ""
    if not target or target in SECTOR_WORDS.values():
        name = headline_name(title)
        if name:
            rec["target"] = rec["target_key"] = target = name
    if not target or target in SECTOR_WORDS.values():
        kind = sector(title, text) or (_PEOPLE if is_warning(title) else "")
        if kind:
            rec["target"] = rec["target_key"] = "Suspected: " + kind
    rec["impact"], rec["impact_src"] = loss(title, text, rec.get("target", ""), rec.get("country", "")), "rules"
