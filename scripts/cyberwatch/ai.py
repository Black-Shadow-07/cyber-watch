"""AI writing for new cards (optional, off by default): OpenAI, Gemini or Claude (one active at a time).

When AI is on, the collector sends a new card's article to the chosen AI and asks for short fields:
country, target, who hacked it, how they got in, what was lost, and whether the victim confirmed it.
The answer fills the card instead of the word rules. When AI is off, or the call fails, nothing changes
and the word rules fill the card as before. No call is made unless AI is switched on and a key is set.

Where the switch and key come from:
- On the Cyber Watch computer: Settings (Admin Login) writes them; settings_store.py at the site root
  keeps the switch in settings.json and the key in .env. Keys are never stored in this repository.
- On GitHub: repository variable AI_PROVIDER (openai, gemini or claude) and AI_MODEL, and the secret
  OPENAI_API_KEY, GEMINI_API_KEY or ANTHROPIC_API_KEY. If AI_PROVIDER is empty, AI is off.
Standard library only.
"""

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PROVIDERS = {"openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY", "claude": "ANTHROPIC_API_KEY"}
MAX_TEXT = 6000        # characters of the article sent to the AI
MAX_CALLS = 40         # AI calls per collector run
TIMEOUT = 40
FIELD_WORDS = 60       # a ceiling, not a target - most fields should read much shorter than this

# Sector/victim-type buckets for the "target" field (Arif's spreadsheet, 22 Dec 2026): when no single
# named organisation is given, the AI picks the closest bucket instead of defaulting to "Not confirmed".
# Add a new bucket here (and push) whenever a real article's victim doesn't fit any of these.
TARGET_CATEGORIES = [
    "named organisation/company", "government/state agency", "country (no named org)",
    "news/media outlet", "hospital/healthcare", "financial institution", "information/data company",
    "education", "general public/individuals", "critical infrastructure", "NGO/non-profit",
    "telecom/ISP", "energy/oil & gas", "transportation hub", "manufacturing/industrial",
    "retail/e-commerce", "cloud/SaaS platform", "cryptocurrency platform", "law firm/legal",
    "religious institution", "sports/entertainment org", "law enforcement/police",
    "political party/campaign", "embassy/diplomatic mission", "named individual/public figure",
    "supply chain/third-party vendor", "pharmaceutical/biotech", "food & beverage/agriculture",
    "water utility", "hotel/hospitality", "real estate/property", "automotive", "airline",
    "shipping/logistics", "construction", "mining", "trade union/labor org",
    "international organisation", "military/armed forces", "intelligence agency",
    "local government/municipality", "state-owned enterprise", "think tank/research institute",
    "trade association/chamber of commerce", "social media/consumer tech platform", "gaming company",
    "advertising/marketing agency", "call center/BPO", "prison/correctional facility",
    "utility billing/metering company",
]

PROMPT = """You are an analyst filling one row of a cyber-incident tracking table from a news article.
Read the WHOLE article below, not just the headline - the detail you need is very often in the
second or third paragraph, in a quote, or in a number mentioned only once in passing. Your one goal:
leave as little of this row thin or empty as you honestly can. A field is allowed to say "Unknown"
or "Not confirmed" ONLY after you have genuinely tried every angle below and still found nothing -
never as a first resort because the exact word you expected is missing.

Answer with JSON only (no text before or after the JSON), using exactly these six keys. Each value
must stay under {words} words - but that is a ceiling, not a target. Write every field as a short,
plain, bullet-point-style line: one tight sentence, or two short clauses joined by " / " or "; " when
the article genuinely supports two distinct facts. Pack in the useful facts (numbers, named systems,
named people, status words) the way a wire-service one-liner does - but never pad a field just
because the limit allows more; a shorter, cleaner line beats a longer, denser one.

"country" - the country where the VICTIM is based, or where the attack happened.
  - Use it directly if named.
  - If only a city, district, state, ministry, bank, university or company is named, work out the
    country yourself from your own knowledge of that place or organisation - the country's own name
    does not need to appear anywhere in the text (e.g. "Dhaka", "Chattogram", "Khulna", "Sylhet" or
    "Krishi Bank" all mean Bangladesh; "Yangon" or "Mandalay" mean Myanmar; "Alberta" means Canada).
  - A company or agency name alone is often enough - use what you know of where that organisation is
    headquartered or operates, even if the article never states a place name at all.
  - If attacker and victim are in different countries, give the VICTIM's country.
  - Write "Unknown" only once you have checked every name in the article against your own knowledge
    and still cannot place it.

"target" - the specific organisation, system, or service attacked, by its real name wherever the
  article gives one anywhere in the text (not just the headline) - e.g. "Krishi Bank",
  "Korea Electric Power Corporation", "Justice Department emergency alert system". Add its sector or
  a short clarifying tag in parentheses when it helps (e.g. "Krishi Bank (state-owned bank)",
  "(legacy system)"). Never write a generic placeholder like "a bank" or "a company" if ANY specific
  name appears anywhere in the article, including in a quote or a linked detail.
  - If NO specific organisation is named anywhere, do not jump straight to "Not confirmed" - work out
    which victim-type bucket the article's wording fits, from this list: {target_categories}. Write
    that bucket, prefixed "Suspected: " to mark it as inferred, not a confirmed name, e.g.
    "Suspected: financial institution (payments context)" or "Suspected: local government/
    municipality (city office context)". Use direct wording in the article (a sector word, a job
    title, a type of system) and your own knowledge together to place it - don't require the sector
    name to literally appear.
  - Write a bare "Not confirmed" only when the article is too vague even for a bucket guess (truly no
    sector, role, or system type is identifiable at all).

"hacked_by" - the attacker, hacking group, or threat actor, written as a short name/tag, not a
  narrative description. This is the field where you are expected to think the hardest and use the
  most outside knowledge, not just copy a name if one happens to be printed.
  - If the article directly names an attacker, write that name only, e.g. "LockBit", "Azur" - add at
    most a 2-4 word tag in parentheses if it genuinely helps (e.g. "Azur (extortion group)"). Skip
    background like where the group is listed, or who exactly it told what - that belongs in "loss"
    if anywhere, not here.
  - If no attacker is named, hunt for every indirect clue the article gives: a malware or ransomware
    family name, a specific CVE or exploited flaw, a distinctive tool, a phrase like "same wave as"
    other recent attacks, the victim's sector, country, and method together matching a pattern you know
    from real threat-actor activity. Combine these into your best-informed guess, kept short, and
    prefix it with "Suspected: " so it reads as a judgement, not a confirmed fact (e.g.
    "Suspected: LockBit affiliate" or "Unknown (CVE-2026-1234 matches recent wave)").
  - Even when you cannot name a specific group, do NOT just write a bare "Unknown" - append whatever
    partial signal the article does give (the tool, the CVE, a related campaign), kept to a short tag,
    e.g. "Unknown (NemesIIS flaw, same wave as NASA/DOE hacks)".
  - Write a completely bare "Unknown" only when the article gives no malware name, no method, no CVE,
    and no comparison to any other attack at all.

"method" - how the attacker got in or carried out the attack: the specific flaw, CVE number, tool or
  malware name, phishing email, stolen credentials, insider access, misconfigured server, supply-chain
  vector, etc. Scan the whole article for this, including quotes from security researchers - it is
  very often given even when the headline doesn't mention it. Write "" only if the article truly gives
  no hint at all of how the attack happened.

"loss" - what was actually lost, exposed, stolen, or disrupted. Write ONE short, plain bullet-style
  line (or two short clauses joined by "; ") - what happened and the key numbers, stated plainly as
  the article gives them. Do NOT separately label which parts are "confirmed" versus "claimed" or
  "unverified" - just state the facts; the source link already carries that. e.g. "Attacker claims
  523 GB stolen from govt dev/test systems, incl. personal records; some systems taken offline." or
  "Staff phone numbers and records accessed; system offline 3 days." Include concrete numbers
  whenever the article gives any (records, dollars, hours offline, files, GB, branches/accounts
  affected). Never reduce this to a single vague word like "data breach" when the article gives more
  - but don't pad it into a multi-part report either; one tight line is the goal.

"confirmation" - exactly one of: "confirmed by victim" (the organisation or an authority over it has
  itself acknowledged or confirmed the incident), "claimed by attacker" (only the attacker/hacking
  group says it happened; the victim has not confirmed), "reported, not confirmed" (only journalists
  or third parties are reporting it; neither victim nor attacker has confirmed or claimed it).

Rules for every field except hacked_by: build only on what the article actually says, or on a place/
organisation name you recognise from your own knowledge - never invent a fact, number, or name that
isn't in the article and isn't reasonably inferable that way. Within that limit, be exhaustive, not
cautious: read every paragraph, every quote, and every number before deciding a field is "Unknown".

Headline: {title}

Article:
{text}"""

_calls = 0
_stopped = ""  # reason the AI was stopped for the rest of this run (quota, bad key)


def _site_root():
    return Path(__file__).resolve().parents[2]


def config():
    """(provider, model, key) when AI is on and a key is set, else None. Never raises."""
    provider = model = key = ""
    try:
        root = str(_site_root())
        if root not in sys.path:
            sys.path.insert(0, root)
        import settings_store  # the local computer only; not in the repository
        c = settings_store.ai_config()
        if c:
            provider, model, key = c
    except Exception:
        pass
    if not provider:  # GitHub: repository variable and secret
        provider = (os.environ.get("AI_PROVIDER") or "").strip().lower()
        model = (os.environ.get("AI_MODEL") or "").strip()
        key = (os.environ.get(PROVIDERS.get(provider, ""), "") or "").strip() if provider in PROVIDERS else ""
    if provider in PROVIDERS and model and key:
        return provider, model, key
    return None


def _post(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8"))


# Real token counts from the last answer: (input, output), or None when the provider gave none.
last_usage = None


def _ask_openai(model, key, prompt):
    global last_usage
    j = _post("https://api.openai.com/v1/chat/completions",
              {"model": model, "messages": [{"role": "user", "content": prompt}],
               "response_format": {"type": "json_object"}},
              {"Authorization": "Bearer " + key})
    u = j.get("usage") or {}
    last_usage = (u.get("prompt_tokens"), u.get("completion_tokens"))
    return j["choices"][0]["message"]["content"]


def _ask_gemini(model, key, prompt):
    url = ("https://generativelanguage.googleapis.com/v1beta/models/" + urllib.parse.quote(model, safe="")
           + ":generateContent")
    j = _post(url, {"contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"}},
              {"x-goog-api-key": key})
    global last_usage
    u = j.get("usageMetadata") or {}
    last_usage = (u.get("promptTokenCount"), u.get("candidatesTokenCount"))
    return j["candidates"][0]["content"]["parts"][0]["text"]


def _ask_claude(model, key, prompt):
    global last_usage
    j = _post("https://api.anthropic.com/v1/messages",
              {"model": model, "max_tokens": 700, "messages": [{"role": "user", "content": prompt}]},
              {"x-api-key": key, "anthropic-version": "2023-06-01"})
    u = j.get("usage") or {}
    last_usage = (u.get("input_tokens"), u.get("output_tokens"))
    text = "".join(part.get("text", "") for part in j.get("content", []) if part.get("type") == "text")
    m = re.search(r"\{.*\}", text, re.S)  # the JSON object, without any words around it
    return m.group(0) if m else text


ASK = {"openai": _ask_openai, "gemini": _ask_gemini, "claude": _ask_claude}

# Estimated $ per million tokens (input, output), for the small/cheap model each provider defaults to
# (settings_store.py's _default_model). A costlier model chosen by hand costs more than this estimate.
PRICES = {"openai": (0.25, 2.00), "gemini": (0.10, 0.40)}

# Claude: priced per the exact model actually selected, not one flat rate, since Fable costs many
# times what Haiku does. $ per million tokens (input, output). Source: platform.claude.com/docs/en/
# about-claude/pricing, checked December 2026.
CLAUDE_PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-haiku-4-5-20251001": (1.00, 5.00),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-sonnet-5": (2.00, 10.00),
    "claude-sonnet-4-6": (3.00, 15.00),
    "claude-opus-5-6": (4.00, 20.00),
    "claude-opus-5-5": (4.00, 20.00),
    "claude-opus-5": (5.00, 25.00),
    "claude-opus-4-8": (5.00, 25.00),
    "claude-opus-4-7": (5.00, 25.00),
    "claude-opus-4-6": (5.00, 25.00),
    "claude-opus-4-5-20251101": (5.00, 25.00),
    "claude-fable-5-2": (8.00, 40.00),
    "claude-fable-5-1": (10.00, 50.00),
    "claude-fable-5": (10.00, 50.00),
}


def _claude_price(model):
    """The exact model's rate if known; else its family's rate; else the Opus rate (a safe
    overestimate, so an unrecognised model still can't quietly blow past the monthly limit)."""
    if model in CLAUDE_PRICES:
        return CLAUDE_PRICES[model]
    m = (model or "").lower()
    for family, rate in (("fable", (10.00, 50.00)), ("opus", (5.00, 25.00)),
                         ("sonnet", (2.00, 10.00)), ("haiku", (0.10, 0.50))):
        if family in m:
            return rate
    return (4.00, 20.00)


def estimate_cost(provider, model, prompt, raw_response):
    """Rough $ cost of one call: about 4 characters per token."""
    price_in, price_out = _claude_price(model) if provider == "claude" else PRICES.get(provider, (0.20, 1.00))
    in_tokens, out_tokens = len(prompt) / 4, len(raw_response or "") / 4
    return (in_tokens / 1_000_000) * price_in + (out_tokens / 1_000_000) * price_out


def _log_call(provider, model, prompt, raw):
    """Count the call for the monthly limit and write it to the usage ledger (PC only)."""
    global last_usage
    est = estimate_cost(provider, model, prompt, raw)
    _record_spend(est)
    try:
        from . import ai_usage
        exact = bool(last_usage and last_usage[0] is not None and last_usage[1] is not None)
        if exact:
            pin, pout = last_usage
        else:
            pin, pout = len(prompt) / 4, len(raw or "") / 4
        if provider == "claude":
            price_in, price_out = _claude_price(model)
        else:
            price_in, price_out = PRICES.get(provider, (0.20, 1.00))
        cost = (pin / 1_000_000) * price_in + (pout / 1_000_000) * price_out
        ai_usage.record(provider, model, pin, pout, exact, cost)
    except Exception:
        pass  # the ledger must never stop a card from being written
    last_usage = None


def _record_spend(usd):
    """Add one call's estimated cost to this month's running total. PC only; does nothing on GitHub."""
    try:
        root = str(_site_root())
        if root not in sys.path:
            sys.path.insert(0, root)
        import settings_store
        settings_store.ai_add_spend(usd)
    except Exception:
        pass


def _clean(value, words=FIELD_WORDS):
    v = re.sub(r"\s+", " ", str(value or "")).strip()
    if v.lower() in {"unknown", "n/a", "none", "null", "not stated", "not mentioned"}:
        return ""
    w = v.split()
    return " ".join(w[:words]) + ("…" if len(w) > words else "")


# Why the last describe() call gave no fields, so every card can say what happened to the AI step.
last_status = ""


def describe(title, text):
    """The AI's fields for one article, or None (AI off, run limit reached, or the call failed)."""
    global _calls, _stopped, last_status
    cfg = config()
    if not cfg:
        last_status = "ai off or no key"
        return None
    if _stopped:
        last_status = f"stopped: {_stopped}"
        return None
    if _calls >= MAX_CALLS:
        last_status = "run limit reached"
        return None
    if not text:
        last_status = "no article text"
        return None
    provider, model, key = cfg
    prompt = PROMPT.format(words=FIELD_WORDS, title=title or "", text=text[:MAX_TEXT],
                            target_categories=", ".join(TARGET_CATEGORIES))
    _calls += 1
    try:
        raw = ASK[provider](model, key, prompt)
        _log_call(provider, model, prompt, raw)
        data = json.loads(raw)
    except urllib.error.HTTPError as e:
        last_status = f"{provider} {model} answered {e.code}"
        if e.code in (401, 403, 429):  # bad key or no quota left: stop asking for the rest of this run
            _stopped = f"{provider} answered {e.code}"
            print(f"  AI stopped for this run: {_stopped}")
        else:
            print(f"  AI error: {last_status}")
        return None
    except Exception as e:  # timeout, network, an answer that is not JSON
        last_status = f"{provider} {model} failed: {type(e).__name__}"
        print(f"  AI error: {last_status}")
        return None
    if not isinstance(data, dict):
        last_status = f"{model} answer was not a JSON object"
        return None
    out = {k: _clean(data.get(k)) for k in ("country", "target", "hacked_by", "method", "loss")}
    if not any(out.values()):
        last_status = f"{model} answered with no fields"
    else:
        last_status = f"{model} ok"
    conf = _clean(data.get("confirmation"), 6).lower()
    out["confirmation"] = conf if conf in {"confirmed by victim", "claimed by attacker", "reported, not confirmed"} else ""
    out["provider"] = provider
    return out


SEARCH_PROMPT = """A person searched a Bangla/English cyber-incident database and got zero results for:
"{question}"

This may be a misspelling, an abbreviation, a word in a different script, or a word the database's
own synonym list does not cover yet. Work out what they most likely meant.

Known countries in this database (pick zero or one of these EXACT names, or leave blank):
{countries}

Known topics in this database (pick zero or more of these EXACT names, or leave blank):
{topics}

Answer with JSON only (no text before or after the JSON), using exactly these three keys:
"country" - one exact name copied from the countries list above, or "" if none clearly fits
"topics" - a list of zero or more exact names copied from the topics list above
"terms" - a list of up to 3 corrected or standard-spelling search words (same language as the
  original word) that are likely closer to what was meant, or an empty list if nothing is better
  than what was typed

Only answer from what the query text itself suggests. If genuinely unclear, return empty/blank
values rather than a weak guess - a wrong suggestion is worse than none.
"""


def interpret_search_query(question, countries, topics):
    """Used only by the local Search Center (never on GitHub, which has no AI key or server) as a
    last resort when a search's own static word-matching still finds nothing. One call, asking
    the AI which known country/topics the query probably meant, and for a couple of corrected
    search words. Returns {"country", "topics", "terms"} or None (AI off, disconnected, over this
    month's budget, nothing usable was returned, or the call failed) - same config()/budget check
    as describe(), so this shares the one dollar cap, it does not add a second one."""
    cfg = config()
    if not cfg or not question:
        return None
    provider, model, key = cfg
    prompt = SEARCH_PROMPT.format(question=question[:300], countries=", ".join(countries),
                                  topics=", ".join(topics))
    try:
        raw = ASK[provider](model, key, prompt)
        _log_call(provider, model, prompt, raw)
        data = json.loads(raw)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    country = str(data.get("country") or "").strip()
    topics_out = [t for t in (data.get("topics") or []) if isinstance(t, str) and t in topics]
    terms = [str(t).strip() for t in (data.get("terms") or []) if isinstance(t, str) and str(t).strip()][:3]
    if country and country not in countries:
        country = ""
    if not country and not topics_out and not terms:
        return None
    return {"country": country or None, "topics": topics_out, "terms": terms}


def apply(rec, fields):
    """Put the AI's fields on a card. Empty AI values leave the card's own values in place."""
    if fields.get("country"):
        rec["country"] = fields["country"]
    if fields.get("target"):
        rec["target"] = rec["target_key"] = fields["target"]
    if fields.get("hacked_by"):
        rec["group"] = rec["group_key"] = fields["hacked_by"]
    parts = [fields["loss"]] if fields.get("loss") else []
    if fields.get("confirmation"):
        parts.append(fields["confirmation"].capitalize() + ".")
    if parts:
        impact = " ".join(p if p.endswith((".", "…")) else p + "." for p in parts)
        if fields.get("method"):
            impact += " Way in: " + fields["method"].rstrip(".") + "."
        rec["impact"], rec["impact_src"] = impact, "ai"
    rec["ai"] = fields.get("provider", "")
