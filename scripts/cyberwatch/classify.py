"""Headline classifier: "incident", "advisory" or not wanted. Tested by tests/test_filter.py."""

import re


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


# Enough on its own to show the story is about cyber security (plurals and spellings included).
CYBER_STRONG_RE = re.compile(
    r"\bcyber[- ]?(?:attack|assault|breach|incident|intrusion|espionage|crime|criminal|threat|raid|offensive|hack)\w*|"
    r"\bransom\s?ware\b|\bmalware\b|\bspyware\b|\bwiper\b|\binfostealer\w*|\bbotnets?\b|\bbackdoors?\b|\btrojans?\b|"
    r"\bddos\b|\bdenial[- ]of[- ]service\b|\bphishing\b|\bsmishing\b|\bdata (?:breach|leak|theft|hack)\w*|"
    r"\bhackers?\b|\bhacking\b|\bhacktivis\w*|\bhack(?:s)? (?:of|on|at|into)\b|\bdefac(?:ed|es|ing|ement)\b|"
    r"\bthreat actors?\b|\b(?:zero|0)[- ]?days?\b|\bcredential (?:theft|stuffing)\b|\bunauthori[sz]ed access\b|"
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
    r"\bbreached the (?:border|fence|wall|barrier|dam)\b|"
    # Bangladeshi English uses "hacked" for knife attacks: "Businessman hacked, Tk 6 lakh looted"
    r"\b(?:muggers?|robbers?|robbery|looted|snatched|snatchers?|miscreants|chopped)\b", re.I)


# Physical warfare words drop a story only when no strong cyber word is present.
PHYSICAL_RE = re.compile(r"\b(?:missile|drones?|airstrikes?|air strikes?|bomb\w*|shelling|troops|artillery|terror attack|gunmen)\b", re.I)


# Not an incident report, whatever else the headline says.
NOT_NEWS_RE = re.compile(
    r"\btips?\b|\bways to\b|\bchecklist\b|\bhow to (?:protect|check|stay|spot|avoid|prevent|keep|secure)\b|"
    r"\bdocumentar\w*|\bfilm\b|\bmovie\b|\bthriller\b|\bepisode\b|\bpodcast\b|\bwebinar\b|\bbook\b|\breview:|\bquiz\b|"
    r"\btop \d+\b|\bbest \w+ (?:software|tools?|apps?|managers?)\b|\bthe best\b|\bcourse\b|\btraining\b|\bdrills?\b|"
    r"\bworkshops?\b|\bseminars?\b|\broundtables?\b|\bawareness (?:session|programme|program|campaign|event)s?\b|"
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
    r"\bsecurity concerns\b|\bbitcoin drops?\b|\bcrypto market\b|\bweakening\b|"
    # studies, rankings, think pieces and career news (seen in the March 2026 backfill)
    r"\bmost \w+ (?:victims|companies|firms|organi[sz]ations|businesses)\b|\bmore than half\b|\bstudy\b|\bleader in\b|"
    r"\bforrester\b|\bgartner\b|\bmagic quadrant\b|\blandscape\b|\bopportunit\w*|\bdefen[cs]e framework\b|\bseason\b|"
    r"\bthe big one\b|\bcould cripple\b|\bnow spreading\b|\bdetection tools?\b|\bdon'?t get\b|\bnominee\b|"
    r"\bchief of staff\b|\bnow (?:cto|ceo|ciso)\b|\bteetering\b|\bstrengthens\b|"
    r"\bwhat industries\b|\bprime targets?\b|\bpayments (?:dropped|fell|rose|rise|fall)\b|\bcan \w+ keep\b|\bcreepy\b|"
    r"\bmost vulnerable\b|\bbecoming (?:a |prime )?targets?\b|\bwhy \w+ (?:are|is) becoming\b", re.I)


# Software flaws and patches: a warning, unless the headline also reports a breach of a named victim.
VULN_RE = re.compile(r"\b(?:flaws?|vulnerabilit\w*|(?:zero|0)-?days?|cve-\d|patch\w*|kev\b|exploited (?:list|vulnerabilities))\b", re.I)


# Softer signs of a general piece. They drop a headline only when it names no specific attack.
SOFT_NOT_NEWS_RE = re.compile(
    r"\bhow to\b|\bwhat (?:is|are|we found|can|to do)\b|\bwhat you (?:need|should)\b|\bexplain(?:ed|er|s)?\b|"
    r"\bguide\b|\blessons?\b|\btakeaways?\b|\bsurges?\b|\bon the rise\b|\btrends?\b|\bpredictions?\b|\bconference\b|"
    r"\bsummit\b|\bhere'?s what\b|\bcould a\b|\bhacking tools?\b|\bpostpones\b|\bseries\b|\bcolumn\b|\bresilien\w*|"
    r"\bmust be\b|\bsteps up\b|\bfocus on\b", re.I)  # opinion and "bank steps up its security" items


# A person/company talking about fighting cyberattacks in general ("X says Y needs Z to fight
# AI-powered cyberattacks") is commentary, not a report that a specific attack happened. Works for
# any speaker, country or organisation; dropped below only when no victim or HAPPENED_RE word is present.
OPINION_FIGHT_RE = re.compile(
    r"\b(?:says?|said|argues?|believes?|warns?|calls? for)\b.{0,100}\b(?:needs?|should|must|could|has to|have to)\b.{0,80}"
    r"\b(?:fight|combat|counter|stop|prevent|defend(?:s|ed)?(?: against)?|tackle|address|curb)\w*\b.{0,50}"
    r"\b(?:cyber ?attacks?|cybercrime|hackers?|ransomware|hacking|cyber ?threats?)\b", re.I)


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
    if OPINION_FIGHT_RE.search(t) and not (named or SPECIFIC_RE.search(t) or HAPPENED_RE.search(t)):
        return ""
    if VULN_RE.search(t) and not re.search(r"\bbreach\w*|\bstole|\bstolen|\bleak\w*|\bdata of\b|\bcustomers?\b|\bhacked\b", t, re.I):
        return "advisory"
    # An agency name (CISA, NCSC, CERT-In, CIRT) is the only cyber word: a warning at most, never an incident.
    if not CYBER_STRONG_RE.search(re.sub(r"(?i)\b(?:cert-?in|cisa|ncsc|bgd e-?gov cirt|cirt|csirt|enisa)\b", " ", t)) and not weak:
        return "advisory" if WARN_RE.search(t) else ""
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


# ---- Rule set agreed 23 Dec 2026: a card is an incident only when an attack actually happened. ----
# Statements, warnings, trends, descriptions and "could/may" talk are not incidents.

# A specific attack that happened: past or present-perfect event verbs about a victim.
EVENT_RE = re.compile(
    r"\b(?:hit|hits|struck|hacked|breach|breached|breaches|affected|affects|attack on|attacks on|attacked|stole|stolen|steals?|encrypted|locked|leaked|leaks?|exposed|exposes|"
    r"offline|shut down|shuts down|taken offline|disrupted|disrupts|defaced|compromised|wiped|sold|extorted|"
    r"extortion|claimed responsibility|claims responsibility|claimed the attack|knocked out|crippled|paralysed|paralyzed|"
    r"suspended|halted|went down|goes down|lost data|lost \$|accessed|hijacked|infected|scrambled|"
    r"pound|pounds|pounded|hits|hacks|sting|stings|disruptions?|outage|outages|"
    r"cyberattacks? (?:at|on|against|hits?)|cyber ?attacks? (?:at|on)|reveals cyber\w*|knocks|suffered|suffers|falls victim|fell victim|was attacked|were attacked|been attacked|has been hit|have been hit|"
    r"after (?:a |an |the )?(?:cyber\w*|ransomware|hack\w*|data breach|attack))\b", re.I)

# Statements, warnings, trends, descriptions, hypotheticals: a headline with these is not an incident.
HEDGE_RE = re.compile(
    r"\b(?:may|might|could|would|can|will|should|must|needs?|need to|expected|likely|threat of|"
    r"warns?|warning|warned|urges?|urged|calls? for|calls on|advises?|advice|tips?|how to|what is|what are|why|"
    r"rising|surge|surges|increase|increases|increasing|spike|spikes|trend|trends|on the rise|growing|grows|"
    r"fears?|concerns?|preparing|prepare|readiness|plan|plans|strategy|policy|guidelines?|framework|"
    r"argues|believes|predicts?|predicted|forecast|survey|study|report finds|research)\b", re.I)

# Not news at all: loans, court cases, careers, education, research, products.
NOT_INCIDENT_RE = re.compile(
    r"\b(?:loan|funding|budget|earmark\w*|grant|sentenced|sentence|prison|jail|convicted|court|charged|trial|"
    r"career|careers|jobs?|hiring|degree|phd|course|courses|training|certification|scholarship|student|students|"
    r"university course|study|studies|lecture|conference|webinar|award|launch|unveils?|product|software|"
    r"market|stocks?|shares|earnings|valuation|acquires?|acquisition|funds? raise|raises \$|"
    r"sued|suing|sues|lawsuit|class action|settlement|settles|settled|attorneys general|complaint|"
    r"what to know|how to|tips|guide|explained|is your|are you|should you|do you)\b", re.I)


CLAIM_RE = re.compile(
    r"\b(?:hackers?|attackers?|threat actors?|gang|group|ransomware gang|extortionists?)\b[^.]{0,50}\b(?:claim|claims|claimed|claiming)\b", re.I)


# "Hacked" with a blade, extortion by people: crime news from South Asia, not a cyber attack.
VIOLENCE_RE = re.compile(
    r"\bhacked (?:to death|to pieces|dead|off|by (?:neighbou?rs?|relatives?|brothers?|husband|son|miscreants|rivals?|assailants))\b|"
    r"\bhacked by (?:\w+ ){0,3}(?:activists?|muggers?|robbers?|criminals gang|assailants?|attackers with)\b|\bhacked by ['‘\"]muggers|"
    r"\bhacked\b.{0,25}\b(?:looted|pistol|snatched)\b|\bhacking of (?:a |the )?(?:trader|man|woman|youth|student|leader|activist|farmer|businessman)\b|"
    r"\b(?:snack|life|beauty|kitchen|travel|parenting|style|outfit) hacks?\b|\bhack to add\b|\bobituary\b|"
    r"\b(?:man|men|woman|youths?|boy|girl|farmer|trader|couple|brothers|jawan|teenager)\s+hacked\b|"
    r"\bhacked\b.{0,40}\b(?:body|killed|machete|sharp weapons?|injured|murder\w*)\b|"
    r"\b(?:held|arrested|detained|nabbed)\b.{0,20}\bextortion\b|\bextortion\b.{0,30}\b(?:held|arrested|detained|nabbed)\b", re.I)
CYBER_WORD_RE = re.compile(r"cyber|hackers?\b|ransomware|malware|\bdata\b|websites?|online|accounts?|servers?|systems?|phones?|"
                           r"facebook|whatsapp|emails?|\bAI\b|crypto|digital", re.I)


# Words such as "breach", "leak", "stolen" and "extortion" also stand in news that has nothing to do with computers.
# A headline with only such a word is judged by its article (not_cyber).
TITLE_COMPUTER_RE = re.compile(
    r"cyber|ransomware|malware|spyware|\bonline\b|\bdigital\b|\bservers?\b|\bweb ?sites?\b|\bweb services?\b|\bsoftware\b|(?-i:\bIT\b)|"
    r"\bvulnerabilit|\bCVE-|\bcomputers?\b|\bcrypto|\bpasswords?\b|\bcredentials?\b|\bcloud\b|\bfirewalls?\b|\bIP addresses\b", re.I)
ARTICLE_COMPUTER_RE = re.compile(
    r"\bservers?\b|\bsoftware\b|\bmalicious\b|\bcrypto\w*|\bblockchain\b|\b(?:private|signing) keys?\b|\bsource code\b|\bpasswords?\b|"
    r"\bcredentials\b|\bencrypt\w*|\bIT (?:systems?|network|team|outage)|\bweb services\b|\bCVE-|\bvulnerabilit\w+|"
    r"\b(?:personal|customer|patient) (?:data|information|records)\b|\bcomputers?\b|\bdatabases?\b|\bnetwork security\b", re.I)
# Without a readable article only these plain cases are dropped.
PLAIN_NEWS_RE = re.compile(
    r"\bextort\w*|\bheld (?:to|for) ransom\b|\bransom (?:demand|money|note|call)|\bkidnap\w*|\binto the breach\b|"
    r"\bbreach(?:es|ed|ing)? of (?:\w+ ){0,3}(?:contract|trust|peace|promise|ceasefire|truce|treaty|agreement|deal|duty|privilege)\b|"
    r"\bbreach(?:es|ed|ing)? (?:\w+ ){0,3}(?:blockade|ceasefire|truce|embankment|dam|contract)\b|"
    r"\b(?:gas|monoxide|oil|chemical|ammonia|chlorine|water|fuel|pipeline|roof) leak|"
    r"\bstolen (?:property|goods|vehicles?|cars?|bikes?|motorcycles?|jewell?ery|gold|cattle|phones?|art|paintings?|weapons?)\b", re.I)
AIRSPACE_RE = re.compile(r"\bair ?space\b", re.I)  # kept by decision of the owner, 27 Dec 2026


# "Hacked" with a blade. The headline names a person, a killing, an injury or toll money and nothing about computers.
HACK_WORD_RE = re.compile(r"\bhack(?:s|ed|ing)?\b", re.I)
_PERSON = (r"(?:expatriates?|m[ae]n|wom[ae]n|youths?|boys?|girls?|farmers?|traders?|business(?:man|men)|couple|brothers?|sisters?|sons?|"
           r"daughters?|wife|husband|mothers?(?:-of-\w+)?|fathers?|parents?|uncle|nephew|teen(?:ager)?s?|jawan|labou?rers?|workers?|drivers?|"
           r"shopkeepers?|villagers?|school(?:boy|girl|teacher)s?|teachers?|imam|priest|monk|freedom fighters?|students?|(?:photo)?journalists?|"
           r"reporters?|lawyers?|doctors?|masons?|vendors?|fish(?:erman|ermen)|leaders?|activists?|cadres?|supporters?|members?|chairman|councill?ors?|"
           r"constables?|inspectors?|police(?:man|men)|cops?|officers?|guards?|accountants?|elderly|siblings|cousins?|neighbou?rs?|friends?|"
           r"(?:\w+ )?(?:dal|league|shibir)|(?:bnp|al|jamaat|bcl|jcd) (?:leader|activist|man|men|worker)s?)")
_WEAPON = r"(?:machetes?|sickles?|axes?|hatchets?|cleavers?|sharp weapons?|knives|knife|swords?|billhooks?|daos?)"
# Certain, whatever else the headline says ("hacked to death for an iPhone").
BLADE_SURE_RE = re.compile(
    r"\bhack(?:s|ed|ing)?\b(?: [\w'\u2019-]+){0,6} to death\b|\bhack(?:s|ed|ing)?\b.{0,40}\bwith (?:an? |the )?(?:\w+ )?" + _WEAPON + r"\b|"
    r"\b" + _WEAPON + r"\b.{0,40}\bhack(?:s|ed|ing)\b|\bhacked and (?:beaten|shot|stabbed|killed)\b|\b(?:beaten|shot|stabbed)(?: and|,) hacked\b|"
    r"\bhacked (?:dead|(?:\w+ )?times\b)|\bhack(?:s|ed|ing)?\b.{0,60}\b(?:machete|sickle)\b|\bbod(?:y|ies)\b.{0,30}\bhacked\b", re.I)
BLADE_RE = re.compile(
    r"\bhack(?:s|ed|ing)?\b.{0,60}\b(?:dead|ablaze|killed|injur\w+|chopped|bloody|over (?:\w+ )?(?:land|dispute|enmity|extortion|feud|rivalry)|extortion money|toll)\b|"
    r"\b(?:to death|stabb\w+|slaughter\w*|beheaded|turns bloody|clash(?:es)?)\b.{0,60}\bhack|"
    r"\b" + _PERSON + r"(?: (?!ha[sd]\b|have\b|gets?\b|says?\b)\w+){0,2} (?:being |critically |brutally )?hacked\b(?! (?:into|the|their|his|her|its|\d))|"
    r"\b" + _PERSON + r"(?:, | and )(?:\w+ ){0,2}hacked\b(?! (?:into|the|their|his|her|its|\d))|"
    r"\bhack(?:s|ed|ing) (?:\w+ ){0,2}" + _PERSON + r"\b(?!['\u2019]s)|"
    r"\bhacked by (?:\w+ ){0,2}(?:attackers|miscreants|assailants|rivals|neighbou?rs|relatives|robbers|muggers|terrorists|goons|criminals)\b", re.I)
NOT_BLADE_RE = re.compile(
    CYBER_WORD_RE.pattern + r"|\bbanks?\b|treasury|networks?|platform|passports?|spyware|\bX\b|channels?|portal|\bspies\b|routers?|breach|"
    r"\bleak|\brecords\b|\bfiles\b|government|scammers?|computers?|software|passwords?|\bapps?\b|instagram|youtube|telegram|iphone|"
    r"healthcare|hospitals?|\bcameras?\b|\bCCTV\b|\bTV\b|\bwallets?\b|\bchats?\b|\bmessages?\b|\bprofiles?\b|\bwi-?fi\b|\bcards?\b|\bgroup\b|\bchinese|\brussian?s?\b|"
    r"\biranian?\b|north korean?|\bagents?\b|\bprivate photos\b|\bpress card\b|\bdatabase|\bvideo\b|\bsignal\b", re.I)
# "Hack" as a clever trick, a game, a contest or a family name.
TRICK_RE = re.compile(
    r"\b(?:life|parenting|cooking|cleaning|kitchen|beauty|laundry|gardening|fuell?ing|isa|investing|(?:space|money|time)-saving|diet|sleep|doordash|ikea) hacks?\b|"
    r"\b(?:genius|simple|clever|cheap|tasty|handy|nifty|viral|tiktok)(?: (?!to\b)\w+){0,2} hacks?\b|"
    r"\b\d+ (?:\w+ ){0,2}hacks (?:for|to|we|you|that|every)\b|\bhacks? on investing\b|"
    r"\bROM hack|\bhack\W{0,3}n\W{0,3}(?:slash|strat)|\bhack ?(?:fest|athons?)\b|\bgod mode hack\b|\bpolitical hack\b|\bmind be hacked\b|"
    r"\bhack obituary\b|\bobituary\b.{0,30}\bhack\b|\bhacked .{0,25}\bpolitics\b", re.I)


def is_blade_news(title, text=""):
    """True for "Expatriate hacked in Noakhali for refusing to pay extortion money": an attack on a person, not on a computer.
    An article that was read and speaks of computers has the last word, except where the headline leaves no doubt."""
    t = title or ""
    if not HACK_WORD_RE.search(t):
        return False
    if BLADE_SURE_RE.search(t):
        return True
    if not BLADE_RE.search(t) or NOT_BLADE_RE.search(t):
        return False
    return not (len(text or "") >= 400 and ARTICLE_COMPUTER_RE.search(text))


# "Rahim hacked in Feni": only a name and a place of South Asia. Nearly always a person; asked only when no article could be read.
_ORG = (r"(?:bank|university|college|school|ministry|department|agency|authority|board|commission|corporation|company|group|limited|ltd|airlines?|"
        r"airport|railways?|police|army|navy|force|court|council|office|institute|hospital|exchange|station|city|club|union|party|embassy|power|gas)")
NAME_HACKED_RE = re.compile(
    r"^(?:[A-Z][a-z.\u2019'-]+ ){1,4}hacked (?:in|at|near|inside|outside|beside|on) (?:[\w'\u2019-]+ ){0,4}?(?:Bangladesh|Dhaka|Chatt?ogram|Chittagong|"
    r"Khulna|Rajshahi|Sylhet|Bari[sh]+al|Rangpur|Mymensingh|C[ou]milla|Narayanganj|Gazipur|Bogura|Bogra|Feni|Noakhali|Jashore|Jessore|Pabna|Natore|"
    r"Kushtia|Satkhira|Bagerhat|Jhenai?dah|Magura|Narail|Meherpur|Chuadanga|Faridpur|Madaripur|Shariatpur|Gopalganj|Rajbari|Munshiganj|Manikganj|"
    r"Narsingdi|Tangail|Kishoreganj|Netrokona|Sherpur|Jamalpur|Habiganj|Moulvibazar|Sunamganj|Brahmanbaria|Chandpur|Lakshmipur|Cox.s Bazar|"
    r"Khagrachh?ari|Rangamati|Bandarban|Patuakhali|Bhola|Pirojpur|Jhalak?[ao]thi|Barguna|Dinajpur|Thakurgaon|Panchagarh|Nilphamari|Lalmonirhat|"
    r"Kurigram|Gaibandha|Joypurhat|Naogaon|Chapai\w*|Sirajganj|Savar|Ashulia|Keraniganj|Teknaf|Tamil Nadu|Kerala|Odisha|Bihar|Punjab|Haryana|"
    r"Telangana|Andhra|Karnataka|Bengal|Assam|Tripura|Chennai|Hyderabad|Bengaluru|Kolkata|Karachi|Lahore|Sindh)\b")


def is_name_only(title):
    t = title or ""
    return bool(NAME_HACKED_RE.search(t)) and not NOT_BLADE_RE.search(t) and not re.search(r"\b" + _ORG + r"\b", t, re.I)


def is_trick_news(title):
    """True for kitchen, money and game "hacks" and for people named Hack."""
    t = title or ""
    return bool(TRICK_RE.search(t)) and not re.search(r"cyber|hackers?\b|\bdata\b|breach|ransom|malware|\bstolen\b|\bleak|expos|attack|security|vulnerab|"
                                                  r"\bvictims?\b|\baccounts?\b|password|\bbanks?\b|hospital|government|ministry", t, re.I)


def not_cyber(title, text=""):
    """True for news that only shares a word with cyber news: extortion by people, a gas leak, breach of contract."""
    t = title or ""
    if is_blade_news(t, text) or is_trick_news(t):
        return True
    if CYBER_STRONG_RE.search(t) or TITLE_COMPUTER_RE.search(t) or AIRSPACE_RE.search(t):
        return False
    if len(text or "") >= 400:
        return not (CYBER_STRONG_RE.search(text) or ARTICLE_COMPUTER_RE.search(text))
    return bool(PLAIN_NEWS_RE.search(t)) and not re.search(r"\bdata\b", t, re.I)


def classify_incident(title):
    """Return "incident", "advisory" (warning/trend/statement, for the Warnings page) or "" (drop)."""
    t = title.strip()
    if t.endswith("?") or "?" in t:
        return "" if not (AUTHORITY_RE.search(t) and WARN_RE.search(t)) else "advisory"
    if not t or re.search(r"[A-Z-]{8,}/?$", t) or re.search(r"\b(?:biggest|top|worst|best)\b.{0,30}\b(?:of|in) (?:19|20)\d\d\b|\bof 20\d\d\b", t):
        return ""  # junk keys and year round-ups are not single incidents
    cyber = bool(CYBER_STRONG_RE.search(t) or CYBER_WEAK_RE.search(t))
    if not cyber:
        return ""
    if VIOLENCE_RE.search(t) and not CYBER_WORD_RE.search(t) or is_blade_news(t) or is_trick_news(t):
        return ""
    # A named attacker claiming an attack is a single-source claim: it is an incident even in a lawsuit story.
    if CLAIM_RE.search(t) and not re.search(r"\b(?:may|might|could|would|can|will|should|warns?)\b", t, re.I):
        return "incident"
    if NOT_INCIDENT_RE.search(t):
        return ""
    happened = bool(EVENT_RE.search(t))
    hedged = bool(HEDGE_RE.search(t))
    if happened and not hedged:
        return "incident"
    if happened and hedged:
        # Only a past/present event with no future or warning wording stays an incident.
        if re.search(r"\b(?:may|might|could|would|can|will|should|must|needs?|warns?|urges?|risks?)\b", t, re.I):
            return "advisory" if (AUTHORITY_RE.search(t) or WARN_RE.search(t)) else ""
        return "incident"
    # No event verb: a warning from an authority or a general warning goes to the Warnings page; the rest is dropped.
    if AUTHORITY_RE.search(t) and (WARN_RE.search(t) or HEDGE_RE.search(t)):
        return "advisory"
    if WARN_RE.search(t) or HEDGE_RE.search(t):
        return "advisory"
    return ""
