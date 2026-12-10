"""Card fields read from a full article: what happened, purpose, keywords, audience, impact line and numbers.

Used only for new cards (data version 2). Output is short phrases taken from the article, never the article text,
so the stored data does not copy the article.
"""

import re

from .extract import IMPACT_RULES, IMPACT_WORDS, impact_line, pick_country, pick_group, pick_target, attacker_country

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
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])", text)
    return [p.strip() for p in parts if 30 <= len(p.strip()) <= 400]


def _short(s, limit=MAX_IMPACT):
    s = s.strip()
    if len(s) <= limit:
        return s
    cut = s[:limit].rsplit(" ", 1)[0]
    return cut.rstrip(",;:") + "…"


def article_fields(title, text, desc):
    """Returns the fields read from the article. Empty values when the article says nothing for that field."""
    sents = _sentences(text)[:120]
    lowered = [s.lower() for s in sents]

    # What the article says is lost or affected: sentences with an impact word or a loss number, keep two.
    impact_hits = []
    for s, low in zip(sents, lowered):
        if any(rx.search(s) for rx, _ in IMPACT_RULES) or any(re.search(r"\b" + w.lower() + r"", low) for w in IMPACT_WORDS):
            if NUMBER_RE.search(s) or any(rx.search(s) for rx, _ in IMPACT_RULES[:3]):
                impact_hits.append(s)
        if len(impact_hits) == 2:
            break
    impact = _short(" ".join(impact_hits)) if impact_hits else ""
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
    head = " ".join([title or "", desc or ""] + sents)
    target = re.split(r"\s+(?:and|or|with|was|were|has|had|have|but|after|as|that|which)\b", pick_target(head))[0]
    target = re.sub(r"\s+\d[\d,.]*$", "", target).strip(" .,;:")
    return {
        "country": pick_country(head),
        "attacker": attacker_country(head),
        "target": target,
        "group": pick_group(head),
    }
