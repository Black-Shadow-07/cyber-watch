"""One collection run: read every feed, sort headlines, update cards, save."""

import datetime as dt
import email.utils
import json
import os
from pathlib import Path
import time
import re
import sys

from .places import BD_NAME_RE, MM_NAME_RE
from .sources import month_windows, publisher_of
from .sources import (ADVISORY_FEEDS, ADVISORY_QUERIES, BD_QUERIES, FEEDS, GN_QUERIES, MIL_QUERIES, MM_QUERIES,
                      bangladeshi_publisher, fetch, gn_url, normal_date, parse_items, tidy_title)
from .classify import CYBER_WORD_RE, VIOLENCE_RE, WARN_RE, advisory_issuer, classify_incident, is_name_only, not_cyber
from .extract import extract_fields
from . import ai, attacks, card_edits, events, standard
from .article import fetch_article
from .reading import article_fields, full_fields
from .newstype import attack_day, read_day
from .merge import (add_link, card_ids, card_links, collapse, different_places, distinct_tokens, link_id, places_in,
                    publisher_key, same_story, set_sources)
from .dates import publish_date
from .store import (KEEP_SEEN_DAYS, archive_files, archive_old, known_ids, load_json, load_seen, load_store, save_store,
                    window_days, write_archive_index, write_json)


# Full articles read per run. A new card that is not read keeps its headline-based fields.
# Local backup of the full article text. It is written only to local_data/ (git-ignored), never to
# incidents.json, which the public site reads. Switch off with "keep_article_text": false in settings.json.
ARTICLE_LOG = Path(__file__).resolve().parents[2] / "local_data" / "article_texts.jsonl"
SETTINGS_FILE = Path(__file__).resolve().parents[2] / "settings.json"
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


WORLD_RE = re.compile(r"\b(?:worldwide|globally|global|around the world)\b", re.I)


def fill_bangladesh(cards):
    """A card with no country, told by a Bangladeshi paper, is a Bangladesh story ("NCTB website hacked"), unless its
    headline names another country or speaks of the whole world. Cards marked so by mistake earlier are put right."""
    for c in cards:
        other = places_in(re.sub(r"(ans|ians|ese|is)s?\b", lambda m: m.group(0)[:-1] if m.group(0).endswith("ns") else m.group(0), c.get("title", ""))) - {"Bangladesh"}
        if (other or WORLD_RE.search(c.get("title", ""))) and not BD_NAME_RE.search(c.get("title", "")):
            if c.get("country") == "Bangladesh" and not c.get("ai"):
                c["country"] = next(iter(other)) if len(other) == 1 else "Multiple countries"
                c.pop("country_likely", None)
            continue
        if not c.get("country") and any(bangladeshi_publisher(name, link)
                                         for link, name in (c.get("source_names") or {}).items()):
            c["country"] = "Bangladesh"
            if c.get("details") and not BD_NAME_RE.search(c.get("title", "")):
                c["country_likely"] = True  # known only from the paper that wrote it


def keep_article_text():
    try:
        return bool(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")).get("keep_article_text", True))
    except Exception:
        return True


def save_article_text(item, rec, text, read, now):
    """Append the full text to the local backup file. Failures are ignored: a backup must never stop a run."""
    if not text or not keep_article_text():
        return
    try:
        ARTICLE_LOG.parent.mkdir(parents=True, exist_ok=True)
        urls = [u for u in {item.get("link", "")} if str(u).startswith("http")]
        line = {"title": rec.get("title", ""), "urls": urls, "read": read, "saved_at": str(now), "text": text}
        with ARTICLE_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"  article backup not saved: {type(e).__name__}")


def outlet(name, link):
    """The news outlet with its web address ("The Copenhagen Post, cphpost.dk"): the ending tells the AI where it is."""
    host = re.sub(r"^https?://(?:www\.)?([^/:?#]+).*$", r"\1", link or "")
    return ", ".join(x for x in (name, host if "." in host and "google." not in host else "") if x)


def ai_fill(rec, text, publisher="", summary=""):
    """Ask the AI for the card's fields and keep how it went. ai_try marks a card to ask again in a later run."""
    written = ai.describe(rec.get("title", ""), text, publisher, summary)
    rec["ai_status"] = ai.last_status  # why the AI step did or did not fill this card
    if written:
        ai.apply(rec, written)
        rec["ai_from"] = "article" if text else "headline"
        rec.pop("ai_try", None)
    elif ai.last_status == "ai off or no key":
        rec["ai_try"] = 1  # the fixed rules write the card now; the AI improves it when it is connected again
    elif ai.last_status.startswith(("stopped", "run limit")):
        rec["ai_try"] = max(1, rec.get("ai_try", 0))  # not asked in this run, so this is not a failed try
    else:
        rec["ai_try"] = rec.get("ai_try", 0) + 1
    return written


# A card whose AI answer failed is asked again in the next runs. Cards from before this rule carry no ai_try.
AI_RETRY_MAX = 4        # tries in all per card
AI_RETRY_PER_RUN = 25


HEAL_HOURS = 48         # cards of the last two days that never reached the standard are brought up to it


def saved_texts(titles):
    """Article texts kept on this computer, by headline."""
    texts = {}
    try:
        with ARTICLE_LOG.open(encoding="utf-8") as f:
            for line in f:
                try:
                    x = json.loads(line)
                except ValueError:
                    continue
                if x.get("title") in titles:
                    texts[x["title"]] = x.get("text", "")
    except OSError:
        pass
    return texts


def heal_recent(cards, now):
    """Recent cards with empty or meaningless fields get the fixed rules now and wait for the AI. Older cards stay as they are."""
    since = (now.astimezone(dt.timezone.utc) - dt.timedelta(hours=HEAL_HOURS)).isoformat()
    todo = [c for c in cards if c.get("details") and not c.get("ai") and not c.get("ai_try") and c.get("impact_src") != "rules"
            and (c.get("found_iso") or "") >= since]
    texts = saved_texts({c.get("title", "") for c in todo})
    for c in todo:
        text, kept = texts.get(c.get("title", ""), ""), c.get("impact", "")
        standard.fill(c, text, c.get("source", ""))
        if not text and c.get("read") == "article" and len(kept.split()) >= 10:
            c["impact"] = kept  # read in full earlier, but its text was not kept: its own line says more than the headline
        c["ai_try"] = 1
    if todo:
        print(f"  brought to the card standard: {len(todo)} recent cards")


def retry_ai(cards):
    """Ask the AI again for recent cards whose first answer failed, from the article text kept on this computer."""
    todo = [c for c in cards if 0 < c.get("ai_try", 0) < AI_RETRY_MAX][:AI_RETRY_PER_RUN]
    if not todo or not ai.config():
        return
    texts = saved_texts({c.get("title", "") for c in todo})
    done = 0
    for c in todo:
        text = texts.get(c.get("title", ""), "")
        if not text and c.get("read") == "article":  # GitHub keeps no article texts: read the page again
            art = fetch_article(c.get("source", ""))
            text = art["text"] if art["ok"] else ""
        done += bool(ai_fill(c, text, outlet(next(iter((c.get("source_names") or {}).values()), ""), c.get("source", ""))))
    print(f"  AI asked again for {len(todo)} cards, filled {done}")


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
    written = ai_fill(rec, text)
    return told_loss or bool(written and written.get("loss"))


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


# A long search returns only the best 100 items, so after a break most news of the days in between was missed.
# Those days are searched one by one, a few searches in each run, until all are done. Slowly: Google refuses
# too many searches at once (HTTP 429). Then the rest waits, so the news of today is never held up.
SEARCHES_PER_RUN = 20
SEARCH_PAUSE = 2.5      # seconds
WAIT_AFTER_REFUSAL = 45  # minutes
LATE_SEARCHES = [(q, kind) for kind, qs in (("GN", GN_QUERIES), ("BD", BD_QUERIES), ("MM", MM_QUERIES), ("ADV", ADVISORY_QUERIES), ("MIL", MIL_QUERIES)) for q in qs]  # new lists go last: days_due counts by position
BREAK_HOURS = 26
KNOWN_GAPS = {"dec-2026": ("2026-12-13", "2026-12-26")}  # days this computer was often off before this rule; searched once


def list_missed_days(store, cutoff, now):
    """Keep store["days_due"] = {day: searches already done}, and return this run's searches as (day, number)."""
    due = store.get("days_due")
    due = dict(due) if isinstance(due, dict) else {}
    today = now.astimezone(dt.timezone.utc).date()

    def add(first, last):
        day = max(first, today - dt.timedelta(days=MAX_CATCH_UP_DAYS))
        while day <= min(last, today):
            due.setdefault(day.isoformat(), 0)
            day += dt.timedelta(days=1)

    if now - cutoff > dt.timedelta(hours=BREAK_HOURS + OVERLAP_HOURS):
        add(cutoff.astimezone(dt.timezone.utc).date(), today)
    listed = store.get("gaps_listed", [])
    for name, (first, last) in KNOWN_GAPS.items():
        if name not in listed and store.get("runs"):
            add(dt.date.fromisoformat(first), dt.date.fromisoformat(last))
            listed = listed + [name]
    store["gaps_listed"] = listed
    store["days_due"] = due
    if (store.get("days_wait") or "") > now.astimezone(dt.timezone.utc).isoformat():
        return []
    todo = [(day, n) for day in sorted(due, reverse=True) for n in range(due[day], len(LATE_SEARCHES))]
    return todo[:SEARCHES_PER_RUN]


def published_at(item):
    try:
        t = email.utils.parsedate_to_datetime(item.get("pub", ""))
    except (TypeError, ValueError, IndexError):
        return None
    return t if t is None or t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def date_late_card(rec, item, now):
    """News more than a day old that was found late counts for the day it was published: it does not show as new
    today and does not ring an alarm."""
    pub = published_at(item)
    if item.get("late") and pub and dt.timedelta(hours=24) < now - pub < dt.timedelta(days=60):
        rec["found_iso"] = pub.astimezone(dt.timezone.utc).isoformat()
        rec["late"] = True


DHAKA = dt.timezone(dt.timedelta(hours=6))


def date_by_page(rec, published, found):
    """The feeds sometimes bring old news with the date of today. The page's own date wins when it is earlier, and news
    more than a day old counts for the day it was published: it is not new today and rings no alarm."""
    rec["published"] = ""       # the page was asked, so it is not asked again
    t, day = read_day(published), publish_date(rec)
    if t is None or t > found + dt.timedelta(hours=1):
        return False
    rec["published"] = t.isoformat()
    if day is not None and t.astimezone(DHAKA).date() >= day.date():
        return False
    rec["date"] = t.astimezone(DHAKA).strftime("%d %b %Y")
    if found - t > dt.timedelta(hours=24):
        rec["found_iso"], rec["late"] = t.astimezone(dt.timezone.utc).isoformat(), True
    return True


RECHECK_DAYS = 3
RECHECK_PER_RUN = 15


def recheck_dates(cards, now):
    """Cards made before the page's own date was read: the newest ones are looked at once more, a few in each run."""
    since = (now.astimezone(dt.timezone.utc) - dt.timedelta(days=RECHECK_DAYS)).isoformat()
    todo = [c for c in cards if "published" not in c and c.get("read") == "article" and not c.get("backfill")
            and (c.get("found_iso") or "") >= since and "news.google.com" not in (c.get("source") or "")]
    todo.sort(key=lambda c: c.get("country") != "Bangladesh")
    changed = 0
    for c in todo[:RECHECK_PER_RUN]:
        art = fetch_article(c.get("source", ""))
        changed += date_by_page(c, art.get("published", ""), dt.datetime.fromisoformat(c["found_iso"]))
        note_attack_day(c, art["text"] if art["ok"] else "")
    if todo:
        print(f"  dates checked on the page: {min(len(todo), RECHECK_PER_RUN)}, corrected: {changed}, left: {max(0, len(todo) - RECHECK_PER_RUN)}")


def note_attack_day(rec, text):
    """The day of the attack, when the article says it plainly and the AI has not given it."""
    day = publish_date(rec)
    found = attack_day(text, day.date()) if text and day and not rec.get("attack_date") else None
    if found:
        rec["attack_date"] = found.strftime("%d %b %Y")


def is_crime_news(title):
    return bool(VIOLENCE_RE.search(title or "") and not CYBER_WORD_RE.search(title or ""))


def all_article_texts(log=None):
    """The article texts kept on this computer, by headline (empty on GitHub)."""
    out = {}
    try:
        with (log or ARTICLE_LOG).open(encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    out[row["title"].lower()] = row["text"]
                except (ValueError, KeyError, AttributeError):
                    continue
    except OSError:
        pass
    return out


def english(text):
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(c < "\u0250" for c in letters) > 0.8 * len(letters)


def is_other_news(title, text=""):
    """News that only shares a word with cyber news. An article in another language cannot be judged by English words."""
    return not_cyber(title, text if text and english(text) else "")


def drop_other_news(store):
    """Cards that came in before the articles were checked: removed from the live cards and from the archive."""
    texts = all_article_texts()

    def wrong(c):
        return is_other_news(c.get("title", ""), texts.get(c.get("title", "").lower(), ""))
    gone = [c for c in store["incidents"] if wrong(c)]
    for c in gone:
        print(f"  not cyber news, removed: {c['title'][:110]}")
    store["incidents"] = [c for c in store["incidents"] if not wrong(c)]
    for f in archive_files():
        cards = load_json(f, {"incidents": []}).get("incidents", [])
        kept = [c for c in cards if not wrong(c)]
        if len(kept) < len(cards):
            write_json(f, {"incidents": kept})
    return gone


# A run counts only when at least this share of the searches and feeds answered. Without internet the next run looks back
# to the last run that counted, so no news of that time is lost, and the site does not call itself live.
ENOUGH_ANSWERS = 0.5
MAX_ERRORS = 3          # a news item that breaks a rule this many times is left out


def answered(stats):
    return sum(not s["error"] for s in stats.values()) >= ENOUGH_ANSWERS * len(stats)


def safely(what, step, *args):
    """An extra step: when it fails the run goes on without it."""
    try:
        return step(*args)
    except Exception as e:
        print(f"  {what} failed: {type(e).__name__}: {e}")
        return None


def main():
    store = load_store()
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=6)))
    today = now.strftime("%Y-%m-%d")
    run_time = now.strftime("%d %b %Y, %H:%M (Dhaka)")
    # Crime news ("hacked to death") that came in before the filter knew these words
    store["incidents"] = [c for c in store["incidents"] if not is_crime_news(c.get("title", ""))]
    was_known = known_ids(store)
    drop_other_news(store)
    for c in store["incidents"]:  # AI texts that ran over the length of the card standard
        if c.get("ai") and len(c.get("impact", "").split()) > ai.MAX_LOSS_WORDS:
            c["impact"] = ai.short_loss(c["impact"])
    seen = load_seen(store, today)
    for lid in was_known:  # a removed card stays known, so the same news does not come back
        seen.setdefault(lid, today)

    window = (os.environ.get("BACKFILL_WINDOW") or "auto").strip()
    late = []      # searches for missed days in this run: (day, number of the search)
    cutoff = None  # items published before this are skipped (only when collecting since the last run)
    # BACKFILL_MONTHS ("2026-01..2026-09") searches each calendar month separately, which finds far more older
    # news than one long window (Google News returns at most about 100 items per search).
    windows = month_windows(os.environ.get("BACKFILL_MONTHS", ""))
    is_backfill = bool(windows) or window_days(window) > 3  # older news is being filled in on purpose
    if not windows and window == "auto":
        window, cutoff = since_last_run(store.get("runs", []), now)
        print(f"collecting news since the last run: search window {window}, from {cutoff:%d %b %H:%M} UTC")
        is_backfill = False
        if not os.environ.get("GITHUB_ACTIONS"):
            late = list_missed_days(store, cutoff, now)
            if store["days_due"]:
                print(f"missed days: {len(store['days_due'])} left to search, newest {max(store['days_due'])}"
                      + ("" if late else " (waiting, Google asked for a pause)"))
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
        feeds += [(gn_url(q, w), "en", "GN " + label_of(q, w)) for q in GN_QUERIES + MIL_QUERIES]
        bd_feeds |= {gn_url(q, w) for q in BD_QUERIES}
        feeds += [(gn_url(q, w), "en", "GN " + label_of(q, w)) for q in BD_QUERIES]
        mm_feeds |= {gn_url(q, w) for q in MM_QUERIES}
        feeds += [(gn_url(q, w), "en", "GN " + label_of(q, w)) for q in MM_QUERIES]
        adv_feeds |= {gn_url(q, w) for q in ADVISORY_QUERIES}
        feeds += [(gn_url(q, w), "en", "ADV " + label_of(q, w)) for q in ADVISORY_QUERIES]
    if not windows[0].startswith("month:"):
        feeds += [(u, "en", "ADV " + u.split("/")[2]) for u in ADVISORY_FEEDS]
    late_feeds = {}  # address: (day, number of the search)
    for day, n in late:
        q, kind = LATE_SEARCHES[n]
        url = gn_url(q, "day:" + day)
        late_feeds[url] = (day, n)
        if kind in ("BD", "MM", "ADV"):
            {"BD": bd_feeds, "MM": mm_feeds, "ADV": adv_feeds}[kind].add(url)
        feeds.append((url, "en", f"{day} {kind} {q}"))
    refused = False
    pause = 1.0 if len(feeds) - len(late) > 80 else 0  # be gentle with Google News during a long backfill
    advisories = store.get("advisories", [])
    adv_seen = {x["id"] for x in advisories}
    # Non-English searches are paused until a translation service is chosen (see the project task list).
    new = []
    stats = {}
    for feed, lang, label in feeds:
        if feed in late_feeds:
            if refused:
                break  # the searches for missed days come last
            time.sleep(SEARCH_PAUSE)
        elif pause:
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
                item["late"] = feed in late_feeds
                if cutoff is not None and not item["late"] and published_before(item, cutoff):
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
                        pub = published_at(item) if item["late"] else None
                        advisories.insert(0, {"id": lid, "date": normal_date(item["pub"], now.strftime("%d %b %Y")),
                                              "found_iso": (pub or now).astimezone(dt.timezone.utc).isoformat(),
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
            if feed in late_feeds and "429" in str(e):
                refused = True
                store["days_wait"] = (now + dt.timedelta(minutes=WAIT_AFTER_REFUSAL)).astimezone(dt.timezone.utc).isoformat()
                print(f"  Google asked for a pause: missed days go on in {WAIT_AFTER_REFUSAL} minutes")
                continue
            print(f"feed failed: {feed[:80]}: {e}", file=sys.stderr)
        if feed in late_feeds:
            day, n = late_feeds[feed]
            store["days_due"][day] = n + 1
            if n + 1 == len(LATE_SEARCHES):
                del store["days_due"][day]
                print(f"  missed day {day} is done")
        else:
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
            pending.append(dict(queue_item(item, lid, now), late=bool(item.get("late"))))
    pending.sort(key=lambda p: bool(p.get("late")))  # today's news is read before the news of missed days
    waiting = []
    online = answered(stats)
    if not online:
        print("  too few searches and feeds answered: no internet? Waiting news stays in the queue")
        waiting, pending = pending, []
    elif not is_backfill:
        safely("bringing cards to the standard", heal_recent, store["incidents"], now)
        safely("asking the AI again", retry_ai, store["incidents"][:1000])
        safely("checking dates", recheck_dates, store["incidents"], now)

    def make_card(item):
        """Turn one waiting item into a card, add it to a card that is there, or let it wait for its article."""
        nonlocal reads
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
            # The first outlet's page could not be read: this outlet may be readable, so its article fills the card.
            if (card.get("details") and card.get("read") == "headline" and card.get("other_reads", 0) < 3 and not is_backfill
                    and reads < MAX_ARTICLE_READS and time.time() - reading_since < READ_TIME_LIMIT):
                reads += 1
                card["other_reads"] = card.get("other_reads", 0) + 1
                art = fetch_article(item["link"])
                item["link"] = art["url"] or item["link"]
                if art["ok"]:
                    apply_article(card, art["text"], art["desc"])
                    if not card.get("ai"):
                        standard.fill(card, art["text"], item["link"])
                    save_article_text(item, card, art["text"], "article", now)
                    card["read"] = "article"
                    card.pop("read_note", None)
            add_link(card, item["link"], item.get("publisher", ""))
            return
        # Full text: the feed's own body first (no extra request), then the article page.
        text, desc, read, note, published = "", "", "headline", "", None
        if len(item.get("body", "")) > 200:
            text, read = item["body"], "feed"
        elif reads < MAX_ARTICLE_READS and time.time() - reading_since < READ_TIME_LIMIT:
            reads += 1
            item["tries"] = item.get("tries", 0) + 1
            art = fetch_article(item["link"])
            if art["url"]:
                item["link"] = art["url"]  # the publisher's own link, so a second try does not ask Google again
            published = art.get("published")
            if art["ok"]:
                text, desc, read = art["text"], art["desc"], "article"
            else:
                note = art["reason"]
                item["note"] = note
                item["desc"] = (art["desc"] or item.get("desc", ""))[:500]
        if item.get("errors", 0) == MAX_ERRORS - 1:   # its text broke a rule twice: the headline alone is the last try
            text, desc, read, item["note"] = "", "", "headline", "its text could not be used"
        elif not text and not give_up(item, now, is_backfill):
            waiting.append(item)
            return
        if not text:
            note = "full article could not be read: " + (item.get("note") or "not tried")
        if is_other_news(item["title"], text) or not text and is_name_only(item["title"]):  # the word is there, the news is not about computers: no card, no alarm
            print(f"  not cyber news: {item['title'][:110]}")
            return
        rec = new_card(item, now, run_time)
        date_late_card(rec, item, now)
        if published is not None and not is_backfill:
            date_by_page(rec, published, now)
        if text:
            apply_article(rec, text, desc)
            save_article_text(item, rec, text, read, now)
            note_attack_day(rec, text)
        elif not is_backfill:  # no readable article: the AI still reads the headline, the outlet and the page summary
            ai_fill(rec, "", outlet(item.get("publisher", ""), item.get("link", "")), item.get("desc", ""))
        if not rec.get("ai"):
            standard.fill(rec, text, item.get("link", ""))  # the same card standard, written by fixed rules
        rec["read"] = read
        rec["details"] = DETAILS_VERSION
        if note:
            rec["read_note"] = note
        if is_backfill:
            rec["backfill"] = True
        fresh.append(rec)
        print(f"  + {rec['title'][:110]}  [{rec.get('country') or 'no country'}, {rec['date']}]")

    for item in pending:
        try:
            make_card(item)
        except Exception as e:   # one odd item must not stop the news of all others
            item["errors"] = item.get("errors", 0) + 1
            print(f"  item failed ({item['errors']} of {MAX_ERRORS}): {item['title'][:90]}: {type(e).__name__}: {e}")
            if item["errors"] < MAX_ERRORS:
                waiting.append(item)
    store["pending"] = waiting
    if waiting:
        print(f"  waiting for their article: {len(waiting)} (read in the next run)")

    fresh_keys = {(c["source"], c["title"]) for c in fresh}
    # Merge again with the new cards in, so a new report of a known story joins its card in this run.
    store["incidents"] = collapse(sorted(fresh + store["incidents"], key=lambda c: c.get("found_iso") or "", reverse=True))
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
    edited = card_edits.apply(store["incidents"])  # last, so nothing in this run writes over a correction made by hand
    print(f"  events with more than one report: {events.mark(store['incidents'])}, cards edited by hand: {edited}")
    print(f"  attacks told by more than one report: {attacks.mark(store['incidents'])}")
    cut = (now - dt.timedelta(days=KEEP_SEEN_DAYS)).strftime("%Y-%m-%d")
    store["seen"] = dict(sorted((k, v) for k, v in seen.items() if v >= cut))
    if online:
        store["last_run"] = run_time
        store["runs"] = (store.get("runs", []) + [now.astimezone(dt.timezone.utc).isoformat()])[-200:]
        store["last_new_count"] = len(fresh)
    store["feed_stats"] = stats
    adv_cut = now.astimezone(dt.timezone.utc) - dt.timedelta(days=365)  # warnings are kept for a year
    store["advisories"] = [a for a in advisories if (publish_date(a) or adv_cut) >= adv_cut][:1500]
    save_store(store)
    failed = sum(1 for v in stats.values() if v.get("error"))
    print(f"  feeds read: {len(stats)}, failed: {failed}")
    print(f"new incidents added: {len(fresh)}, total incidents: {len(store['incidents'])}, advisories stored: {len(store['advisories'])}")
