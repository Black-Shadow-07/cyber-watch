"""Card fields read from a full article: what happened, purpose, keywords, audience, impact line and numbers.

Used only for new cards (data version 2). Output is short phrases taken from the article, never the article text,
so the stored data does not copy the article.
"""

import re

from .extract import (IMPACT_RULES, IMPACT_WORDS, impact_line, pick_country, pick_group, pick_target, attacker_country,
                      plain_text)

MAX_IMPACT = 180  # about one and a half lines on the card

NUMBER_RE = re.compile(
    r"(?:US\$|\$|৳|Tk\.?|BDT|£|€)?\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:million|billion|trillion|lakh|crore|thousand|bn|m|k)\b)?%?",
    re.I)

PURPOSE_RE = re.compile(r"\b(?:aims? to|aimed at|designed to|in an effort to|in order to|to steal|to extort|"
                        r"to demand|to sell|to spread|to disrupt|to leak|motivated by|goal (?:is|was))\b", re.I)

AUDIENCE_WORDS = ["customers", "users", "citizens", "employees", "staff", "students", "patients", "government",
                  "businesses", "companies", "developers", "investors", "retailers", "passengers", "voters",
                  "military", "police", "bank account holders", "shoppers", "hospitals", "schools", "public"]

STOP = set("about after again against also among around because before being between could during each from have "
           "into more most other over said says some such than that their them then there these they this those "
           "through under until very were what when where which while will with would your been after amid just "
           "news report reports cyber attack attacks hackers hacked".split())


def _sentences(text):
    # Not after initials such as U.S. or U.K. ("The U.S. Department of Justice").
    parts = re.split(r"(?<![A-Z]\.[A-Z]\.)(?<=[.!?])\s+(?=[A-Z0-9\"'(])", text)
    return [p.strip() for p in parts if 30 <= len(p.strip()) <= 400]


def _short(s, limit=MAX_IMPACT):
    s = s.strip()
    if len(s) <= limit:
        return s
    cut = s[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(",;:") + "…"


# What a sentence says about this attack. Each kind found adds to the sentence's score.
LOSS_RE = re.compile(r"\b(?:accessed|stole|stolen|steal(?:ing)?|exfiltrat\w*|leak(?:ed|s)?|exposed|copied|downloaded|encrypted|"
                     r"compromised|obtained|taken|breached)\b", re.I)
DATA_RE = re.compile(r"\b(?:data|records?|information|details|files?|documents?|emails?|phone numbers?|passwords?|"
                     r"databases?|communications|messages|payroll|pay|health|medical|financial|personal|account)\b", re.I)
OUTAGE_RE = re.compile(r"\b(?:taken offline|went offline|offline|shut (?:down|off)|outage|disrupt\w*|down for|"
                       r"unavailable|suspended|halted|paused|closed)\b", re.I)
CONFIRM_RE = re.compile(r"\b(?:confirm(?:ed|s)?|acknowledg\w*|admitted|said (?:it|that) (?:was|had been)|disclosed)\b", re.I)
CLAIM_RE = re.compile(r"\b(?:claim(?:s|ed)?|alleg\w*|threaten\w* to (?:leak|publish|sell))\b", re.I)
SIZE_RE = re.compile(r"\b\d[\d,.]*\s?(?:GB|TB|MB|gigabytes|terabytes)\b|\b\d[\d,.]*\s?(?:million|thousand|lakh|crore)?\s?"
                     r"(?:records|people|customers|users|patients|employees|residents|accounts|citizens|students)\b", re.I)
# Background about other victims, earlier reports or research, not this attack.
CONTEXT_RE = re.compile(r"\b(?:\d[\d,]*\s+(?:organi[sz]ations|companies|agencies|entities|servers|victims)|report (?:published|released)|"
                        r"over the past|last year|earlier this (?:year|month)|researchers (?:found|said)|in (?:a|its) report|"
                        r"according to (?:a|the) report|has been|previously|in 20\d\d)\b", re.I)
SYSTEM_RE = re.compile(r"\b(?:system|systems|server|servers|network|website|portal|services?)\b", re.I)
SPECIFIC_RE = re.compile(r"\b(?:phone numbers?|emails?|passwords?|payroll|pay|health|medical|bank|social security|"
                         r"addresses|passports?|ID|law enforcement|employees?|staff|personnel|residents|patients)\b")
CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b")
FLAW_RE = re.compile(r"\b([A-Z][\w.-]{2,}) (?:vulnerability|flaw|zero-day|bug)\b")


def impact_summary(sents):
    """What this attack did, in up to two short sentences from the article: data taken or exposed, systems
    offline, how much, and whether the victim confirmed it or a group only claims it. Background sentences about
    other victims or earlier reports are skipped. Ends with how they got in (the flaw) when the article names it."""
    scored = []
    for n, s in enumerate(sents[:40]):
        score = 0
        if LOSS_RE.search(s) and DATA_RE.search(s):
            score += 3
        if OUTAGE_RE.search(s):
            score += 4 if SYSTEM_RE.search(s) else 2
        if SPECIFIC_RE.search(s):
            score += 1
        if SIZE_RE.search(s):
            score += 2
        if CONFIRM_RE.search(s) or CLAIM_RE.search(s):
            score += 1
        if CONTEXT_RE.search(s):
            score -= 3
        if n > 15:
            score -= 1
        if score >= 3:
            scored.append((score, n, s))
    best = sorted(sorted(scored, key=lambda x: (-x[0], x[1]))[:3], key=lambda x: x[1])
    parts = [_short(s, 170) for _, _, s in best]
    text = " ".join(sents[:20])
    cve = CVE_RE.search(text)
    flaw = FLAW_RE.search(text)
    if cve or flaw:
        how = " ".join(x for x in ((flaw.group(1) + " flaw") if flaw else "", "(" + cve.group(0) + ")" if cve else "") if x)
        parts.append("Way in: " + how + ".")
    return " ".join(parts) if best else ""


def article_fields(title, text, desc):
    """Returns the fields read from the article. Empty values when the article says nothing for that field."""
    sents = _sentences(text)[:120]
    lowered = [s.lower() for s in sents]

    impact = impact_summary(sents)
    impact_src = "article" if impact else ""
    if not impact:
        impact = impact_line(title)
        impact_src = "headline" if impact else ""

    purpose = ""
    for s in sents:
        if PURPOSE_RE.search(s):
            purpose = _short(s, 160)
            break

    # Keywords: the most used words of the description and the first sentences, without common words.
    words = re.findall(r"[A-Za-z][A-Za-z0-9-]{3,}", " ".join([desc or ""] + sents[:15]).lower())
    counts = {}
    for w in words:
        if w not in STOP:
            counts[w] = counts.get(w, 0) + 1
    keywords = [w for w, c in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])) if c >= 2][:8]

    audience = [a for a in AUDIENCE_WORDS if re.search(r"\b" + a + r"\b", text, re.I)][:4]

    numbers = []
    for src in (title or "", impact or ""):
        for m in NUMBER_RE.finditer(src):
            v = m.group(0).strip()
            if v and v not in numbers:
                numbers.append(v)
    return {
        "impact": impact,
        "impact_src": impact_src,
        "purpose": purpose,
        "keywords": keywords,
        "audience": audience,
        "numbers": numbers[:8],
    }


def full_fields(title, text, desc):
    """Country, target and hacker group from the article, for the rows that the headline left empty."""
    sents = _sentences(text)[:8]
    head = plain_text(" ".join([title or "", desc or ""] + sents))
    wider = plain_text(" ".join([title or "", desc or ""] + _sentences(text)[:25]))  # the country is often named later
    target = re.split(r"\s+(?:and|or|with|was|were|has|had|have|but|after|as|that|which)\b", pick_target(head))[0]
    target = re.sub(r"\s+\d[\d,.]*$", "", target).strip(" .,;:")
    return {
        "country": pick_country(head) or pick_country(wider),
        "attacker": attacker_country(head),
        "target": target,
        "group": pick_group(head),
    }
