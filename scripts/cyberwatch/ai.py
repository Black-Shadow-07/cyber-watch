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
FIELD_WORDS = 30       # each field is asked to stay under this many words

PROMPT = """You fill one row of a cyber incident table from a news article.
Answer with JSON only, with these keys:
"country": the country of the victim (one country name),
"target": the organisation and system that was attacked (short),
"hacked_by": the attacker or group named in the article, or "Unknown",
"method": how they got in (flaw, CVE, tool, phishing), or "",
"loss": what was taken, exposed or shut down, with numbers if given,
"confirmation": one of "confirmed by victim", "claimed by attacker", "reported, not confirmed".
Use only facts in the article. If a fact is not in the article, write "Unknown" (or "" for method).
Keep each value under {words} words. Do not copy long sentences.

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


def _ask_openai(model, key, prompt):
    j = _post("https://api.openai.com/v1/chat/completions",
              {"model": model, "messages": [{"role": "user", "content": prompt}],
               "response_format": {"type": "json_object"}},
              {"Authorization": "Bearer " + key})
    return j["choices"][0]["message"]["content"]


def _ask_gemini(model, key, prompt):
    url = ("https://generativelanguage.googleapis.com/v1beta/models/" + urllib.parse.quote(model, safe="")
           + ":generateContent")
    j = _post(url, {"contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"}},
              {"x-goog-api-key": key})
    return j["candidates"][0]["content"]["parts"][0]["text"]


def _ask_claude(model, key, prompt):
    j = _post("https://api.anthropic.com/v1/messages",
              {"model": model, "max_tokens": 700, "messages": [{"role": "user", "content": prompt}]},
              {"x-api-key": key, "anthropic-version": "2023-06-01"})
    text = "".join(part.get("text", "") for part in j.get("content", []) if part.get("type") == "text")
    m = re.search(r"\{.*\}", text, re.S)  # the JSON object, without any words around it
    return m.group(0) if m else text


ASK = {"openai": _ask_openai, "gemini": _ask_gemini, "claude": _ask_claude}

# Estimated $ per million tokens (input, output), for the small/cheap model each provider defaults to
# (settings_store.py's _default_model). A costlier model chosen by hand will cost more than this estimate.
PRICES = {"openai": (0.25, 2.00), "gemini": (0.10, 0.40), "claude": (0.10, 0.50)}


def estimate_cost(provider, prompt, raw_response):
    """Rough $ cost of one call: about 4 characters per token, at this provider's cheap-model rate."""
    price_in, price_out = PRICES.get(provider, (0.20, 1.00))
    in_tokens, out_tokens = len(prompt) / 4, len(raw_response or "") / 4
    return (in_tokens / 1_000_000) * price_in + (out_tokens / 1_000_000) * price_out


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


def describe(title, text):
    """The AI's fields for one article, or None (AI off, run limit reached, or the call failed)."""
    global _calls, _stopped
    cfg = config()
    if not cfg or _stopped or _calls >= MAX_CALLS or not text:
        return None
    provider, model, key = cfg
    prompt = PROMPT.format(words=FIELD_WORDS, title=title or "", text=text[:MAX_TEXT])
    _calls += 1
    try:
        raw = ASK[provider](model, key, prompt)
        _record_spend(estimate_cost(provider, prompt, raw))
        data = json.loads(raw)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429):  # bad key or no quota left: stop asking for the rest of this run
            _stopped = f"{provider} answered {e.code}"
            print(f"  AI stopped for this run: {_stopped}")
        return None
    except Exception:  # timeout, network, an answer that is not JSON
        return None
    if not isinstance(data, dict):
        return None
    out = {k: _clean(data.get(k)) for k in ("country", "target", "hacked_by", "method", "loss")}
    conf = _clean(data.get("confirmation"), 6).lower()
    out["confirmation"] = conf if conf in {"confirmed by victim", "claimed by attacker", "reported, not confirmed"} else ""
    out["provider"] = provider
    return out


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
