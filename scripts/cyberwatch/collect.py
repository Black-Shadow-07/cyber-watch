"""One collection run: read every feed, sort headlines, update cards, save."""

import datetime as dt
import email.utils
import os
import time
import re
import sys

from .places import BD_NAME_RE, MM_NAME_RE
from .sources import month_windows, publisher_of
from .sources import (ADVISORY_FEEDS, ADVISORY_QUERIES, BD_QUERIES, FEEDS, GN_QUERIES, MM_QUERIES,
                      bangladeshi_publisher, fetch, gn_url, normal_date, parse_items, tidy_title)
from .classify import WARN_RE, advisory_issuer, classify_incident
from .extract import extract_fields
from . import ai
from .article import fetch_article
from .reading import article_fields, full_fields
from .merge import (add_link, card_ids, card_links, collapse, different_places, distinct_tokens, link_id,
                    publisher_key, same_story, set_sources)
from .dates import publish_date
from .store import (KEEP_SEEN_DAYS, archive_files, archive_old, known_ids, load_json, load_seen, load_store, save_store,
                    window_days, write_archive_index, write_json)


# Full articles read per run. A new card that is not read keeps its headline-based fields.
MAX_ARTICLE_READS = 150   # every new card is read in full; with only the news since the last run this is enough
READ_TIME_LIMIT = 240     # seconds; a run stops reading articles after this so it ends before the next one starts

# Each run asks only for the news since the last run, plus this much overlap, so a story published just
# before the last run but listed late by Google News is not lost. Links already seen are skipped either way.
OVERLAP_HOURS = 3


def since_last_run(runs, now):
    """(window, cutoff): the search window that reaches back to the last run ("2h", "3d"), and the time before
    which items are skipped. With no earlier run: the last 2 days."""
    try:
        last = dt.datetime.fromisoformat(runs[-1])
    except (IndexError, TypeError, ValueError):
        return "2d", now - dt.timedelta(days=2)
    cutoff = last - dt.timedelta(hours=OVERLAP_HOURS)
    hours = max(1, int((now - cutoff).total_seconds() // 3600) + 1)
    if hours <= 48:
        return f"{hours}h", cutoff
    days = min(MAX_CATCH_UP_DAYS, -(-hours // 24))
    return f"{days}d", max(cutoff, now - dt.timedelta(days=days))


def published_before(item, cutoff):
    """True when the item has a publish time and it is before the cutoff."""
    try:
        pub = email.utils.parsedate_to_datetime(item.get("pub", ""))
    except (TypeError, ValueError, IndexError):
        return False
    if pub is None:
        return False
    if pub.tzinfo is None:
        pub = pub.replace(tzinfo=dt.timezone.utc)
    return pub < cutoff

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
    # AI writing (only when switched on in Settings and a key is set): it fills the card from the article.
    written = ai.describe(rec.get("title", ""), text)
    rec["ai_status"] = ai.last_status  # why the AI step did or did not fill this card (shown in the data)
    if written:
        ai.apply(rec, written)
        told_loss = told_loss or bool(written.get("loss"))
    return told_loss


# Cards made with the current reading rules carry this number. Only cards that carry it are joined by the
# same-victim rule (merge.py); cards collected before it stay as they were.
DETAILS_VERSION = 2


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


# A queued item is made into a card from its headline only when its article could not be read after this many
# tries, or after waiting this long (the news would otherwise be lost). During a backfill nothing waits.
MAX_TRIES = 3
MAX_WAIT_HOURS = 24
QUEUE_FIELDS = ("title", "link", "publisher", "pub", "lang", "_k", "_date")


def queue_item(item, lid, now):
    """What the queue keeps of a new item: its headline, link and dates, and a short summary. The feed body is
    kept only while it is short; a long one is read in the same run, so no article text is stored."""
    q = {k: item.get(k, "") for k in QUEUE_FIELDS}
    q.update({"_lid": lid, "summary": (item.get("summary") or "")[:300], "queued": now.astimezone(dt.timezone.utc).isoformat(),
              "tries": 0, "google_link": item["link"] if "news.google.com" in (item.get("link") or "") else ""})
    if len(item.get("body", "")) > 200:
        q["body"] = item["body"]
    return q


def give_up(item, now, is_backfill):
    """True when a queued item should become a card from its headline instead of waiting longer."""
    if is_backfill or item.get("tries", 0) >= MAX_TRIES:
        return True
    try:
        waited = now - dt.datetime.fromisoformat(item["queued"])
    except (KeyError, TypeError, ValueError):
        return True
    return waited > dt.timedelta(hours=MAX_WAIT_HOURS)


def new_card(item, now, run_time):
    fields = extract_fields(item)
    link = item["link"]
    rec = {
        "found_at": run_time,
        "found_iso": now.astimezone(dt.timezone.utc).isoformat(),
        "date": item.get("_date") or normal_date(item["pub"], now.strftime("%d %b %Y")),
        "title": item["title"],
        "source": link,
        "sources": [link] if link else [],
        "source_names": {link: item["publisher"]} if link and item.get("publisher") else {},
        "link_ids": [link_id(link)] if link else [],
        "publishers": [publisher_key(link, item.get("publisher", ""))] if link else [],
        "source_count": 1,
        "status": "Reported",
        "lang": item.get("lang", "en"),
        **fields,
    }
    rec["v"] = 2
    return rec


def main():
    store = load_store()
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=6)))
    today = now.strftime("%Y-%m-%d")
    run_time = now.strftime("%d %b %Y, %H:%M (Dhaka)")
    seen = load_seen(store, today)
    for lid in known_ids(store):
        seen.setdefault(lid, today)

    window = (os.environ.get("BACKFILL_WINDOW") or "auto").strip()
    cutoff = None  # items published before this are skipped (only when collecting since the last run)
    # BACKFILL_MONTHS ("2026-01..2026-09") searches each calendar month separately, which finds far more older
    # news than one long window (Google News returns at most about 100 items per search).
    windows = month_windows(os.environ.get("BACKFILL_MONTHS", ""))
    is_backfill = bool(windows) or window_days(window) > 3  # older news is being filled in on purpose
    if not windows and window == "auto":
        window, cutoff = since_last_run(store.get("runs", []), now)
        print(f"collecting news since the last run: search window {window}, from {cutoff:%d %b %H:%M} UTC")
        is_backfill = False
    elif not windows:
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
                if cutoff is not None and published_before(item, cutoff):
                    continue  # older than the last run: already collected then (or not news for us)
                # Only items that are kept are remembered, so a rejected headline is judged again
                # whenever the rules change.
                bd_by_publisher = (feed in bd_feeds and not BD_NAME_RE.search(item["title"])
                                   and bangladeshi_publisher(item["publisher"], item["link"]))
                place_ok = not ((feed in bd_feeds and not BD_NAME_RE.search(item["title"]) and not bd_by_publisher) or
                                (feed in mm_feeds and not MM_NAME_RE.search(item["title"])))
                kind = classify_incident(item["title"]) if place_ok else ""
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
    reading_since = time.time()
    # New items wait in a queue until their article is read, so every card is made from the full news.
    # A run reads as many as it can in READ_TIME_LIMIT; the rest wait for the next run (oldest first).
    pending = store.get("pending", [])
    queued = {p["_lid"] for p in pending}
    for item in new:
        lid = link_id(item["_k"])
        seen[lid] = today
        if lid not in queued:
            queued.add(lid)
            pending.append(queue_item(item, lid, now))
    waiting = []
    for item in pending:
        # A report of a story that already has a card joins it; no need to read it.
        t = item["title"].lower()
        toks = distinct_tokens(item["title"])
        card = None
        for c in fresh + store["incidents"][:400]:
            if c.get("title", "").lower() == t or (not different_places(item["title"], c.get("title", ""))
                                                   and same_story(toks, distinct_tokens(c.get("title", "")))):
                card = c
                break
        if card is not None:
            add_link(card, item["link"], item.get("publisher", ""))
            continue
        # Full text: the feed's own body first (no extra request), then the article page.
        text, desc, read, note = "", "", "headline", ""
        if len(item.get("body", "")) > 200:
            text, read = item["body"], "feed"
        elif reads < MAX_ARTICLE_READS and time.time() - reading_since < READ_TIME_LIMIT:
            reads += 1
            item["tries"] = item.get("tries", 0) + 1
            art = fetch_article(item["link"])
            if art["url"]:
                item["link"] = art["url"]  # the publisher's own link, so a second try does not ask Google again
            if art["ok"]:
                text, desc, read = art["text"], art["desc"], "article"
            else:
                note = art["reason"]
                item["note"] = note
        if not text and not give_up(item, now, is_backfill):
            waiting.append(item)
            continue
        if not text:
            note = "full article could not be read: " + (item.get("note") or "not tried")
        rec = new_card(item, now, run_time)
        if text:
            apply_article(rec, text, desc)
        rec["read"] = read
        rec["details"] = DETAILS_VERSION
        if note:
            rec["read_note"] = note
        if is_backfill:
            rec["backfill"] = True
        fresh.append(rec)
    store["pending"] = waiting
    if waiting:
        print(f"  waiting for their article: {len(waiting)} (read in the next run)")

    fresh_keys = {(c["source"], c["title"]) for c in fresh}
    # Merge again with the new cards in, so a new report of a known story joins its card in this run.
    store["incidents"] = collapse(fresh + store["incidents"])
    fill_bangladesh(store["incidents"])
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
