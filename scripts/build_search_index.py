"""Build search-page/search-index.json from every stored card (live and archived).

Run after each collection, so the Search page always covers the same news as the rest of the site:

    python scripts/build_search_index.py

The file is a table: one list of column names and one row per card, newest first. Standard library only.
"""

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cyberwatch.dates import publish_date  # noqa: E402
from cyberwatch.store import INCIDENTS, ROOT, load_archive, load_json, write_json  # noqa: E402

OUT = ROOT / "search-page" / "search-index.json"
COLUMNS = ["id", "date_iso", "date_text", "title", "country", "attacker", "group_name", "target", "impact",
           "status", "lang", "source_url", "sources"]


def row(card):
    published = publish_date(card)
    source = card.get("source") or ""
    return [
        hashlib.sha1((source or card.get("title", "")).encode("utf-8")).hexdigest()[:16],
        published.strftime("%Y-%m-%d") if published else "",
        card.get("date") or "",
        card.get("title") or "",
        card.get("country") or "",
        card.get("attacker") or "",
        card.get("group") or "",
        card.get("target") or "",
        card.get("impact") or "",
        card.get("status") or "Reported",
        card.get("lang") or "en",
        source,
        list(card.get("sources") or ([source] if source else [])),
    ]


def main():
    cards = load_json(INCIDENTS, {"incidents": []}).get("incidents", []) + load_archive()
    seen, rows = set(), []
    for card in cards:
        key = (card.get("title") or "").strip().lower()
        if not key or key in seen:  # a card can sit in both files for one run while it is being archived
            continue
        seen.add(key)
        rows.append(row(card))
    rows.sort(key=lambda r: (r[1], r[0]), reverse=True)
    write_json(OUT, {"columns": COLUMNS, "count": len(rows), "incidents": rows})
    print(f"search index: {len(rows)} cards")


if __name__ == "__main__":
    main()
