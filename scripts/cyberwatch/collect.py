"""One collection run: read every feed, sort headlines, update cards, save."""

import datetime as dt
import os
import time
import re
import sys

from .places import BD_NAME_RE, MM_NAME_RE
from .sources import month_windows, publisher_of
from .sources import (ADVISORY_FEEDS, ADVISORY_QUERIES, BD_QUERIES, FEEDS, GN_QUERIES, MM_QUERIES,
                      bangladeshi_publisher, fetch, gn_url, normal_date, parse_items, tidy_title)
from .classify import WARN_RE, advisory_issuer, classify_headline
from .extract import extract_fields, impact_line, pick_country, pick_group, plain_text
from .article import fetch_article
from .reading import article_fields, full_fields
from .merge import (add_link, background_impact, card_ids, card_links, collapse, different_places, distinct_tokens, link_id,
                    publisher_key, same_story, set_sources)
from .dates import publish_date
from .store import (KEEP_SEEN_DAYS, archive_files, archive_old, known_ids, load_json, load_seen, load_store, save_store,
                    window_days, write_archive_index, write_json)


# Full articles read per run. A new card that is not read keeps its headline-based fields.
MAX_ARTICLE_READS = 60

# When the last run was longer ago than the normal search window (the computer or GitHub stopped for a while),
# search back to that run instead, up to this many days, so the news in between is not missed.
MAX_CATCH_UP_DAYS = 30


def catch_up_window(window, runs, now):
    """The normal window ("2d"), or a longer one that reaches back to the last run after a long gap."""
    try:
        last = dt.datetime.fromisoformat(runs[-1])
    except (IndexError, TypeError, ValueError):
        return window
    gap_days = (now - last).days + 1  # +1: also cover the day the last run happened
    if gap_days <= window_days(window):
        return window
    return f"{min(gap_days, MAX_CATCH_UP_DAYS)}d"


def fill_bangladesh(cards):
    """A card with no country, told by a Bangladeshi paper, is a Bangladesh story ("NCTB website hacked")."""
    for c in cards:
        if not c.get("country") and any(bangladeshi_publisher(name, link)
                                         for link, name in (c.get("source_names") or {}).items()):
            c["country"] = "Bangladesh"


def apply_article(rec, text, desc):
    """Fill a card from its article: the impact, purpose and keywords, and the country, target and group that the
    headline left empty (the headline wins where it named them)."""
    read = article_fields(rec.get("title", ""), text, desc)
    told_loss = read.get("impact_src") == "article"
    if rec.get("impact") and not told_loss:  # the article said nothing new about the loss
        for k in ("impact", "impact_src"):
            read.pop(k, None)
    rec.update({k: v for k, v in read.items() if v})
    for k, v in full_fields(rec.get("title", ""), text, desc).items():
        if v and not rec.get(k):
            rec[k] = v
            if k == "target":
                rec["target_key"] = v
            if k == "group":
                rec["group_key"] = v
    return told_loss


# Cards made before the current reading rules (DETAILS_VERSION) are read again, a few each run: the most reported
# stories first, then the newest. Each card's links are tried in turn until one opens; each card is tried once.
DETAILS_VERSION = 2
REREAD_DAYS = 3
MAX_REREADS = 15
LINKS_PER_CARD = 3


def reread_stored(cards, now, budget):
    budget = min(budget, MAX_REREADS)
    if budget <= 0:
        return
    cutoff = (now - dt.timedelta(days=REREAD_DAYS)).astimezone(dt.timezone.utc).isoformat()
    todo = [c for c in cards if c.get("details") != DETAILS_VERSION and c.get("found_iso", "") >= cutoff]
    todo.sort(key=lambda c: (c.get("source_count") or 1, c.get("found_iso", "")), reverse=True)
    done = 0
    for c in todo[:budget]:
        c["details"] = DETAILS_VERSION
        reason = ""
        # Publishers' own links first: they open without asking Google, which limits how often it answers.
        for link in sorted(card_links(c), key=lambda l: "news.google.com" in l)[:LINKS_PER_CARD]:
            art = fetch_article(link)
            if art["url"]:  # show the publisher's own link instead of the Google News one
                names = c.get("source_names") or {}
                links = [art["url"] if l == link else l for l in card_links(c)]
                if c.get("source") == link:
                    c["source"] = art["url"]
                set_sources(c, links, card_ids(c) | {link_id(art["url"])},
                            {art["url"]: names[link]} if names.get(link) else None)
            if art["ok"]:
                told_loss = apply_article(c, art["text"], art["desc"])
                c["read"] = "article"
                c.pop("read_note", None)
                if told_loss:  # this link told what was lost; no need to try the next one
                    done += 1
                    break
                reason = "article says little about the loss"
                continue
            reason = art["reason"]
        else:
            if reason and c.get("read") != "article":
                c["read_note"] = reason
    if todo:
        print(f"  older cards read again: {done} of {min(len(todo), budget)} tried ({len(todo)} waiting)")


def fill_from_headline(cards):
    """Country and hacker group from the headline for cards that have none: the rules have learned states and
    provinces ("Alberta" is Canada) and more ways of naming a group ("hacker group Azur")."""
    for c in cards:
        if background_impact(c.get("impact", "")):  # about other victims or an earlier report, not this attack
            c["impact"] = impact_line(c.get("title", ""))
            c["impact_src"] = "headline" if c["impact"] else ""
        if c.get("country") and c.get("group"):
            continue
        text = plain_text(c.get("title", ""))
        if not c.get("country"):
            c["country"] = pick_country(text)
        if not c.get("group"):
            g = pick_group(text)
            if g:
                c["group"] = c["group_key"] = g


def tidy_archive_sources():
    """Archived months saved before outlets were counted: one link per outlet and the count fixed, once."""
    changed = False
    for path in archive_files():
        month = load_json(path, {"incidents": []})
        old = [c for c in month.get("incidents", []) if c.get("publishers") is None]
        for c in old:
            set_sources(c, card_links(c), card_ids(c))
        if old:
            write_json(path, month)
            changed = True
    if changed:
        write_archive_index()


def use_publisher_link(rec, url, publisher):
    """Show the publisher's own link instead of the Google News one.

    It is still one report, so the card counts one link id (the publisher's). The Google News link's id is
    already in the seen list, so that link cannot bring the same report back as a new card either.
    """
    rec["source"] = url
    set_sources(rec, [url], {link_id(url)}, {url: publisher} if publisher else None, publishers=set())


def main():
    store = load_store()
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=6)))
    today = now.strftime("%Y-%m-%d")
    run_time = now.strftime("%d %b %Y, %H:%M (Dhaka)")
    seen = load_seen(store, today)
    for lid in known_ids(store):
        seen.setdefault(lid, today)

    window = os.environ.get("BACKFILL_WINDOW", "2d")
    # BACKFILL_MONTHS ("2026-01..2026-09") searches each calendar month separately, which finds far more older
    # news than one long window (Google News returns at most about 100 items per search).
    windows = month_windows(os.environ.get("BACKFILL_MONTHS", ""))
    is_backfill = bool(windows) or window_days(window) > 3  # older news is being filled in on purpose
    if not windows:
        caught_up = catch_up_window(window, store.get("runs", []), now)
        if caught_up != window:
            print(f"last run was long ago: searching the last {caught_up} instead of {window}")
            window = caught_up
    windows = windows or [window]
    label_of = (lambda q, w: f"{q} [{w[6:]}]") if is_backfill and windows[0].startswith("month:") else (lambda q, w: q)
    feeds = [] if windows[0].startswith("month:") else [(u, "en", u.split("/")[2]) for u in FEEDS]
    bd_feeds, mm_feeds, adv_feeds = set(), set(), set(ADVISORY_FEEDS)
    for w in windows:
        feeds += [(gn_url(q, w), "en", "GN " + label_of(q, w)) for q in GN_QUERIES]
        bd_feeds |= {gn_url(q, w) for q in BD_QUERIES}
        feeds += [(gn_url(q, w), "en", "GN " + label_of(q, w)) for q in BD_QUERIES]
        mm_feeds |= {gn_url(q, w) for q in MM_QUERIES}
        feeds += [(gn_url(q, w), "en", "GN " + label_of(q, w)) for q in MM_QUERIES]
        adv_feeds |= {gn_url(q, w) for q in ADVISORY_QUERIES}
        feeds += [(gn_url(q, w), "en", "ADV " + label_of(q, w)) for q in ADVISORY_QUERIES]
    if not windows[0].startswith("month:"):
        feeds += [(u, "en", "ADV " + u.split("/")[2]) for u in ADVISORY_FEEDS]
    pause = 1.0 if len(feeds) > 80 else 0  # be gentle with Google News during a long backfill
    advisories = store.get("advisories", [])
    adv_seen = {x["id"] for x in advisories}
    # Non-English searches are paused until a translation service is chosen (see the project task list).
    new = []
    stats = {}
    for feed, lang, label in feeds:
        if pause:
            time.sleep(pause)
        st = {"items": 0, "new": 0, "error": ""}
        try:
            for item in parse_items(fetch(feed)):
                st["items"] += 1
                # Google News titles end with " - Publisher": keep the publisher's name, drop it from the title.
                pub_m = re.search(r"\s+-\s+([^-]{2,60})$", item["title"]) if "news.google.com" in feed else None
                item["publisher"] = pub_m.group(1).strip() if pub_m else publisher_of(item["link"])
                if pub_m:
                    item["title"] = item["title"][:pub_m.start()]
                item["title"] = tidy_title(item["title"])
                k = item["link"] or item["title"]
                if not k or link_id(k) in seen:
                    continue
                # Only items that are kept are remembered, so a rejected headline is judged again
                # whenever the rules change.
                bd_by_publisher = (feed in bd_feeds and not BD_NAME_RE.search(item["title"])
                                   and bangladeshi_publisher(item["publisher"], item["link"]))
                place_ok = not ((feed in bd_feeds and not BD_NAME_RE.search(item["title"]) and not bd_by_publisher) or
                                (feed in mm_feeds and not MM_NAME_RE.search(item["title"])))
                kind = classify_headline(item["title"]) if place_ok else ""
                if feed in adv_feeds and kind == "incident":
                    kind = "advisory" if WARN_RE.search(item["title"]) else kind
                lid = link_id(k)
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
    reads = 0  # full articles read this run; the rest of the new cards use headline fields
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
            add_link(card, item["link"], item.get("publisher", ""))
            continue
        fields = extract_fields(item)
        rec = {
            "found_at": run_time,
            "found_iso": now.astimezone(dt.timezone.utc).isoformat(),
            "date": item.get("_date") or normal_date(item["pub"], now.strftime("%d %b %Y")),
            "title": item["title"],
            "source": item["link"],
            "sources": [item["link"]] if item["link"] else [],
            "source_names": {item["link"]: item["publisher"]} if item["link"] and item.get("publisher") else {},
            "link_ids": [link_id(item["link"])] if item["link"] else [],
            "publishers": [publisher_key(item["link"], item.get("publisher", ""))] if item["link"] else [],
            "source_count": 1,
            "status": "Reported",
            "lang": item.get("lang", "en"),
            **fields,
        }
        rec["v"] = 2
        # Full text: the feed's own body first (no extra request), then the article page for the rest.
        text, desc, read, note = "", "", "headline", ""
        if len(item.get("body", "")) > 200:
            text, read = item["body"], "feed"
        elif reads < MAX_ARTICLE_READS:
            reads += 1
            art = fetch_article(item["link"])
            if art["url"]:
                use_publisher_link(rec, art["url"], item.get("publisher", ""))
            if art["ok"]:
                text, desc, read = art["text"], art["desc"], "article"
            else:
                note = art["reason"]
        else:
            note = "not read: run limit reached"
        if text:
            apply_article(rec, text, desc)
        rec["read"] = read
        rec["details"] = DETAILS_VERSION
        if note:
            rec["read_note"] = note
        if is_backfill:
            rec["backfill"] = True
        fresh.append(rec)

    reread_stored(store["incidents"], now, MAX_ARTICLE_READS - reads)
    fresh_keys = {(c["source"], c["title"]) for c in fresh}
    # Merge again with the new cards in, so a new report of a known story joins its card in this run.
    store["incidents"] = collapse(fresh + store["incidents"])
    fill_bangladesh(store["incidents"])
    fill_from_headline(store["incidents"])
    for c in store["incidents"]:  # one link per outlet; count outlets, not links (cards saved before this rule)
        if c.get("publishers") is None:
            set_sources(c, card_links(c), card_ids(c))
    tidy_archive_sources()
    for c in store["incidents"]:  # cards saved before titles were tidied
        c["title"] = tidy_title(c.get("title", "")) or c.get("title", "")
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
    adv_cut = now.astimezone(dt.timezone.utc) - dt.timedelta(days=365)  # warnings are kept for a year
    store["advisories"] = [a for a in advisories if (publish_date(a) or adv_cut) >= adv_cut][:1500]
    save_store(store)
    print(f"new incidents added: {len(fresh)}, advisories stored: {len(store['advisories'])}")
