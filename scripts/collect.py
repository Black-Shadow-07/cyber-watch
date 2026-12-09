"""Cyber Watch collector.

Reads free cyber-news RSS feeds and Google News search feeds (English only for
now), keeps items about cyber attacks anywhere in the world, skips links already
counted, pulls out the key fields (country, target, hacker group, impact) with
simple rules, merges reports of the same story into one card, and appends new
incidents. Runs on GitHub Actions about every hour.

Non-English searches and translation (LibreTranslate) are paused until a
translation service is chosen; the translate() code is kept for that day.
"""

import datetime as dt
import email.utils
import hashlib
import html
import json
import re
import sys
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data.json"

LT_URL = os.environ.get("LIBRETRANSLATE_URL", "https://libretranslate.com/translate")
LT_KEY = os.environ.get("LIBRETRANSLATE_KEY", "")
MAX_TRANSLATIONS = 80  # per run, so a burst of foreign news cannot run up many calls

FEEDS = [
    "https://www.bleepingcomputer.com/feed/",
    "https://feeds.feedburner.com/TheHackersNews",
    "https://dig.watch/feed/",
    "https://therecord.media/feed/",
    "https://www.securityweek.com/feed/",
    "https://hackread.com/feed/",
    "https://cyberscoop.com/feed/",
    "https://www.darkreading.com/rss.xml",
    "https://krebsonsecurity.com/feed/",
    "https://www.cybersecuritydive.com/feeds/news/",
    "https://www.nytimes.com/svc/collections/v1/publish/https://www.nytimes.com/spotlight/cybersecurity/rss.xml",
]

# Google News search feeds (English). The first 14 are the original government/military searches (kept as a backup);
# the last 4 are general searches for all cyber attacks.
# The time window comes from the BACKFILL_WINDOW env var (set by the workflow); default is the last 2 days.
# Searches for Bangladesh. A headline from these must also name Bangladesh or a Bangladeshi city.
BD_QUERIES = ["Bangladesh cyberattack", "Bangladesh hackers", "Bangladesh data breach", "Dhaka cyberattack",
              "Bangladesh hacked", "Bangladesh website hacked", "Bangladesh ransomware", "Bangladesh Bank cyber",
              "bKash hack", "Nagad hack", "Bangladesh NID data leak", "Bangladesh phishing", "gov.bd hacked",
              "Bangladesh hacktivist", "Bangladesh malware", "Bangladesh cyber alert"]
BD_NAME_RE = re.compile(r"\b(Bangladesh\w*|Bangla|Dhaka|Chattogram|Chittagong|Khulna|Rajshahi|Sylhet|Barishal|Barisal|Rangpur|"
                        r"Mymensingh|Cumilla|Comilla|Narayanganj|Gazipur|Bogura|Bogra|bKash|Nagad|Sonali Bank|Teletalk|"
                        r"Grameenphone|Banglalink|BTRC|BGD e-?GOV|gov\.bd)\b", re.I)
# Searches for Myanmar. A headline from these must also name Myanmar or a Myanmar city.
MM_QUERIES = ["Myanmar cyberattack", "Myanmar hackers", "Myanmar data breach", "Myanmar website hacked"]
MM_NAME_RE = re.compile(r"\b(Myanmar|Burma|Burmese|Yangon|Naypyidaw|Nay Pyi Taw|Mandalay)\b", re.I)
# Warnings from authorities (FBI, CISA, NCSC, CERT-In, BGD e-GOV CIRT). Items from these feeds are never
# counted as incidents; the headline classifier decides whether they are an advisory.
ADVISORY_QUERIES = ["FBI warns cyber", "CISA warns", "CISA advisory", "NCSC warns cyber", "CERT-In advisory",
                    "BGD e-GOV CIRT", "Bangladesh cyber security advisory", "cyber security alert government"]
ADVISORY_FEEDS = []  # cirt.gov.bd has no RSS feed (404 on 10 Dec 2026); it is searched through Google News

GN_QUERIES = [
    "government cyberattack",
    "ministry hacked",
    "military cyberattack",
    "defence ministry hackers",
    "government website hacked",
    "hackers target government",
    "army hacked",
    "navy cyberattack",
    "air force hackers",
    "Bangladesh government hackers",
    "India government website hacked",
    "Pakistan government hackers",
    "Ukraine government cyberattack",
    "Ukraine military hackers",
    "cyberattack",
    "data breach",
    "ransomware attack",
    "hackers breach",
]

# Google News searches in other languages: (search words, Google hl, gl, ceid, language code).
# Each search uses words in its own language; results are translated to English before they are shown.
ML_QUERIES = [
    ("সাইবার হামলা", "bn", "BD", "BD:bn", "bn"),
    ("হ্যাক তথ্য ফাঁস", "bn", "BD", "BD:bn", "bn"),
    ("साइबर हमला", "hi", "IN", "IN:hi", "hi"),
    ("हैकिंग डेटा लीक", "hi", "IN", "IN:hi", "hi"),
    ("网络攻击", "zh-CN", "CN", "CN:zh-Hans", "zh"),
    ("黑客攻击 数据泄露", "zh-CN", "CN", "CN:zh-Hans", "zh"),
    ("サイバー攻撃", "ja", "JP", "JP:ja", "ja"),
    ("ハッキング 情報漏えい", "ja", "JP", "JP:ja", "ja"),
    ("هجوم سيبراني", "ar", "SA", "SA:ar", "ar"),
    ("اختراق تسريب بيانات", "ar", "SA", "SA:ar", "ar"),
    ("ciberataque", "es", "ES", "ES:es", "es"),
    ("hackeo filtración de datos", "es", "ES", "ES:es", "es"),
    ("cyberaanval", "nl", "NL", "NL:nl", "nl"),
    ("hack datalek", "nl", "NL", "NL:nl", "nl"),
]


def gn_url(query, window, hl="en-US", gl="US", ceid="US:en"):
    q = f"{query} when:{window}"
    return "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": q, "hl": hl, "gl": gl, "ceid": ceid})


UA = {"User-Agent": "Mozilla/5.0 (cyber-watch collector)"}

COUNTRIES = [
    "Afghanistan", "Albania", "Algeria", "Argentina", "Armenia", "Australia", "Austria",
    "Azerbaijan", "Bangladesh", "Myanmar", "Belarus", "Belgium", "Brazil", "Bulgaria", "Canada", "Chile",
    "China", "Colombia", "Croatia", "Cyprus", "Czech Republic", "Denmark", "Egypt", "Estonia",
    "Finland", "France", "Georgia", "Germany", "Ghana", "Greece", "Hungary", "India",
    "Indonesia", "Iran", "Iraq", "Ireland", "Israel", "Italy", "Japan", "Jordan", "Kenya",
    "Latvia", "Lebanon", "Lithuania", "Malaysia", "Mexico", "Moldova", "Morocco", "Nepal",
    "Netherlands", "New Zealand", "Nigeria", "North Korea", "Norway", "Pakistan", "Philippines",
    "Poland", "Portugal", "Qatar", "Romania", "Russia", "Saudi Arabia", "Serbia", "Singapore",
    "Slovakia", "Slovenia", "South Africa", "South Korea", "Spain", "Sri Lanka", "Sweden",
    "Switzerland", "Syria", "Taiwan", "Thailand", "Tunisia", "Turkey", "Ukraine",
    "United Arab Emirates", "United Kingdom", "UK", "Britain", "England", "United States", "US", "USA", "Vietnam",
    "Yemen",
]

# Adjective forms ("Canadian" -> Canada), used when the country name itself is not in the text.
DEMONYMS = {
    "Burmese": "Myanmar", "Afghan": "Afghanistan", "Albanian": "Albania", "Algerian": "Algeria", "Argentine": "Argentina",
    "Armenian": "Armenia", "Australian": "Australia", "Austrian": "Austria", "Azerbaijani": "Azerbaijan",
    "Bangladeshi": "Bangladesh", "Belarusian": "Belarus", "Belgian": "Belgium", "Brazilian": "Brazil",
    "Bulgarian": "Bulgaria", "Canadian": "Canada", "Chilean": "Chile", "Chinese": "China",
    "Colombian": "Colombia", "Croatian": "Croatia", "Cypriot": "Cyprus", "Czech": "Czech Republic",
    "Danish": "Denmark", "Egyptian": "Egypt", "Estonian": "Estonia", "Finnish": "Finland",
    "French": "France", "German": "Germany", "Ghanaian": "Ghana", "Greek": "Greece",
    "Hungarian": "Hungary", "Indian": "India", "Indonesian": "Indonesia", "Iranian": "Iran",
    "Iraqi": "Iraq", "Irish": "Ireland", "Israeli": "Israel", "Italian": "Italy", "Japanese": "Japan",
    "Jordanian": "Jordan", "Kazakh": "Kazakhstan", "Kenyan": "Kenya", "Latvian": "Latvia",
    "Lebanese": "Lebanon", "Lithuanian": "Lithuania", "Malaysian": "Malaysia", "Mexican": "Mexico",
    "Moroccan": "Morocco", "Nepali": "Nepal", "Dutch": "Netherlands", "New Zealander": "New Zealand",
    "Nigerian": "Nigeria", "North Korean": "North Korea", "Norwegian": "Norway", "Pakistani": "Pakistan",
    "Filipino": "Philippines", "Polish": "Poland", "Portuguese": "Portugal", "Qatari": "Qatar",
    "Romanian": "Romania", "Russian": "Russia", "Saudi": "Saudi Arabia", "Serbian": "Serbia",
    "Singaporean": "Singapore", "Slovak": "Slovakia", "Slovenian": "Slovenia", "South African": "South Africa",
    "South Korean": "South Korea", "Spanish": "Spain", "Sri Lankan": "Sri Lanka", "Swedish": "Sweden",
    "Swiss": "Switzerland", "Syrian": "Syria", "Taiwanese": "Taiwan", "Thai": "Thailand",
    "Tunisian": "Tunisia", "Turkish": "Turkey", "Ukrainian": "Ukraine", "Emirati": "United Arab Emirates",
    "British": "United Kingdom", "American": "United States", "Vietnamese": "Vietnam", "Yemeni": "Yemen",
}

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
    r"\b((?!The\b)[A-Z][\w-]+(?: [A-Z][\w-]+)? (?:group|Group|gang|Gang|team|Team))\b",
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


def load_json(path, default):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_items(xml_bytes):
    root = ET.fromstring(xml_bytes)
    for item in root.iter("item"):
        yield {
            "title": clean(item.findtext("title")),
            "link": (item.findtext("link") or "").strip(),
            "summary": clean(item.findtext("description")),
            "pub": (item.findtext("pubDate") or "").strip(),
        }


# An English headline must contain one of these phrases to be kept (matched on the headline only).
STRONG_PHRASES = [
    "cyberattack", "cyber attack", "hacked", "breached", "data breach", "data breaches",
    "ransomware attack", "DDoS attack",
]
# If the headline contains one of these words, the item is dropped (non-cyber stories).
EXCLUDE_WORDS = [
    "sanctions", "lawmakers", "bill", "guidance", "warns",
    "drone", "airspace", "missile", "border", "troops",
    "airstrike", "warship", "submarine", "fighter jet",
    "military exercise",
]


def normal_date(pub, fallback):
    """Turn an RSS pubDate into a plain Dhaka date such as '06 Dec 2026'.

    `fallback` must itself be a plain date; a time-of-day text could not be read by the archive step.
    """
    try:
        d = email.utils.parsedate_to_datetime(pub)
        return d.astimezone(dt.timezone(dt.timedelta(hours=6))).strftime("%d %b %Y")
    except Exception:
        return fallback


# "hacked" and "breached" alone are used in non-cyber stories ("hacked to death"), so they need a cyber word too.
WEAK_PHRASES = {"hacked", "breached"}
CYBER_CONTEXT_RE = re.compile(
    r"\b(hackers?|hacking|cyber\w*|ransomware|breach\w*|websites?|sites?|servers?|systems?|databases?|data|"
    r"accounts?|networks?|portals?|platforms?|pages?|channels?|telegram|facebook|emails?|phishing|malware|leaks?|leaked|"
    r"banks?|apps?|groups?|claims?|government|police|military|army|ministry|agencies?|cameras?|devices?|computers?|phones?|"
    r"securities|depository|telecom|hospitals?|universities|airline|airports?|post office|"
    r"television|tv|broadcasts?|department|corporation|company|firm|cloud|vendor)\b", re.I)
# Hacked used as a violent act or a non-cyber idiom
NON_CYBER_RE = re.compile(
    r"\bhacked (?:to death|to pieces|down|off|apart|up)\b|"
    r"\bhacked (?:with|using) (?:a |an |the )?(?:machete|axe|knife|sword|dao|stick|rod)\b|"
    r"\bbreached the (?:border|fence|wall|barrier)\b|"
    r"\b(?:killed|shot|stabbed|murdered|slain|machete)\b", re.I)


# ---------- Headline classifier (filter v2) ----------
# Every headline is sorted into one of three kinds:
#   "incident"  a real attack, breach, leak or intrusion (counted on the site)
#   "advisory"  a warning from an authority (FBI, CISA, NCSC, CERT-In, BGD e-GOV CIRT, ...), shown separately
#   ""          not wanted: explainers, tips, documentaries, market reports, law-firm adverts, drills, policy,
#               and non-cyber uses of "hacked" or "attack"
# The rules are tested against scripts/filter_cases.json (run: python scripts/test_filter.py).

# Enough on its own to show the story is about cyber security (plurals and spellings included).
CYBER_STRONG_RE = re.compile(
    r"\bcyber[- ]?(?:attack|assault|breach|incident|intrusion|espionage|crime|criminal|threat|raid|offensive|hack)\w*|"
    r"\bransom\s?ware\b|\bmalware\b|\bspyware\b|\bwiper\b|\binfostealer\w*|\bbotnets?\b|\bbackdoors?\b|\btrojans?\b|"
    r"\bddos\b|\bdenial[- ]of[- ]service\b|\bphishing\b|\bsmishing\b|\bdata (?:breach|leak|theft|hack)\w*|"
    r"\bhackers?\b|\bhacking\b|\bhacktivis\w*|\bhack(?:s)? (?:of|on|at|into)\b|\bdefac(?:ed|es|ing|ement)\b|"
    r"\bthreat actors?\b|\bzero[- ]day\b|\bcredential (?:theft|stuffing)\b|\bunauthori[sz]ed access\b|"
    r"\bsim[- ]swap\w*|\bcybercrim\w*|\bapt ?\d+\b|\bstate[- ](?:backed|sponsored) (?:hack|group|actor)\w*|"
    r"\bhack(?:ed|s)?\b|\bdark ?web\b|\bleak sites?\b|\bsextortion\b|\b(?:online|cyber|digital|ai[- ]\w+) (?:fraud|scams?)\b|\bai[- ](?:powered |enabled |assisted |driven |run |linked )?(?:cyber)?attacks?\b|"
    r"\bcyber[- ]?(?:alert|warning|advisory|safety|security|defen[cs]e)\w*|"
    r"\b(?:cert-?in|cisa|ncsc|bgd e-?gov cirt|cirt|csirt|enisa)\b", re.I)
# Only cyber when another cyber word is near: "hacked", "breach", "compromised", "leaked", "stolen", "exploited".
CYBER_WEAK_RE = re.compile(
    r"\bhacked\b|\bhacks\b|\bbreach(?:ed|es)?\b|\bcompromised?\b|\bleak(?:ed|s)?\b|\bstolen\b|\bstole\b|\bexploit(?:ed|s|ation)?\b|"
    r"\bintrusion\b|\bencrypted\b|\bextortion\b|\bransom\b", re.I)
CYBER_CONTEXT2_RE = re.compile(
    r"\b(?:data|database|records|files|documents|emails?|e-mail|accounts?|passwords?|credentials|logins?|servers?|systems?|"
    r"networks?|websites?|web ?sites?|portals?|sites?|apps?|platforms?|cloud|it|computers?|devices?|phones?|software|"
    r"customers?|users?|patients?|personal|information|details|vulnerabilit\w*|flaws?|bugs?|patch\w*|online|digital|"
    r"telegram|facebook|x account|social media|cameras?|leak site|dark web)\b", re.I)
# Non-cyber uses: violence, idioms, physical attacks, everyday "hacks".
NON_CYBER_V2_RE = re.compile(
    r"\bhacked (?:to death|to pieces|down|off|apart|up)\b|\b(?:machete|axe|knife|sword|dao)\b|"
    r"\b(?:life|growth|kitchen|travel|money|cleaning|beauty|productivity) hacks?\b|\bhacking cough\b|"
    r"\bgrowth hack\w*|\bhack together\b|\bhackathons?\b|\bheart attack\b|\bpanic attack\b|\bshark attack\b|\bdog attack\b|\b(?:killed|shot|stabbed|murdered|slain)\b|"
    r"\bbreached the (?:border|fence|wall|barrier|dam)\b", re.I)
# Physical warfare words drop a story only when no strong cyber word is present.
PHYSICAL_RE = re.compile(r"\b(?:missile|drones?|airstrikes?|air strikes?|bomb\w*|shelling|troops|artillery|terror attack|gunmen)\b", re.I)
# Not an incident report, whatever else the headline says.
NOT_NEWS_RE = re.compile(
    r"\btips?\b|\bways to\b|\bchecklist\b|\bhow to (?:protect|check|stay|spot|avoid|prevent|keep|secure)\b|"
    r"\bdocumentar\w*|\bfilm\b|\bmovie\b|\bthriller\b|\bepisode\b|\bpodcast\b|\bwebinar\b|\bbook\b|\breview:|\bquiz\b|"
    r"\btop \d+\b|\bbest \w+ (?:software|tools?|apps?|managers?)\b|\bthe best\b|\bcourse\b|\btraining\b|\bdrills?\b|"
    r"\bexercises?\b|\bsimulat\w*|\bwar ?games?\b|\bscenarios?\b|\btabletop\b|"
    r"\bstocks? to (?:watch|buy)\b|\bmarket\b.{0,40}\b(?:grow\w*|reach\w*|cagr|forecast)\b|\bmarket (?:size|report)\b|\bto reach \$|"
    r"\b(?:report|study|research|survey) (?:finds|shows)\b|\bcost of (?:a )?data breach\b|\bdata breach costs?\b|"
    r"\battorneys? investigat\w*|\blawyers? investigat\w*|\blawsuit investigation\b|\bclass action investigation\b|"
    r"\bdata breach\? (?:attorneys|lawyers)\b|\bopinion\b|\bop-ed\b|\bscholarship\b|\bawards?\b|"
    r"\bguidelines?\b|\breforms?\b|\bbill (?:passed|to|would|aims)\b|\bpass\w* .{0,25}\bbill\b|\bnew law\b|\bordinance\b|"
    r"\bregulators?\b|\bregulation\b|\bstrategy\b|\bbudget\b|\bfunding\b|\bfrom paying\b|\bban\w* .{0,60}\bpaying\b|"
    r"\bset up a new\b|\bbolster\w*|\bprepare\w*|\bin case of\b|\bcan you trust\b|\bmachine-speed\b|"
    r"\bpenetration test\w*|\bmicrofilm\b|\bfoil\w* (?:over )?[\d,]+\b|\battempts since\b|\blimit what they share\b|"
    r"\bdata breaches (?:are|become|mount|grow)\b|\bdata breaches as\b|\bbeyond data breaches\b|\bgrow costlier\b|"
    r"\bcreates? new risks?\b|\bgaps in\b|\bprotocols\b|\b(?:breach|data breach) wave\b|\bwave of data breaches\b|"
    r"\bsurges? (?:fourfold|\d)|\brise \d+%|\brise in\b|\bfell in\b|\bnew ['‘]?norm['’]?\b|"
    # policy, products, business news, research about attackers' tools, round-ups and market moves
    r"\blaunch(?:es|ed)? (?:a |its |new |national |\w+ \d)|\bunveils?\b|\b(?:cyber|action|security|\d+-point) plan\b|"
    r"\bnew powers\b|\bsanctions?\b|\bempanel\w*|\bceos? say|\brumou?rs?\b|\bmarket panic\b|\btask ?force\b|"
    r"\bweighs?\b|\bnew agency\b|\bwho runs\b|\bthe year of\b|\btracking cyber\w*|\bhits? record\b|"
    r"\bidentif(?:ies|ied) growing\b|\bright to\b|\bfreedom of expression\b|\black basic\b|\bare being targeted\b|"
    r"\boutpace\b|\bcan (?:steal|encrypt|disable|read)\b|\bdismantles? (?:a |the )?botnet|\btakedown\b|\bsuspects? .{0,30}\bran\b|"
    r"\bcaught in hacks\b|\bmore .{0,25}\b(?:firms|companies) targeted\b|\bgitex\b|\bcustom tool\b|\bfor as little as\b|"
    r"\bsecurity concerns\b|\bbitcoin drops?\b|\bcrypto market\b|\bweakening\b", re.I)
# Software flaws and patches: a warning, unless the headline also reports a breach of a named victim.
VULN_RE = re.compile(r"\b(?:flaws?|vulnerabilit\w*|zero-?days?|cve-\d|patch\w*|kev\b|exploited (?:list|vulnerabilities))\b", re.I)
# Softer signs of a general piece. They drop a headline only when it names no specific attack.
SOFT_NOT_NEWS_RE = re.compile(
    r"\bhow to\b|\bwhat (?:is|are|we found|can|to do)\b|\bwhat you (?:need|should)\b|\bexplain(?:ed|er|s)?\b|"
    r"\bguide\b|\blessons?\b|\btakeaways?\b|\bsurges?\b|\bon the rise\b|\btrends?\b|\bpredictions?\b|\bconference\b|"
    r"\bsummit\b|\bhere'?s what\b|\bcould a\b|\bhacking tools?\b|\bpostpones\b|\bseries\b|\bcolumn\b|\bresilien\w*", re.I)
# Words that show a specific attack happened (used to tell an incident from a general warning).
HAPPENED_RE = re.compile(
    r"\b(?:hit|hits|struck|breached|stole|stolen|steal|steals|stealing|leaked|leaks|exposed|exposes|defaced|disrupt\w*|"
    r"offline|outage|down|shut\w*|halt\w*|confirm\w*|disclos\w*|investigat\w*|probe\w*|claims?|claimed|compromis\w*|"
    r"accessed|encrypted|took|taken|lost|loses|suffer\w*|affect\w*|impact\w*|victims?|knocked|crippled|paralys\w*|"
    r"hijack\w*|wiped|deleted|publish\w*|dump\w*|sold|for sale|lists?|threaten\w*|detect\w*|says hackers|after (?:a |the )?(?:cyber|ransomware|hack|data))\b|"
    r"\bhacked\b", re.I)
# Authorities whose warnings go to the advisory list.
AUTHORITY_RE = re.compile(
    r"\b(?:fbi|cisa|nsa|ncsc|cert-?in|cert|csirt|cirt|bgd e-?gov|enisa|europol|interpol|acsc|asd|cccs|"
    r"cyber (?:agency|centre|center|authority|security agency)|national cyber|police|govt|government|governments|"
    r"ministry|regulator|central bank|bangladesh bank|btrc|ncsa|dhs|secret service|white house|microsoft|google)\b", re.I)
WARN_RE = re.compile(
    r"\b(?:warns?|warning|warned|alerts?|advisory|advisories|urges?|urged|cautions?|flags?|issues?|"
    r"adds? .{0,70}catalog|patch(?:ing)? (?:now|immediately)|publishes|fingerprints|spots|threats?|asks?|tighten\w*|"
    r"sounds? (?:another |an? )?alarm|logs|orders?)\b", re.I)


# A named attack that already happened (keeps "X warns after its networks were hacked" as an incident).
SPECIFIC_RE = re.compile(
    r"\b(?:confirm\w*|detect\w*|investigat\w*|probe\w*|breached|stole|stolen|leaked|defaced|took|taken|set up|"
    r"hacked|hacking of|hack of|after (?:a |the )?(?:cyber|data|hack|ransomware))\b|"
    r"\b(?:cyber[- ]?attack|hack|breach|ransomware attack|attack) (?:on|at|against|hits?|targets?)\b|"
    r"\b(?:data breach|cyber ?attack|hack)\s*:", re.I)


ISSUERS = [("BGD e-GOV CIRT", r"bgd e-?gov|\bcirt\b"), ("Bangladesh Bank", r"bangladesh bank"), ("BTRC", r"\bbtrc\b"),
           ("FBI", r"\bfbi\b"), ("CISA", r"\bcisa\b"), ("NSA", r"\bnsa\b"), ("NCSC", r"\bncsc\b"),
           ("CERT-In", r"cert-?in\b"), ("Europol", r"europol"), ("Interpol", r"interpol"), ("ENISA", r"enisa"),
           ("Microsoft", r"microsoft"), ("Google", r"google"), ("Police", r"\bpolice\b"),
           ("Government", r"\bgov(?:ernmen)?t\b|\bministry\b|\bgovernments\b")]


def advisory_issuer(title):
    return next((name for name, pat in ISSUERS if re.search(pat, title, re.I)), "Other")


def classify_headline(title):
    """Return "incident", "advisory" or "" for one English headline."""
    t = title.strip()
    if NON_CYBER_V2_RE.search(t) and not re.search(r"\bhackers?\b|\bcyber", t, re.I):
        return ""
    strong = bool(CYBER_STRONG_RE.search(t))
    weak = bool(CYBER_WEAK_RE.search(t)) and bool(CYBER_CONTEXT2_RE.search(t))
    if not (strong or weak):
        return ""
    if re.search(r"\bhacked (?:to death|to pieces|off)\b|\bgrowth hack|\bhack together\b|\bhackathon", t, re.I):
        return ""
    if PHYSICAL_RE.search(t) and not re.search(r"\bcyber|\bhackers?\b|ransomware|malware|ddos|data breach", t, re.I):
        return ""
    if NOT_NEWS_RE.search(t):
        return ""
    named = any(m.group(1).lower() not in {"ai", "major", "massive", "large-scale", "global", "federal", "government", "suspected",
                                             "new", "big", "next", "the", "a", "an", "any", "future", "possible", "cyber"}
                for m in re.finditer(r"\b([A-Z][\w&.-]+) (?:cyber ?attack|cyber-attack|hack|data breach|ransomware attack)\b", t))
    if SOFT_NOT_NEWS_RE.search(t) and not (named or SPECIFIC_RE.search(t) or re.search(
            r"\b(?:hacked|breached|confirms?|ransomware attack on|cyber ?attack on)\b|"
            r"\b(?:after|following) (?:a |the )?(?:[\w-]+ ){0,3}(?:cyber\w*|ransomware|hack\w*|data breach)", t, re.I)):
        return ""
    if VULN_RE.search(t) and not re.search(r"\bbreach\w*|\bstole|\bstolen|\bleak\w*|\bdata of\b|\bcustomers?\b|\bhacked\b", t, re.I):
        return "advisory"
    warns = bool(WARN_RE.search(t))
    if warns:
        m = SPECIFIC_RE.search(t)
        # An authority warning "of a ransomware attack on schools" is still a warning; it becomes an incident only
        # when the headline says something already happened (confirmed, stolen, hacked, ...).
        specific = bool(m) and not re.search(r"(?i)\bof (?:an? )?(?:\w+[- ]){0,3}attacks? (?:on|at|against)\b", t)
        if not specific and (AUTHORITY_RE.search(t) or not HAPPENED_RE.search(t)):
            return "advisory"
    return "incident"


def is_attack(title):
    """True if an English headline names an attack and has no excluded word."""
    t = title.lower()
    if any(re.search(r"\b" + re.escape(w) + r"\b", t) for w in EXCLUDE_WORDS):
        return False
    if any(re.search(r"\b" + re.escape(p.lower()) + r"\b", t) for p in STRONG_PHRASES if p not in WEAK_PHRASES):
        return True
    weak = any(re.search(r"\b" + re.escape(p) + r"\b", t) for p in WEAK_PHRASES)
    if not weak or NON_CYBER_RE.search(title):
        return False
    # "got hacked", "been hacked" and "hacked by ..." describe a hack of a company or service
    if re.search(r"\b(?:been|got|was|were|has been|have been|hacked by)\b.{0,12}\b(?:hacked|breached)\b|\bhacked by\b", t):
        return True
    return bool(CYBER_CONTEXT_RE.search(title))


def translate(text, lang):
    """Translate one short text to English with LibreTranslate.

    Returns (text, translated). On any failure the original text comes back unchanged.
    """
    if not text or lang == "en":
        return text, False
    if not LT_KEY:
        return text, False
    body = {"q": text, "source": lang, "target": "en", "format": "text", "api_key": LT_KEY}
    try:
        req = urllib.request.Request(
            LT_URL, data=json.dumps(body).encode("utf-8"),
            headers={**UA, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            out = json.loads(r.read().decode("utf-8")).get("translatedText", "")
        return (out or text), bool(out)
    except Exception as e:
        print(f"translate failed ({lang}): {e}", file=sys.stderr)
        return text, False


# A country named right before these words is the attacker ("Iran-linked hackers", "pro-Russia group",
# "Russia hacked cameras"), not the victim. "hit by" after a country means the country was the victim.
ATTACKER_AFTER_RE = re.compile(
    r"^[\s-]*(?:linked|backed|based|sponsored|affiliated|nexus|speaking|state[- ](?:sponsored|backed|linked|actors?|hackers?|affiliated)|"
    r"government hackers|hackers?|hacktivists?|cyber ?criminals?|actors?|groups?|gangs?|threat|apt|spies|spy|behind|"
    r"launched|launches|hacked|hacks|attacked|attacks|targeted|targets|breached|blamed|accused|used|uses|carried|"
    r"hit(?!\s+by))\b", re.I)
VICTIM_CUE_RE = re.compile(r"(?:\bon|\bagainst|\bin|\bat|\bof|\btargeting|\btargets?|\bhits?|\bto)\s+(?:the\s+)?$", re.I)
# One label per country, so "US" and "United States" are not counted as two countries.
CANON = {"USA": "US", "United States": "US", "United Kingdom": "UK", "Britain": "UK", "England": "UK"}


def pick_country(text):
    """The victim country of a headline.

    Takes the first country named in the text that is not the attacker. A country right after a
    victim word ("on", "against", "in", "targeting") is preferred. Countries and nationalities
    are tried in text order, names before nationalities. Returns "" when only attackers are named.
    """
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
    return ""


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
    r"Silent Ransom|Embargo|BianLian|Cicada3301|Fog(?= ransomware)|Lynx(?= ransomware)|Sinobi|Warlock)\b")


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
        if any(w in GROUP_BAD_WORDS for w in words[:-1]) or first in COUNTRIES or first in DEMONYMS:
            continue
        return name
    return ""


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


def extract_fields(item):
    summary = real_summary(item["title"], item["summary"])
    # Money amounts such as "US$80 million" must not be read as the country "US".
    text = re.sub(r"[A-Z]{0,3}\$\s?\d[\d,.]*", " ", item["title"] + ". " + summary)
    text = re.sub(r"\bU\.S\.(?:A\.)?", "US", re.sub(r"\bU\.K\.", "UK", text))
    target = pick_target(text)
    group = pick_group(text)
    return {
        "country": pick_country(text),
        "attacker": attacker_country(text),
        "target": target,
        "target_key": target,
        "group": group,
        "group_key": group,
        "impact": summary[:300],
        "impact_key": impact_word(text),
    }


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


def set_sources(card, links, ids):
    card["sources"] = links[:3]
    card["link_ids"] = sorted(ids)
    card["source_count"] = max(1, len(ids))
    if card.get("status") not in MANUAL_STATUS:
        card["status"] = f"Confirmed by {card['source_count']} sources" if card["source_count"] >= 2 else "Reported"


def add_link(card, link):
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
    set_sources(card, card_links(card) + [link], ids)
    return True


def merge_card(keep, other):
    links = card_links(keep)
    for l in card_links(other):
        if l and l not in links:
            links.append(l)
    set_sources(keep, links, card_ids(keep) | card_ids(other))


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


KEEP_DAYS = 90
ARCHIVE_DIR = ROOT / "archive"


def publish_date(x):
    """The news publish date (the card's 'date' field), or None when it is missing or unreadable."""
    try:
        return dt.datetime.strptime((x.get("date") or "").strip(), "%d %b %Y").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def archive_old(incidents, now):
    """Keep news published in the last KEEP_DAYS days in data.json.

    Older news goes to archive/YYYY-MM.json by PUBLISH month, not by the time it was collected.
    Items without a readable publish date always stay in data.json (never archived by guess).
    """
    cutoff = now.astimezone(dt.timezone.utc) - dt.timedelta(days=KEEP_DAYS)
    keep, by_month = [], {}
    for x in incidents:
        pub = publish_date(x)
        if pub is None or pub >= cutoff:
            keep.append(x)
        else:
            by_month.setdefault(pub.strftime("%Y-%m"), []).append(x)
    ARCHIVE_DIR.mkdir(exist_ok=True)
    for month, items in by_month.items():
        path = ARCHIVE_DIR / f"{month}.json"
        existing = load_json(path, {"incidents": []})
        titles = {x.get("title", "").lower() for x in existing["incidents"]}
        links = {x.get("source", "") for x in existing["incidents"]}
        for x in items:
            if x.get("title", "").lower() not in titles and x.get("source", "") not in links:
                existing["incidents"].append(x)
                titles.add(x.get("title", "").lower())  # also guards against repeats inside this batch
                links.add(x.get("source", ""))
        write_json(path, existing)
    return keep, sum(len(v) for v in by_month.values())


KEEP_SEEN_DAYS = 400


def write_json(path, obj):
    """Write through a temporary file so a stopped run can never leave a half-written JSON file."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_seen(store, today):
    """Links already counted: {link id: first-seen date}. Older files stored full links in a list."""
    raw = store.get("seen", {})
    if isinstance(raw, list):
        return {link_id(u): today for u in raw}
    return dict(raw)


def known_ids(store):
    """Ids of every report on a stored card, live and archived, so none is counted twice."""
    ids = set()
    for card in store["incidents"]:
        ids |= card_ids(card)
    if ARCHIVE_DIR.exists():
        for f in ARCHIVE_DIR.glob("*.json"):
            for card in load_json(f, {"incidents": []}).get("incidents", []):
                ids |= card_ids(card)
    return ids


def window_days(window):
    m = re.match(r"(\d+)d$", window.strip())
    return int(m.group(1)) if m else 2


def main():
    store = load_json(DATA, {"incidents": [], "seen": {}})
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=6)))
    today = now.strftime("%Y-%m-%d")
    run_time = now.strftime("%d %b %Y, %H:%M (Dhaka)")
    seen = load_seen(store, today)
    for lid in known_ids(store):
        seen.setdefault(lid, today)

    window = os.environ.get("BACKFILL_WINDOW", "2d")
    is_backfill = window_days(window) > 3  # a long search window means older news is being filled in
    feeds = [(u, "en", u.split("/")[2]) for u in FEEDS]
    feeds += [(gn_url(q, window), "en", "GN " + q) for q in GN_QUERIES]
    bd_feeds = {gn_url(q, window) for q in BD_QUERIES}
    feeds += [(gn_url(q, window), "en", "GN " + q) for q in BD_QUERIES]
    mm_feeds = {gn_url(q, window) for q in MM_QUERIES}
    feeds += [(gn_url(q, window), "en", "GN " + q) for q in MM_QUERIES]
    adv_feeds = {gn_url(q, window) for q in ADVISORY_QUERIES} | set(ADVISORY_FEEDS)
    feeds += [(gn_url(q, window), "en", "ADV " + q) for q in ADVISORY_QUERIES]
    feeds += [(u, "en", "ADV " + u.split("/")[2]) for u in ADVISORY_FEEDS]
    # Filter v2 decides. The old filter's verdict is still recorded where the two disagree, for review.
    shadow = store.get("filter_shadow") or {"since": today, "would_add": [], "would_drop": []}
    shadow.pop("advisories", None)
    shadow["note"] = "would_add: kept by filter v2, old filter would have dropped. would_drop: dropped by v2, old kept."
    shadow_seen = {x["id"] for k in ("would_add", "would_drop") for x in shadow[k]}
    advisories = store.get("advisories", [])
    adv_seen = {x["id"] for x in advisories}
    # Non-English searches are paused until a translation service is chosen (see the project task list).
    new = []
    stats = {}
    for feed, lang, label in feeds:
        st = {"items": 0, "new": 0, "error": ""}
        try:
            for item in parse_items(fetch(feed)):
                st["items"] += 1
                # Google News titles end with " - Publisher"; drop that part for matching and storage.
                item["title"] = re.sub(r"\s+-\s+[^-]{2,60}$", "", item["title"]) if "news.google.com" in feed else item["title"]
                k = item["link"] or item["title"]
                if not k or link_id(k) in seen:
                    continue
                # Only items that are kept are remembered, so a rejected headline is judged again
                # whenever the rules change.
                place_ok = not ((feed in bd_feeds and not BD_NAME_RE.search(item["title"])) or
                                (feed in mm_feeds and not MM_NAME_RE.search(item["title"])))
                kind = classify_headline(item["title"]) if place_ok else ""
                if feed in adv_feeds and kind == "incident":
                    kind = "advisory" if WARN_RE.search(item["title"]) else kind
                old_ok = is_attack(item["title"]) and place_ok
                lid = link_id(k)
                if lid not in shadow_seen and kind != "advisory" and (kind == "incident") != old_ok:
                    shadow["would_add" if kind == "incident" else "would_drop"].append(
                        {"id": lid, "date": today, "title": item["title"][:200], "link": item["link"], "feed": label})
                    shadow_seen.add(lid)
                if kind == "advisory":
                    if lid not in adv_seen:
                        advisories.insert(0, {"id": lid, "date": normal_date(item["pub"], now.strftime("%d %b %Y")),
                                              "found_iso": now.astimezone(dt.timezone.utc).isoformat(),
                                              "title": item["title"], "source": item["link"],
                                              "issuer": advisory_issuer(item["title"]),
                                              "bangladesh": bool(BD_NAME_RE.search(item["title"]))})
                        adv_seen.add(lid)
                    seen[lid] = today
                    continue
                if kind != "incident":
                    continue
                # Non-English items come from a search in their own language, so they are kept here
                # and checked after translation.
                item["lang"] = lang
                item["_k"] = k
                new.append(item)
                st["new"] += 1
        except Exception as e:  # keep going if one feed fails
            st["error"] = str(e)[:80]
            print(f"feed failed: {feed[:80]}: {e}", file=sys.stderr)
        stats[label] = st

    # Older items left in "pending" by earlier runs are moved to the page as well.
    store["incidents"] = [x for x in store["incidents"] if x.get("title")]
    for old in store.pop("pending", []):
        if is_attack(old.get("title", "")):
            new.insert(0, {"title": old["title"], "link": old.get("source", ""), "summary": old.get("impact", ""), "pub": "", "_date": old.get("date", ""), "lang": "en", "_k": old.get("source", "") or old["title"]})

    # Translate the short fields of non-English items (headline and first 300 characters of the summary).
    translated = 0
    attempted = 0
    for item in new:
        if item.get("lang", "en") == "en" or attempted >= MAX_TRANSLATIONS:
            continue
        attempted += 1
        orig = item["title"]
        item["title"], ok1 = translate(orig, item["lang"])
        item["summary"], ok2 = translate(item["summary"][:300], item["lang"])
        if ok1:
            item["orig_title"] = orig  # only when the headline really was translated
        translated += 1 if (ok1 or ok2) else 0

    # Merge duplicates already stored (one card per incident, up to 3 links each).
    store["incidents"] = collapse(store["incidents"])

    fresh = []
    for item in new:
        # After translation, the same story in another language may now match a card.
        # Look in this run's new cards first, then in the newest stored cards.
        t = item["title"].lower()
        toks = distinct_tokens(item["title"])
        card = None
        for c in fresh + store["incidents"][:400]:
            if c.get("title", "").lower() == t or same_story(toks, distinct_tokens(c.get("title", ""))):
                card = c
                break
        seen[link_id(item["_k"])] = today
        if card is not None:
            add_link(card, item["link"])
            continue
        fields = extract_fields(item)
        rec = {
            "found_at": run_time,
            "found_iso": now.astimezone(dt.timezone.utc).isoformat(),
            "date": item.get("_date") or normal_date(item["pub"], now.strftime("%d %b %Y")),
            "title": item["title"],
            "source": item["link"],
            "sources": [item["link"]] if item["link"] else [],
            "link_ids": [link_id(item["link"])] if item["link"] else [],
            "source_count": 1,
            "status": "Reported",
            "lang": item.get("lang", "en"),
            **fields,
        }
        if is_backfill:
            rec["backfill"] = True
        if item.get("orig_title"):
            rec["orig_title"] = item["orig_title"]
        fresh.append(rec)

    store["incidents"] = fresh + store["incidents"]
    # Archive after the new items are added, so older backfill items go to archive/ in the same run.
    store["incidents"], archived = archive_old(store["incidents"], now)
    if archived:
        print(f"archived {archived} older incidents")
    cut = (now - dt.timedelta(days=KEEP_SEEN_DAYS)).strftime("%Y-%m-%d")
    store["seen"] = dict(sorted((k, v) for k, v in seen.items() if v >= cut))
    store["last_run"] = run_time
    store["runs"] = (store.get("runs", []) + [now.astimezone(dt.timezone.utc).isoformat()])[-200:]
    store["last_new_count"] = len(fresh)
    store["feed_stats"] = stats
    for k in ("would_add", "would_drop"):
        shadow[k] = shadow[k][-300:]
    store["filter_shadow"] = shadow
    adv_cut = now.astimezone(dt.timezone.utc) - dt.timedelta(days=365)  # warnings are kept for a year
    store["advisories"] = [a for a in advisories if (publish_date(a) or adv_cut) >= adv_cut][:300]
    write_json(DATA, store)
    print(f"new incidents added: {len(fresh)} (translated: {translated})")


if __name__ == "__main__":
    main()
