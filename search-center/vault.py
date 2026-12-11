"""Vault: keeps the information of each news item, not only its link.

For every incident in the data, the vault saves one JSON file in search-center/vault/:
  - the record exactly as collected (title, date, country, target, impact, source links)
  - the article text and description, if the article could be read at the time
  - when it was saved, and why it could not be read (if it could not)

Nothing in the vault is deleted or overwritten by a later run. If a file already exists, it is kept as is.
So a link that dies in two years still leaves its information in the vault.

Run:  python search-center/vault.py [path-to-repo]
Needs internet access on the machine that runs it. Gaps (no text) are normal:
Google News links often cannot be opened, and paywalled pages return little text.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(HERE)
VAULT = os.path.join(HERE, "vault")
ARTICLE_PY = os.path.join(REPO, "scripts", "cyberwatch", "article.py")
PAUSE_SECONDS = 1.0  # be polite to news sites


def _load_fetcher():
    spec = importlib.util.spec_from_file_location("cw_article", ARTICLE_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.fetch_article


def _records():
    import glob
    from build_index import load_records, record_id  # same folder
    for rec in load_records():
        if rec.get("title"):
            yield record_id(rec), rec


def _path_for(rid: str) -> str:
    # One folder per first two characters keeps folders small.
    folder = os.path.join(VAULT, rid[:2])
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, rid + ".json")


def main() -> None:
    fetch_article = _load_fetcher()
    saved = skipped = failed = 0
    for rid, rec in _records():
        path = _path_for(rid)
        if os.path.exists(path):
            skipped += 1
            continue
        url = rec.get("source", "")
        result = fetch_article(url) if url else {"ok": False, "text": "", "desc": "", "reason": "no link"}
        text = result.get("text", "") or ""
        entry = {
            "id": rid,
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "record": rec,                       # the record exactly as collected
            "link": url,
            "article_ok": bool(result.get("ok")),
            "article_reason": result.get("reason", ""),
            "article_desc": result.get("desc", "") or "",
            "article_text": text,
            "article_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest() if text else "",
        }
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(entry, fh, ensure_ascii=False, indent=2)
        if result.get("ok"):
            saved += 1
        else:
            failed += 1
        time.sleep(PAUSE_SECONDS)
    print(f"ভল্ট: নতুন সেভ {saved} টি (লেখাসহ), লেখা পাওয়া যায়নি {failed} টি, আগে থেকে ছিল {skipped} টি")


def load_bodies() -> dict[str, str]:
    """Used by build_index.py: id -> article description + text, for every vault file."""
    bodies: dict[str, str] = {}
    if not os.path.isdir(VAULT):
        return bodies
    for root, _, files in os.walk(VAULT):
        for name in files:
            if not name.endswith(".json"):
                continue
            with open(os.path.join(root, name), encoding="utf-8") as fh:
                entry = json.load(fh)
            body = " ".join(x for x in (entry.get("article_desc", ""), entry.get("article_text", "")) if x)
            bodies[entry["id"]] = body
    return bodies


if __name__ == "__main__":
    main()
