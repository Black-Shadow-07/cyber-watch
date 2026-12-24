"""Sorts each report by kind of attack and by who was hit, from its title, target and impact text.
The first rule that matches wins, so the more specific rules come first."""
import re

from .data import severe_term

UNKNOWN_TYPE = "Type not stated"
UNKNOWN_SECTOR = "Target not stated"
MILITARY = "Military & intelligence"


def _c(p):
    return re.compile(p, re.I)


TYPES = [
    ("Ransomware & extortion", _c(r"ransom|extort|blackmail")),
    ("Phishing & scams", _c(r"phish|smish|\bscam|fraud|impersonat|social engineering|fake (?:captcha|site|website|app|login|sms)|credential harvest")),
    ("DDoS (flooding a site)", _c(r"ddos|denial[- ]of[- ]service")),
    ("Malware & supply chain", _c(r"malware|spyware|trojan|backdoor|infostealer|stealer\b|botnet|skimmer|web ?shell|supply[- ]chain|\bnpm\b|malicious (?:package|code|extension|app)|\bworm\b")),
    ("Spying", _c(r"espionage|\bspy(?:ing)?\b|surveillance|state[- ]sponsored|intelligence[- ]gathering")),
    ("Data breach & leak", _c(r"breach|\bleak|stole|stolen|steal|\bexpos(?:e|ed|es|ing)\b|exfiltrat|data (?:theft|accessed|compromised|dump)|(?:personal|customer|patient|user|member)s?[’']? (?:data|information|details|records)|hackers? (?:access|claim access|obtain)|records")),
    ("Website & account takeover", _c(r"defac|hijack|takeover|(?:website|web ?site|account|page|channel|portal)s?\b.{0,40}\bhack|hack\w*\b.{0,40}\b(?:website|web ?site|account|page|channel|portal)")),
    ("Software flaw exploited", _c(r"exploit|zero[- ]day|vulnerab|\bcve-|\bflaws?\b|unpatched")),
    ("Services knocked offline", _c(r"offline|outage|disrupt|shut(?:s|ting)? ?down|suspend|\bhalt|knocked|goes? dark|go dark|paraly[sz]|cripple|resum(?:e|es|ing)|restor(?:e|es|ing)|unavailable|\bdelay|empty shelves|shelves empty|down(?:ed)? (?:system|site|website)|declines?\b")),
]
SECTORS = [
    ("Bank & finance", _c(r"\bbank(?:s|ing)?\b|financ(?!ial (?:loss|aid|information|data))|payment (?:system|processor|platform|gateway|card|firm|company)|credit union|insur|\bcrypto|bitcoin|fintech|stock exchange|\blender|retirement|brokerage|investment|\bnagad\b|\bbkash\b|credit card|\bcards?\b")),
    ("Health", _c(r"health|hospital|medic(?:al|are|aid|ine)|patient|clinic|pharma|diagnostic|\bnhs\b")),
    ("Education", _c(r"\bschool|universit|college|student|educat|campus")),
    ("Energy & water", _c(r"\benergy|power (?:plant|grid|station)|\bgrid\b|electric|\bwater\b|\boil\b|\bgas\b|utilit|nuclear|pipeline|solar|refiner")),
    ("Transport & travel", _c(r"airport|airline|\brail|\btrain|shipping|\bport\b|transport|logistic|aviation|eurostar|travel|hotel|itinerary|postal|\busps\b|australia post")),
    ("Telecom & technology", _c(r"telecom|\btelco|mobile operator|software|cloud|microsoft|google|github|gitlab|apple\b|openai|anthropic|\bai (?:agent|tool|compan|model)|internet provider|data cent(?:er|re)|developer|jsdelivr|ivanti|wordpress|android|iphone|chrom(?:e|ium)")),
    ("Shops & business", _c(r"retail|\bstores?\b|supermarket|grocer|shopping|woolworths|marks & spencer|\bcompany\b|\bfirm\b|manufactur|automaker|factory|brand|nestl|restaurant|casino|gambling|law firm|business")),
    ("Media", _c(r"newspaper|broadcast|\btv\b|news (?:site|outlet)|radio station|publisher")),
    ("Government", _c(r"government|ministr|ministry|federal|\bstates?\b|\bcity\b|council|county|parliament|embass|agenc(?:y|ies)|department|police|\bfbi\b|municipal|\bcourts?\b|election|unemployment|\btax\b|\bhmrc\b|\bdmv\b|\bdwp\b|\birs\b|\bnid\b|national id|public service|senate|minister\b")),
]


def attack_type(title, impact=""):
    for text in (title or "", impact or ""):
        for name, rx in TYPES:
            if rx.search(text):
                return name
    return UNKNOWN_TYPE


def sector(title, target="", attacker="", grp=""):
    if severe_term(title, attacker, grp):
        return MILITARY
    for text in (title or "", target or ""):
        for name, rx in SECTORS:
            if rx.search(text):
                return name
    return UNKNOWN_SECTOR
