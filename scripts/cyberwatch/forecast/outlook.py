"""What may happen next: for the next 7, 15 and 30 days, how many attacks of each kind and against each kind
of target to expect, and which are rising or falling. The reports of one attack are counted as one event (events.py).

Only reports from START on are used. The collector began watching the whole world on 8 Dec 2026; older days were
filled in afterwards and hold only a small part of the news, so their counts cannot be compared with later days."""
import json
import math
import os
import re
import sqlite3
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from .. import events
from . import categories as cat
from .data import DATE_FMT, REPEAT_DAYS, military_body

START = date(2026, 12, 9)      # first full day of worldwide collection
WINDOWS = (7, 15, 30)
MIN_DAYS = 7                   # fewer complete days than this: no forecast
TEST_ORIGINS = 14              # past dates needed before accuracy is stated
LIST_DAYS = 30
COUNTRY = {"US": "United States", "USA": "United States", "UK": "United Kingdom", "UAE": "United Arab Emirates"}


def _rows(source):
    """(id, date, title, target, attacker, group, country, impact, link) of every card: from the local database
    (read-only connection), or from data/incidents.json, which is what the public site has."""
    if str(source).endswith(".json"):
        cards = json.loads(Path(source).read_text(encoding="utf-8"))["incidents"]
        return [(n, c.get("date"), c.get("title"), c.get("target"), c.get("attacker"), c.get("group"), c.get("country"),
                 c.get("impact"), (c.get("sources") or [c.get("source")])[0]) for n, c in enumerate(cards)]
    con = sqlite3.connect(Path(source).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        return con.execute("select id, date, title, target, attacker, grp, country, impact, main_link "
                           "from incidents").fetchall()
    finally:
        con.close()


def load(source, today):
    """Reports from START to today, a repeated title counted once."""
    rows, items = _rows(source), []
    for iid, d, title, target, attacker, grp, country, impact, link in rows:
        try:
            day = datetime.strptime((d or "").strip(), DATE_FMT).date()
        except ValueError:
            continue
        if START <= day <= today:
            items.append((day, str(iid), title or "", target or "", attacker or "", grp or "", country or "",
                          impact or "", link or ""))
    items.sort()
    last, out = {}, []
    for day, _, title, target, attacker, grp, country, impact, link in items:
        norm = re.sub(r"\W+", " ", title.lower()).strip()
        prev, last[norm] = last.get(norm), day
        if prev is not None and (day - prev).days <= REPEAT_DAYS:
            continue
        country = "" if "confirm" in country.lower() else COUNTRY.get(country.strip(), country.strip())
        body = military_body(title, attacker, grp) or {}
        out.append({"day": day, "title": title, "target": target, "attacker": attacker or grp, "country": country,
                    "link": link, "type": cat.attack_type(title, impact),
                    "sector": cat.sector(title, target, attacker, grp),
                    "agency": body.get("name", ""), "role": body.get("role", ""), "home": body.get("home", "")})
    # The reports of one attack get the same event number.
    cards = [{"date": i["day"].strftime(DATE_FMT), "title": i["title"], "target": i["target"], "country": i["country"]}
             for i in out]
    for n, g in enumerate(events.group(cards, today), 1):
        for k in g:
            out[k]["event"] = n
    return out


def once(items):
    """Every attack once, on the day of its first report. What the first report did not say (kind, target, country) is
    taken from the other reports of the same event."""
    same, out = defaultdict(list), []
    for i in items:
        if i.get("event"):
            same[i["event"]].append(i)
        else:
            out.append({**i, "bd": _bangladesh(i)})
    unknown = {cat.UNKNOWN_TYPE, cat.UNKNOWN_SECTOR, "", "Multiple countries"}
    for g in same.values():
        g.sort(key=lambda i: i["day"])
        first = dict(g[0])
        for field in ("type", "sector", "country"):
            told = Counter(i[field] for i in g if i[field] not in unknown)
            if told:
                first[field] = told.most_common(1)[0][0]
        out.append({**first, "bd": first["country"] == "Bangladesh" or sum(map(_bangladesh, g)) * 2 > len(g)})
    return sorted(out, key=lambda i: i["day"])


def _bangladesh(i):
    return i["country"] == "Bangladesh" or "bangladesh" in i["title"].lower()


def _series(items, days):
    c = Counter(i["day"] for i in items)
    return [c[d] for d in days]


def _var(y):
    m = sum(y) / len(y)
    return sum((v - m) ** 2 for v in y) / (len(y) - 1) if len(y) > 1 else m


def _carry_over(y):
    """How much a busy day carries over to the next one (lag-1 correlation), kept between 0.3 and 0.7."""
    m = sum(y) / len(y)
    den = sum((v - m) ** 2 for v in y)
    r = sum((a - m) * (b - m) for a, b in zip(y, y[1:])) / den if den else 0
    return min(0.7, max(0.3, r))


def _base(n, h):
    return min(n, 7 if h <= 7 else 14)


def expect(y, h, rho):
    """Recent daily average carried over h days. The 80% range covers day-to-day swings and the uncertainty of the
    average itself."""
    tail = y[-_base(len(y), h):]
    m = len(tail)
    rate = sum(tail) / m
    var = max(_var(tail), rate, 1 / m) * (1 + rho) / (1 - rho)
    sd = math.sqrt(h * var + h * h * var / m)
    return {"point": round(rate * h, 1), "lo": max(0, round(rate * h - 1.2816 * sd)),
            "hi": math.ceil(rate * h + 1.2816 * sd)}


def direction(y, total, h):
    """Compare the share of all reports in the latest days with the same number of days before. Shares are used so
    that a day when the collector simply found more news does not look like a rise."""
    k = min(h, len(y) // 2)
    now, before = sum(y[-k:]), sum(y[-2 * k:-k])
    n1, n0 = sum(total[-k:]) or 1, sum(total[-2 * k:-k]) or 1
    s1, s0 = now / n1, before / n0
    out = {"now": now, "before": before, "share_now": round(s1, 4), "share_before": round(s0, 4), "compare_days": k}
    if now + before < 12:
        return {**out, "trend": "few"}
    p = (now + before) / (n1 + n0)
    # One event is often reported many times, so the usual error is doubled in variance.
    if p >= 1:                                           # every report is of this one kind: no change to measure
        return {**out, "trend": "steady"}
    z = (s1 - s0) / math.sqrt(2 * p * (1 - p) * (1 / n1 + 1 / n0))
    big = s1 > 1.2 * s0 or s1 < s0 / 1.2
    return {**out, "trend": "rising" if z > 1.96 and big else "falling" if z < -1.96 and big else "steady"}


def _group(items, days, total, h, rho, key, names=None):
    by = defaultdict(list)
    for i in items:
        by[key(i)].append(i)
    out = []
    for name in (names or by):
        y = _series(by.get(name, []), days)
        out.append({"name": name, **expect(y, h, rho), **direction(y, total, h)})
    return sorted(out, key=lambda r: -r["point"])


def test_past(y, h):
    """Stand on each earlier day, forecast h days, compare with what really happened."""
    pairs = [(sum(y[:c][-_base(c, h):]) / _base(c, h) * h, sum(y[c:c + h])) for c in range(MIN_DAYS, len(y) - h + 1)]
    ready = START + timedelta(days=MIN_DAYS + h + TEST_ORIGINS - 1)
    if len(pairs) < TEST_ORIGINS:
        return {"tested": len(pairs), "needed": TEST_ORIGINS, "ready_on": ready.isoformat()}
    close = sum(1 for p, a in pairs if max(p, a) <= 1.5 * max(1, min(p, a))) / len(pairs)
    return {"tested": len(pairs), "needed": TEST_ORIGINS, "close": round(close, 3),
            "average_miss": round(sum(abs(p - a) for p, a in pairs) / len(pairs), 1)}


def _confidence(h, n, test):
    if "close" in test:
        return "Good" if test["close"] >= 0.8 else "Fair" if test["close"] >= 0.6 else "Low"
    return "Early estimate" if h <= 7 and n >= 14 else "Low"


def _window(items, days, h):
    total = _series(items, days)
    rho = _carry_over(total)
    test = test_past(total, h)
    known = [i for i in items if i["type"] != cat.UNKNOWN_TYPE and i["sector"] != cat.UNKNOWN_SECTOR]
    combos = _group(known, days, total, h, rho, lambda i: (i["type"], i["sector"]))
    countries = _group([i for i in items if i["country"]], days, total, h, rho, lambda i: i["country"])
    bd = [i for i in items if i["bd"]]
    bd_y = _series(bd, days)
    return {
        "days": h, "confidence": _confidence(h, len(days), test), "test": test,
        "total": expect(total, h, rho), "daily_rate": round(sum(total[-_base(len(total), h):]) / _base(len(total), h), 1),
        "types": _group(items, days, total, h, rho, lambda i: i["type"],
                        [n for n, _ in cat.TYPES] + [cat.UNKNOWN_TYPE]),
        "sectors": _group(items, days, total, h, rho, lambda i: i["sector"],
                          [cat.MILITARY] + [n for n, _ in cat.SECTORS] + [cat.UNKNOWN_SECTOR]),
        "combos": [{**c, "type": c["name"][0], "sector": c["name"][1]} for c in combos if c["point"] >= 0.5],
        "countries": countries[:10],
        "bangladesh": {**expect(bd_y, h, rho), **direction(bd_y, total, h),
                       "types": [r for r in _group(bd, days, total, h, rho, lambda i: i["type"]) if r["point"] > 0],
                       "sectors": [r for r in _group(bd, days, total, h, rho, lambda i: i["sector"]) if r["point"] > 0]},
    }


def build(db_path, now):
    today = now.date()
    items = load(db_path, today)
    n = max(0, (today - START).days)                     # complete days only; today is not finished
    days = [START + timedelta(days=i) for i in range(n)]
    reports = sum(i["day"] < today for i in items)
    past = [i for i in once(items) if i["day"] < today]
    while days and not any(i["day"] == days[-1] for i in past):
        days.pop()                                       # the collector was off: do not read missing days as zero
    out = {"method": "outlook_1", "made_at": now.isoformat(timespec="seconds"), "start": START.isoformat(),
           "complete_days": len(days), "to": days[-1].isoformat() if days else None, "reports": reports, "events": len(past)}
    if len(days) < MIN_DAYS:
        return {**out, "windows": {}, "daily": [], "items": []}
    total = _series(past, days)
    bd = _series([i for i in past if i["bd"]], days)
    since = today - timedelta(days=LIST_DAYS)
    out["daily"] = [{"day": d.isoformat(), "n": t, "bd": b} for d, t, b in zip(days, total, bd)]
    out["windows"] = {str(h): _window(past, days, h) for h in WINDOWS}
    out["items"] = [{**i, "day": i["day"].isoformat()} for i in reversed(items) if i["day"] >= since]
    return out


def write(db_path, out_path, now):
    result = build(db_path, now)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Two runs can overlap (collector and a run by hand), and Windows refuses to replace a file that is open:
    # each run writes its own temporary file and tries again for a few seconds.
    tmp = out_path.with_name(f"{out_path.stem}-{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        for attempt in range(20):
            try:
                tmp.replace(out_path)
                break
            except PermissionError:
                if attempt == 19:
                    raise
                time.sleep(0.25)
    finally:
        tmp.unlink(missing_ok=True)
    return result
