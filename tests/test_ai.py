"""AI writing: off without a key, fields from a (fake) answer, safe on errors. Run: python tests/test_ai.py"""
import json
import os
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch import ai  # noqa: E402


def run():
    ok = True
    def check(cond, msg):
        nonlocal ok
        if not cond:
            ok = False
            print("FAIL", msg)
    for k in ("AI_PROVIDER", "AI_MODEL", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        os.environ.pop(k, None)
    ai.config = (lambda real: real)(ai.config)
    check(ai.describe("t", "text") is None or ai.config() is not None, "no key: AI is off")
    calls = []
    answer = {"country": "Canada", "target": "Alberta provincial IT systems", "hacked_by": "Unknown",
              "method": "", "loss": "Personal data of residents accessed", "confirmation": "confirmed by victim"}
    def fake_post(url, body, headers):
        calls.append(url)
        if "openai" in url:
            return {"choices": [{"message": {"content": json.dumps(answer)}}]}
        if "anthropic" in url:
            return {"content": [{"type": "text", "text": "Here is the row: " + json.dumps(answer)}]}
        return {"candidates": [{"content": {"parts": [{"text": json.dumps(answer)}]}}]}
    ai._post = fake_post
    for provider, key in (("openai", "OPENAI_API_KEY"), ("gemini", "GEMINI_API_KEY"), ("claude", "ANTHROPIC_API_KEY")):
        ai.config = lambda p=provider: (p, "test-model", "k" * 30)
        ai._stopped, ai._calls = "", 0
        out = ai.describe("Alberta confirms breach", "article text")
        check(out and out["country"] == "Canada" and out["hacked_by"] == "" and out["provider"] == provider, f"{provider} answer read")
        rec = {"country": "", "group": "", "impact": "Systems breached"}
        ai.apply(rec, out)
        check(rec["country"] == "Canada" and rec["group"] == "" and rec["impact"].startswith("Personal data")
              and "Confirmed by victim" in rec["impact"] and rec["ai"] == provider, f"{provider} fields on the card: {rec}")
    def refused(url, body, headers):
        raise urllib.error.HTTPError(url, 429, "quota", {}, None)
    ai._post = refused
    ai._stopped, ai._calls = "", 0
    check(ai.describe("t", "x") is None and ai._stopped, "no quota: AI stops for the run")
    print("ai:", "all passed" if ok else "failures above")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
