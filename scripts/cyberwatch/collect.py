"""One collection run: read every feed, sort headlines, update cards, save."""

import datetime as dt
import os
import re
import sys

from .places import BD_NAME_RE, MM_NAME_RE
from .sources import ADVISORY_FEEDS, ADVISORY_QUERIES, BD_QUERIES, FEEDS, GN_QUERIES, MM_QUERIES, fetch, gn_url, normal_date, parse_items
from .classify import WARN_RE, advisory_issuer, classify_headline, is_attack
from .extract import extract_fields
from .merge import add_link, collapse, different_places, distinct_tokens, link_id, same_story
from .dates import publish_date
from .store import KEEP_SEEN_DAYS, archive_old, known_ids, load_seen, load_store, save_store, window_days


def main():
    store = load_store()
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=6)))
    today = now.strftime("%Y-%m-%d")
    run_time = now.strftime("%d %b %Y, %H:%M (Dhaka)")
    seen = load_seen(store, today)
    for lid in known_ids(store):
        seen.setdefault(lid, today)

    window = os.environ.get("BACKFILL_WINDOW", "2d")
    is_backfill = window_days(window) > 3  # a long search window means older news is being filled in
    feeds = [(u, "en", u.split("/")[2]) for u in FEEDS]
    feeds += [(gn_url(q, window), "en", "GN " + q) for q in GN_QUERIES]
    bd_feeds = {gn_url(q, window) for q in BD_QUERIES}
    feeds += [(gn_url(q, window), "en", "GN " + q) for q in BD_QUERIES]
    mm_feeds = {gn_url(q, window) for q in MM_QUERIES}
    feeds += [(gn_url(q, window), "en", "GN " + q) for q in MM_QUERIES]
    adv_feeds = {gn_url(q, window) for q in ADVISORY_QUERIES} | set(ADVISORY_FEEDS)
    feeds += [(gn_url(q, window), "en", "ADV " + q) for q in ADVISORY_QUERIES]
    feeds += [(u, "en", "ADV " + u.split("/")[2]) for u in ADVISORY_FEEDS]
    # Filter v2 decides. The old filter's verdict is still recorded where the two disagree, for review.
    shadow = store.get("filter_shadow") or {"since": today, "would_add": [], "would_drop": []}
    shadow.pop("advisories", None)
    shadow["note"] = "would_add: kept by filter v2, old filter would have dropped. would_drop: dropped by v2, old kept."
    shadow_seen = {x["id"] for k in ("would_add", "would_drop") for x in shadow[k]}
    advisories = store.get("advisories", [])
    adv_seen = {x["id"] for x in advisories}
    # Non-English searches are paused until a translation service is chosen (see the project task list).
    new = []
    stats = {}
    for feed, lang, label in feeds:
        st = {"items": 0, "new": 0, "error": ""}
        try:
            for item in parse_items(fetch(feed)):
                st["items"] += 1
                # Google News titles end with " - Publisher"; drop that part for matching and storage.
                item["title"] = re.sub(r"\s+-\s+[^-]{2,60}$", "", item["title"]) if "news.google.com" in feed else item["title"]
                k = item["link"] or item["title"]
                if not k or link_id(k) in seen:
                    continue
                # Only items that are kept are remembered, so a rejected headline is judged again
                # whenever the rules change.
                place_ok = not ((feed in bd_feeds and not BD_NAME_RE.search(item["title"])) or
                                (feed in mm_feeds and not MM_NAME_RE.search(item["title"])))
                kind = classify_headline(item["title"]) if place_ok else ""
                if feed in adv_feeds and kind == "incident":
                    kind = "advisory" if WARN_RE.search(item["title"]) else kind
                old_ok = is_attack(item["title"]) and place_ok
                lid = link_id(k)
                if lid not in shadow_seen and kind != "advisory" and (kind == "incident") != old_ok:
                    shadow["would_add" if kind == "incident" else "would_drop"].append(
                        {"id": lid, "date": today, "title": item["title"][:200], "link": item["link"], "feed": label})
                    shadow_seen.add(lid)
                if kind == "advisory":
                    if lid not in adv_seen:
                        advisories.insert(0, {"id": lid, "date": normal_date(item["pub"], now.strftime("%d %b %Y")),
                                              "found_iso": now.astimezone(dt.timezone.utc).isoformat(),
                                              "title": item["title"], "source": item["link"],
                                              "issuer": advisory_issuer(item["title"]),
                                              "bangladesh": bool(BD_NAME_RE.search(item["title"]))})
                        adv_seen.add(lid)
                    seen[lid] = today
                    continue
                if kind != "incident":
                    continue
                # Non-English items come from a search in their own language, so they are kept here
                # and checked after translation.
                item["lang"] = lang
                item["_k"] = k
                new.append(item)
                st["new"] += 1
        except Exception as e:  # keep going if one feed fails
            st["error"] = str(e)[:80]
            print(f"feed failed: {feed[:80]}: {e}", file=sys.stderr)
        stats[label] = st

    store["incidents"] = [x for x in store["incidents"] if x.get("title")]

    # Merge duplicates already stored (one card per incident, up to 3 links each).
    store["incidents"] = collapse(store["incidents"])

    fresh = []
    for item in new:
        # Look in this run's new cards first, then in the newest stored cards.
        t = item["title"].lower()
        toks = distinct_tokens(item["title"])
        card = None
        for c in fresh + store["incidents"][:400]:
            if c.get("title", "").lower() == t or (not different_places(item["title"], c.get("title", ""))
                                                   and same_story(toks, distinct_tokens(c.get("title", "")))):
                card = c
                break
        seen[link_id(item["_k"])] = today
        if card is not None:
            add_link(card, item["link"])
            continue
        fields = extract_fields(item)
        rec = {
            "found_at": run_time,
            "found_iso": now.astimezone(dt.timezone.utc).isoformat(),
            "date": item.get("_date") or normal_date(item["pub"], now.strftime("%d %b %Y")),
            "title": item["title"],
            "source": item["link"],
            "sources": [item["link"]] if item["link"] else [],
            "link_ids": [link_id(item["link"])] if item["link"] else [],
            "source_count": 1,
            "status": "Reported",
            "lang": item.get("lang", "en"),
            **fields,
        }
        if is_backfill:
            rec["backfill"] = True
        fresh.append(rec)

    fresh_keys = {(c["source"], c["title"]) for c in fresh}
    # Merge again with the new cards in, so a new report of a known story joins its card in this run.
    store["incidents"] = collapse(fresh + store["incidents"])
    fresh = [c for c in store["incidents"] if (c.get("source"), c.get("title")) in fresh_keys]
    # Archive after the new items are added, so older backfill items go to archive/ in the same run.
    store["incidents"], archived = archive_old(store["incidents"], now)
    if archived:
        print(f"archived {archived} older incidents")
    cut = (now - dt.timedelta(days=KEEP_SEEN_DAYS)).strftime("%Y-%m-%d")
    store["seen"] = dict(sorted((k, v) for k, v in seen.items() if v >= cut))
    store["last_run"] = run_time
    store["runs"] = (store.get("runs", []) + [now.astimezone(dt.timezone.utc).isoformat()])[-200:]
    store["last_new_count"] = len(fresh)
    store["feed_stats"] = stats
    for k in ("would_add", "would_drop"):
        shadow[k] = shadow[k][-300:]
    store["filter_shadow"] = shadow
    adv_cut = now.astimezone(dt.timezone.utc) - dt.timedelta(days=365)  # warnings are kept for a year
    store["advisories"] = [a for a in advisories if (publish_date(a) or adv_cut) >= adv_cut][:300]
    save_store(store)
    print(f"new incidents added: {len(fresh)}, advisories stored: {len(store['advisories'])}")
