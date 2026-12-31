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

from .dates import publish_date
from .newstype import read_day

PROVIDERS = {"openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY", "claude": "ANTHROPIC_API_KEY"}
MAX_TEXT = 12000       # characters of the article sent to the AI
MAX_CALLS = 60         # AI calls per collector run
TIMEOUT = 60
MAX_ANSWER = 4000      # tokens for the whole answer. The model's own thinking counts too: at 700 most answers were cut off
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

PROMPT = """You fill one row of a cyber-incident table that senior officers read. Read the WHOLE article below,
not just the headline: the details are often in the second or third paragraph, in a quote or in a number mentioned once.
Answer with JSON only, with exactly these keys. Every row follows the same fixed standard:

"country" - 1 to 4 words. ONE country name, nothing else: the country of the VICTIM or where the attack happened, never the
  attacker's country. When only a city, state, ministry, bank or company is named, work out the country from what you know
  ("Dhaka" or "Krishi Bank" is Bangladesh, "Alberta" is Canada). Several countries: "Multiple countries".
"country_basis" - "stated" when the article names the country or a place in it, "known" when you know it from the
  organisation, "likely" when it is only your best judgement (for example from the readers the news is written for).
"target" - 2 to 10 words. The real name of the organisation, system or service that was hit, with a short sector tag:
  "Krishi Bank (state-owned bank)". Never "a bank" when a name appears anywhere. When no name is given, write the kind of
  victim, prefixed "Suspected: ", using the closest of: {target_categories}. Example: "Suspected: financial institution (banks in Asia)".
"hacked_by" - at most 8 words. The attacker or group the article names. When none is named but there is a real clue (malware,
  CVE, a linked campaign), write "Unknown (the clue)" or "Suspected: name". Otherwise "Unknown".
"loss" - THE MOST IMPORTANT FIELD: 18 to 35 words IN ALL (never more than 35: keep the key numbers, drop
  the rest), one or two full plain sentences that a reader understands without the headline. State the facts directly: never
  write "according to the headline", "the article says" or "the headline warns".
  Sentence 1: who was hit and what happened to them. Sentence 2: what was taken, exposed, stopped or paid, with every key
  number (people, records, GB, money, days offline). When the article gives no number, say so in words, for example
  "The number of people affected is not stated."
  Never write a label such as "Data breach", "Systems breached" or "Services offline": that tells the reader nothing.
  When the article is a warning, a trend or advice and no attack is described, begin "No single attack is reported." and
  say in one sentence what the article warns about, and who is at risk.
"method" - at most 15 words: how they got in or attacked (flaw, CVE, malware, phishing, stolen login, insider). "" when not said.
"news_type" - "new attack" (the article tells of an attack or a leak for the first time, or gives new victims or losses), "update" (it
  is mainly about what came after an attack that was known before: services are back, refunds, arrests, lawsuits, reactions),
  or "no attack" (a warning, a trend, advice, an opinion). In doubt "new attack".
"attack_date" - the day the attack happened, as YYYY-MM-DD, only when the article says it. "" when not said. Not the day of the news.
"confirmation" - "confirmed by victim" (the victim or an authority over it acknowledged it), "claimed by attacker" (only the
  attacker says so), or "reported, not confirmed".

Country, target and loss must always be filled: work them out as described above before you give up. But never invent a fact,
a number or a name that is not in the article and cannot be worked out from it. Write in English, in your own words; do not
copy sentences from the article.
Some pages show text about another story. When the article text does not match the headline, follow the headline.

Headline: {title}

Article:
{text}"""

# Put before the prompt when the article itself could not be opened (paywall, blocked page).
HEADLINE_NOTE = """IMPORTANT: the article could not be opened. All you have is the headline, the name of the news
outlet and perhaps one summary sentence. Fill the row from those words and from what you know about the places and
organisations they name (for example the home country of a named company). The outlet is not the victim; its country is
only a hint. But when a local outlet writes about a name you do not know (a shop, a school, a town), the victim is most
probably in the outlet's own country, not in the US: use that country, with "likely" as the basis. In "loss" put what the headline says into one full sentence, then say which
details are not stated. Do not add anything you remember about this or a similar attack.

"""

# Sent once more when the first answer left an important field empty or too short.
AGAIN = """

Your last answer did not meet the standard: {problems}. Read the article again and answer with the complete JSON."""

FIELDS = ("country", "target", "hacked_by", "method", "loss")
CONFIRMATIONS = ["confirmed by victim", "claimed by attacker", "reported, not confirmed"]
BASES = ["stated", "known", "likely"]
KINDS = {"new attack": "new", "update": "update", "no attack": "talk"}   # as newstype.py names them
MIN_LOSS_WORDS = 10
MAX_LOSS_WORDS = 42
# The answer's shape, enforced by Claude (output_config.format).
SCHEMA = {"type": "object", "additionalProperties": False, "required": [*FIELDS, "country_basis", "confirmation", "news_type", "attack_date"],
          "properties": {**{f: {"type": "string"} for f in FIELDS}, "country_basis": {"type": "string", "enum": BASES},
                         "confirmation": {"type": "string", "enum": CONFIRMATIONS},
                         "news_type": {"type": "string", "enum": list(KINDS)}, "attack_date": {"type": "string"}}}


class CutOff(Exception):
    """The answer hit the token limit before it was complete."""


def problems(out):
    """What is missing from an answer, by the fixed standard. The attacker may stay unknown."""
    found = [f"{f} is empty" for f in ("country", "target") if not out.get(f)]
    if len(out.get("loss", "").split()) < MIN_LOSS_WORDS:
        found.append("loss is not a full sentence of 18 to 35 words")
    if len(out.get("loss", "").split()) > MAX_LOSS_WORDS:
        found.append("loss is too long: at most 35 words, only the key facts and numbers")
    return found


_calls = 0
_stopped = ""  # reason the AI was stopped for the rest of this run (quota, bad key)


def _site_root():
    return Path(__file__).resolve().parents[2]


def config():
    """(provider, model, key) when AI is on and a key is set, else None. Never raises."""
    global _custom
    provider = model = key = ""
    try:
        root = str(_site_root())
        if root not in sys.path:
            sys.path.insert(0, root)
        import settings_store  # the local computer only; not in the repository
        c = settings_store.ai_config()
        if c:
            provider, model, key = c
            _custom = settings_store.ai_custom() if provider == "custom" else {}
    except Exception:
        pass
    if not provider:  # GitHub: repository variable and secret
        provider = (os.environ.get("AI_PROVIDER") or "").strip().lower()
        model = (os.environ.get("AI_MODEL") or "").strip()
        key = (os.environ.get(PROVIDERS.get(provider, ""), "") or "").strip() if provider in PROVIDERS else ""
    if (provider in PROVIDERS or provider == "custom" and _custom.get("base_url")) and model and key:
        return provider, model, key
    return None


# Address and prices of the custom AI chosen in Settings (PC or server only).
_custom = {}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the key to another address, so it is not followed."""
    def redirect_request(self, *args, **kwargs):
        return None


def _ask_custom(model, key, prompt):
    """Any AI that speaks the OpenAI format: DeepSeek, Mistral, Groq, OpenRouter, a model on the own server."""
    global last_usage
    headers = {"Content-Type": "application/json", "User-Agent": "CyberWatch/1.0"}
    if key != "no-key-needed":
        headers["Authorization"] = "Bearer " + key
    body = {"model": model, "messages": [{"role": "user", "content": prompt}]}

    def ask(extra):
        req = urllib.request.Request(_custom["base_url"] + "/chat/completions", headers=headers,
                                     data=json.dumps({**body, **extra}).encode("utf-8"))
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8"))
    try:
        j = ask({"response_format": {"type": "json_object"}})
    except urllib.error.HTTPError as e:
        if e.code not in (400, 422):
            raise
        j = ask({})  # a model that does not know this option
    u = j.get("usage") or {}
    last_usage = (u.get("prompt_tokens"), u.get("completion_tokens"))
    text = j["choices"][0]["message"]["content"] or ""
    m = re.search(r"\{.*\}", text, re.S)
    return m.group(0) if m else text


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


def _ask_claude(model, key, prompt, card=False):
    global last_usage
    url, headers = "https://api.anthropic.com/v1/messages", {"x-api-key": key, "anthropic-version": "2023-06-01"}
    body = {"model": model, "max_tokens": MAX_ANSWER, "messages": [{"role": "user", "content": prompt}]}
    # Little thinking is enough to fill a row; the shape is fixed only for the card prompt, not for search.
    config_ = {"effort": "low"}
    if card:
        config_["format"] = {"type": "json_schema", "schema": SCHEMA}
    try:
        j = _post(url, {**body, "output_config": config_}, headers)
    except urllib.error.HTTPError as e:
        if e.code != 400:
            raise
        j = _post(url, body, headers)  # an older model that does not know these options
    u = j.get("usage") or {}
    last_usage = (u.get("input_tokens"), u.get("output_tokens"))
    text = "".join(part.get("text", "") for part in j.get("content", []) if part.get("type") == "text")
    if j.get("stop_reason") == "max_tokens":
        raise CutOff(text)
    m = re.search(r"\{.*\}", text, re.S)  # the JSON object, without any words around it
    return m.group(0) if m else text


ASK = {"openai": _ask_openai, "gemini": _ask_gemini, "claude": _ask_claude, "custom": _ask_custom}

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


def _price(provider, model):
    """$ per million tokens (input, output). A custom AI uses the prices typed in Settings, or a careful guess."""
    if provider == "claude":
        return _claude_price(model)
    if provider == "custom":
        return (_custom.get("price_in") or 1.00, _custom.get("price_out") or 5.00)
    return PRICES.get(provider, (0.20, 1.00))


def estimate_cost(provider, model, prompt, raw_response):
    """Rough $ cost of one call: about 4 characters per token."""
    price_in, price_out = _price(provider, model)
    in_tokens, out_tokens = len(prompt) / 4, len(raw_response or "") / 4
    return (in_tokens / 1_000_000) * price_in + (out_tokens / 1_000_000) * price_out


def _log_call(provider, model, prompt, raw):
    """Count the call for the monthly limit and write it to the usage ledger (PC only)."""
    if model == "test-model":  # the rule checks use a pretend AI; it must never reach the real bill
        return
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
        price_in, price_out = _price(provider, model)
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
    if v.lower().rstrip(".") in {"unknown", "not confirmed", "n/a", "none", "null", "not stated", "not mentioned"}:
        return ""
    w = v.split()
    return " ".join(w[:words]) + ("…" if len(w) > words else "")


def _country(value):
    """One name per country: "USA (Lexington, Kentucky)" and "United States" are both US; "Unknown (...)" is empty."""
    v = re.split(r"\s*[(;/]", value or "")[0].strip(" .,")
    v = re.sub(r"^the\s+", "", v, flags=re.I)
    if v.lower() in {"unknown", "not confirmed", "not stated"}:
        return ""
    if v.lower() in {"multiple", "multiple countries", "various", "several countries", "global", "worldwide", "international"}:
        return "Multiple countries"
    try:
        from .places import CANON, DEMONYMS
        v = DEMONYMS.get(v, v)
        return CANON.get(v, v)
    except ImportError:  # loaded on its own by the Search Center
        return v


# Why the last describe() call gave no fields, so every card can say what happened to the AI step.
last_status = ""


def describe(title, text, publisher="", summary=""):
    """The AI's fields for one article, or None (AI off, run limit reached, or the call failed).
    Without article text the headline, the outlet's name and the page's own summary are used instead."""
    global last_status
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
    if not (text or title):
        last_status = "no article text"
        return None
    prompt = PROMPT.format(title=title or "",
                           text=(text or f"(not available)\nNews outlet: {publisher or 'not known'}\nSummary: {summary or 'none'}")[:MAX_TEXT],
                           target_categories=", ".join(TARGET_CATEGORIES))
    if not text:
        prompt = HEADLINE_NOTE + prompt
    out = _one_answer(cfg, prompt)
    if out and problems(out) and _calls < MAX_CALLS:
        status = last_status
        second = _one_answer(cfg, prompt + AGAIN.format(problems="; ".join(problems(out))))
        if second and len(problems(second)) < len(problems(out)):
            out = second
        last_status = status
    if out:
        out["loss"] = short_loss(out["loss"])
    return out


def _whole_sentences(text, limit=MAX_LOSS_WORDS):
    """A text that is still too long keeps its first full sentences; the first one always stays."""
    kept = []
    for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text):
        if kept and len(" ".join(kept + [part]).split()) > limit:
            break
        kept.append(part)
    return " ".join(kept)


def short_loss(text, limit=MAX_LOSS_WORDS):
    """Keep to the card standard's length: whole sentences first, then the first sentence up to its last comma that fits."""
    text = _whole_sentences(text, limit)
    if len(text.split()) <= limit:
        return text
    parts = re.split(r"(?<=[,;:])\s+|\s+(?=[(–—])", text)
    kept = []
    for part in parts:
        if kept and len(" ".join(kept + [part]).split()) > limit:
            break
        kept.append(part)
    short = " ".join(kept).rstrip(" ,;:(–—-")
    if not MIN_LOSS_WORDS + 4 <= len(short.split()) <= limit:
        return text  # no good place to stop: a long line is better than a broken one
    return short + "."


def _one_answer(cfg, prompt):
    """One call: the cleaned fields, or None with the reason in last_status."""
    global _calls, _stopped, last_status
    provider, model, key = cfg
    _calls += 1
    try:
        raw = _ask_claude(model, key, prompt, card=True) if provider == "claude" else ASK[provider](model, key, prompt)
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
    except CutOff as e:
        _log_call(provider, model, prompt, str(e))
        last_status = f"{model} answer was cut off at the token limit"
        print(f"  AI error: {last_status}")
        return None
    except Exception as e:  # timeout, network, an answer that is not JSON
        last_status = f"{provider} {model} failed: {type(e).__name__}"
        print(f"  AI error: {last_status}")
        return None
    if not isinstance(data, dict):
        last_status = f"{model} answer was not a JSON object"
        return None
    out = {k: _clean(data.get(k)) for k in FIELDS}
    out["country"] = _country(out["country"])
    out["target"], out["hacked_by"] = _short_target(out["target"]), _attacker(out["hacked_by"])
    out["country_likely"] = bool(out["country"]) and data.get("country_basis") == "likely"
    if not any(out[k] for k in FIELDS):
        last_status = f"{model} answered with no fields"
    else:
        last_status = f"{model} ok"
    conf = _clean(data.get("confirmation"), 6).lower()
    out["confirmation"] = conf if conf in CONFIRMATIONS else ""
    out["kind"] = KINDS.get(_clean(data.get("news_type"), 3).lower(), "")
    out["attack_date"] = _clean(data.get("attack_date"), 1)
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


def _short_target(v):
    """At most about 12 words: a longer explanation in brackets is dropped, so the card and the picture stay readable."""
    if len(v.split()) > 12:
        v = re.sub(r"\s*\([^)]*\)?", "", v).strip() or v
    w = v.split()
    return " ".join(w[:12])


def _attacker(v):
    """"Unknown (no attacker, malware or CVE named)" says nothing: that is just Unknown."""
    return "" if re.match(r"unknown\s*\((?:.*\b(?:no|not|unnamed|none)\b).*", v, re.I) else v


def apply(rec, fields):
    """Put the AI's fields on a card. Empty AI values leave the card's own values in place."""
    if fields.get("country"):
        rec["country"] = fields["country"]
        rec.pop("country_likely", None)
        if fields.get("country_likely"):  # the card says "(likely)": a judgement, not something the news states
            rec["country_likely"] = True
    if fields.get("target"):
        rec["target"] = rec["target_key"] = fields["target"]
    if fields.get("hacked_by"):
        rec["group"] = rec["group_key"] = fields["hacked_by"]
    parts = [fields["loss"]] if fields.get("loss") else []
    if fields.get("confirmation") in CONFIRMATIONS[:2]:  # "reported" is already the card's status
        parts.append(fields["confirmation"].capitalize() + ".")
    if fields.get("loss"):  # without a stated loss the card keeps its own line
        impact = " ".join(p if p.endswith((".", "…")) else p + "." for p in parts)
        if fields.get("method"):
            impact += " Way in: " + fields["method"].rstrip(".") + "."
        rec["impact"], rec["impact_src"] = impact, "ai"
    if fields.get("kind"):
        rec["ai_kind"] = fields["kind"]
    day, published = read_day(fields.get("attack_date")), publish_date(rec)
    if day and published and day.date() <= published.date():
        rec["attack_date"] = day.strftime("%d %b %Y")
    rec["ai"] = fields.get("provider", "")
