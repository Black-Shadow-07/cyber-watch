"""Search logic: reads a free-text question, works out the filters, and searches search.db.

How a question is read (in this order):
1. Email addresses and phone numbers are taken out first.
2. Dates are found: 2026-12-10, 10/12/2026, 10 Dec 2026, Dec 10 2026, ১০ ডিসেম্বর ২০২৬, "১০ তারিখে", month names, years.
3. Country names are found (English or Bangla, with Bangla case endings).
4. Topic words are found (bank, military, attack, ransomware, ...), including synonyms.
5. Whatever is left (not a stop word) becomes a plain search term.

Matching rule: every filter and every topic must match (AND). Synonyms inside one topic are OR.
If nothing matches, the search drops the weakest conditions and says so. It never hides that.
"""
from __future__ import annotations

import os
import re
import sqlite3
from calendar import monthrange

from synonyms import COUNTRIES, CONCEPTS, MONTHS_BN, MONTHS_EN, STOPWORDS
from build_index import norm

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "search.db")

BN_CASE_ENDINGS = ("ের", "েরও", "ে", "ায়", "ার", "য়", "র", "কে", "তে", "দের", "গুলো", "গুলোর", "টি", "টির", "টা", "টার")


def _is_bangla(text: str) -> bool:
    return any("ঀ" <= ch <= "৿" for ch in text)


def _alias_in_text(alias: str, text: str) -> bool:
    """Does one alias appear in the text? English: whole word. Bangla: substring (case endings allowed)."""
    if _is_bangla(alias):
        return alias in text
    return re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", text) is not None


def _token_matches(token: str, alias: str) -> bool:
    if token == alias:
        return True
    if _is_bangla(alias) and len(alias) >= 3 and token.startswith(alias):
        return any(token == alias + end for end in BN_CASE_ENDINGS) or token.startswith(alias)
    return False


def _find_phrases(text: str, phrases: list[str]) -> list[str]:
    return [p for p in sorted(phrases, key=len, reverse=True) if " " in p and p in text]


# ---------- reading the question ----------

def parse_query(raw: str) -> dict:
    text = norm(raw)
    explain: list[str] = []
    filters: dict = {"country": None, "date_from": None, "date_to": None, "day": None,
                     "emails": [], "phones": []}
    concepts: list[tuple[str, list[str]]] = []
    free_terms: list[str] = []

    # 1. Emails and phones
    filters["emails"] = re.findall(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", text)
    text = re.sub(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", " ", text)
    phones = re.findall(r"(?:\+?880|0)1[3-9]\d{8}|\+\d{8,15}", text.replace(" ", "").replace("-", ""))
    filters["phones"] = [re.sub(r"\D", "", p) for p in phones]
    if phones:
        text = re.sub(r"\+?\d[\d\s-]{8,}\d", " ", text)
    if filters["emails"]:
        explain.append("Searching email: " + ", ".join(filters["emails"]))
    if filters["phones"]:
        explain.append("Searching phone number: " + ", ".join(filters["phones"]))

    # 2. Dates
    def month_num(word: str) -> int | None:
        return MONTHS_EN.get(word) or MONTHS_BN.get(word)

    def set_full(y: int, m: int, d: int) -> None:
        iso = f"{y:04d}-{m:02d}-{d:02d}"
        filters["date_from"] = filters["date_to"] = iso
        explain.append(f"Date: {iso}")

    found_date = False
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text):
        set_full(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        text = text.replace(m.group(0), " ", 1)
        found_date = True
        break
    if not found_date:
        for m in re.finditer(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})\b", text):
            set_full(int(m.group(3)), int(m.group(2)), int(m.group(1)))  # dd/mm/yyyy
            text = text.replace(m.group(0), " ", 1)
            found_date = True
            break
    if not found_date:
        for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]+|[ঀ-৿]+)\.?,?\s*(\d{4})?\b", text):
            mon = month_num(m.group(2))
            if mon:
                year = int(m.group(3)) if m.group(3) else None
                _set_day_month(filters, explain, year, mon, int(m.group(1)))
                text = text.replace(m.group(0), " ", 1)
                found_date = True
                break
    if not found_date:
        for m in re.finditer(r"\b([a-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", text):
            mon = month_num(m.group(1))
            if mon:
                _set_day_month(filters, explain, int(m.group(3)), mon, int(m.group(2)))
                text = text.replace(m.group(0), " ", 1)
                found_date = True
                break
    if not found_date:
        m = re.search(r"(\d{1,2})\s*(?:তারিখে|তারিখ|th)\b", text)
        if m:
            filters["day"] = int(m.group(1))
            explain.append(f"Day {filters['day']} of every month")
            text = text.replace(m.group(0), " ", 1)
    if not found_date:
        # "December 2026" or "ডিসেম্বর ২০২৬": the whole month of that year
        for m in re.finditer(r"\b([a-z]+|[ঀ-৿]+)\s+(19\d{2}|20\d{2})\b", text):
            mon = month_num(m.group(1))
            if mon:
                year = int(m.group(2))
                last = monthrange(year, mon)[1]
                filters["date_from"] = f"{year:04d}-{mon:02d}-01"
                filters["date_to"] = f"{year:04d}-{mon:02d}-{last:02d}"
                explain.append(f"Month: {m.group(1)} {year}")
                text = text.replace(m.group(0), " ", 1)
                found_date = True
                break
    if not found_date:
        y = re.search(r"\b(19\d{2}|20\d{2})\b", text)
        if y:
            filters["date_from"] = f"{y.group(1)}-01-01"
            filters["date_to"] = f"{y.group(1)}-12-31"
            explain.append(f"Year: {y.group(1)}")
            text = text.replace(y.group(0), " ", 1)
    if not found_date and not filters["date_from"]:
        for word in re.findall(r"[a-z]+|[ঀ-৿]+", text):
            mon = month_num(word)
            if mon:
                filters["month"] = mon
                explain.append(f"Month: {word} (all years)")
                text = re.sub(r"\b" + re.escape(word) + r"\b", " ", text, count=1)
                break

    # 3. Country (multi-word aliases first, then single words)
    country_hit = None
    for canon, aliases in COUNTRIES.items():
        multi = _find_phrases(text, aliases)
        if multi:
            country_hit = canon
            for p in multi:
                text = text.replace(p, " ")
            break
    if country_hit is None:
        tokens = re.split(r"[\s,;:!?()\[\]\"'“”‘’।?]+", text)
        for canon, aliases in COUNTRIES.items():
            single = [a for a in aliases if " " not in a]
            for tok in tokens:
                if tok and any(_token_matches(tok, a) for a in single):
                    country_hit = canon
                    text = re.sub(r"(?<!\S)" + re.escape(tok) + r"(?!\S)", " ", text, count=1)
                    break
            if country_hit:
                break
    if country_hit:
        filters["country"] = country_hit
        explain.append(f"Country: {country_hit}")

    # 4. Topics (multi-word first, then single words)
    for name, aliases in CONCEPTS.items():
        multi = _find_phrases(text, aliases)
        if multi:
            concepts.append((name, aliases))
            for p in multi:
                text = text.replace(p, " ")
    tokens = [t for t in re.split(r"[\s,;:!?()\[\]\"'“”‘’।?]+", text) if t]
    for tok in tokens:
        if tok in STOPWORDS or len(tok) <= 1:
            continue
        hit = None
        for name, aliases in CONCEPTS.items():
            if any(_token_matches(tok, a) or tok == a for a in aliases if " " not in a):
                hit = name
                break
        if hit:
            if all(hit != c[0] for c in concepts):
                concepts.append((hit, CONCEPTS[hit]))
        else:
            free_terms.append(tok)

    for name, _ in concepts:
        explain.append(f"Topic: {name}")
    if free_terms:
        explain.append("Searching for: " + ", ".join(free_terms))

    return {"filters": filters, "concepts": concepts, "free_terms": free_terms, "explain": explain}


def _set_day_month(filters: dict, explain: list, year: int | None, mon: int, day: int) -> None:
    if year is None:
        filters["day"] = day
        filters["month"] = mon
        explain.append(f"Day {day} of month {mon}, every year")
        return
    iso = f"{year:04d}-{mon:02d}-{day:02d}"
    filters["date_from"] = filters["date_to"] = iso
    explain.append(f"Date: {iso}")


# ---------- searching ----------

def _connect() -> sqlite3.Connection:
    if not os.path.exists(DB_PATH):
        raise FileNotFoundError("search.db is missing. Run build_index.py first.")
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def _candidates(con: sqlite3.Connection, f: dict) -> list[sqlite3.Row]:
    sql = "SELECT * FROM incidents WHERE 1=1"
    args: list = []
    if f.get("date_from"):
        sql += " AND date_iso >= ?"
        args.append(f["date_from"])
    if f.get("date_to"):
        sql += " AND date_iso <= ?"
        args.append(f["date_to"])
    sql += " ORDER BY date_iso DESC, id"
    rows = con.execute(sql, args).fetchall()
    out = []
    for r in rows:
        d = r["date_iso"] or ""
        if f.get("month") and (len(d) < 7 or int(d[5:7]) != f["month"]):
            continue
        if f.get("day") and (len(d) < 10 or int(d[8:10]) != f["day"]):
            continue
        out.append(r)
    return out


def _row_matches(row: sqlite3.Row, f: dict, concepts: list, free_terms: list) -> bool:
    text = row["search_text"]
    if f.get("country"):
        aliases = COUNTRIES.get(f["country"], [f["country"].lower()])
        if norm(row["country"]) != f["country"].lower() and not any(_alias_in_text(a, text) for a in aliases):
            return False
    for mail in f.get("emails", []):
        if mail not in text:
            return False
    for phone in f.get("phones", []):
        if phone not in re.sub(r"\D", "", text):
            return False
    for _, aliases in concepts:
        if not any(_alias_in_text(a, text) for a in aliases):
            return False
    for term in free_terms:
        if not _alias_in_text(term, text):
            return False
    return True


def search(question: str, limit: int = 50, offset: int = 0, extra: dict | None = None) -> dict:
    """extra (from the page's filter panel): country, date_from, date_to, topics (list of topic names)."""
    parsed = parse_query(question)
    f = parsed["filters"]
    concepts = list(parsed["concepts"])
    free_terms = list(parsed["free_terms"])
    if extra:
        if extra.get("country"):
            f["country"] = extra["country"]
            parsed["explain"].append(f"Country (filter): {extra['country']}")
        if extra.get("date_from"):
            f["date_from"] = extra["date_from"]
            parsed["explain"].append(f"From: {extra['date_from']}")
        if extra.get("date_to"):
            f["date_to"] = extra["date_to"]
            parsed["explain"].append(f"To: {extra['date_to']}")
        for topic in extra.get("topics", []):
            if topic in CONCEPTS and all(topic != c[0] for c in concepts):
                concepts.append((topic, CONCEPTS[topic]))
                parsed["explain"].append(f"Topic (filter): {topic}")
    relaxed_note = ""

    con = _connect()
    try:
        has_any_condition = bool(f.get("country") or f.get("date_from") or f.get("day") or f.get("month")
                                 or f.get("emails") or f.get("phones") or concepts or free_terms)
        if not has_any_condition:
            rows = _candidates(con, f)
            return _pack(question, parsed, rows, "", "", limit, offset)

        for attempt in range(len(concepts) + len(free_terms) + 1):
            pool = _candidates(con, f)
            rows = [r for r in pool if _row_matches(r, f, concepts, free_terms)]
            if rows or (not concepts and not free_terms):
                break
            # Nothing matched: drop the weakest condition (free terms first, then topics) and say so.
            if free_terms:
                dropped = free_terms.pop()
                relaxed_note = f"No exact match, so the word '{dropped}' was dropped."
            elif concepts:
                dropped = concepts.pop()[0]
                relaxed_note = f"No exact match, so the topic '{dropped}' was dropped."
            else:
                break
        missing_note = ""
        if not rows and f.get("emails"):
            missing_note = ("This database has no such email address. Emails are not collected separately, "
                            "so they can only be found when they appear in a title or source.")
        elif not rows and f.get("phones"):
            missing_note = ("This database has no such phone number. Phone numbers are not collected separately.")
        elif not rows and f.get("country"):
            missing_note = f"No matching records for {f['country']} in the database."
        return _pack(question, parsed, rows, relaxed_note, missing_note, limit, offset)
    finally:
        con.close()


def _pack(question: str, parsed: dict, rows: list, relaxed: str, missing: str,
          limit: int = 50, offset: int = 0) -> dict:
    total = len(rows)  # the real number of matches, not just the page
    results = []
    for r in rows[offset:offset + limit]:
        results.append({
            "id": r["id"],
            "date": r["date_iso"],
            "date_text": r["date_text"],
            "title": r["title"],
            "country": r["country"],
            "attacker": r["attacker"],
            "target": r["target"],
            "impact": r["impact"],
            "status": r["status"],
            "source_url": r["source_url"],
            "sources": r["sources"],
        })
    explain = list(parsed["explain"])
    if relaxed:
        explain.append(relaxed)
    if missing:
        explain.append(missing)
    return {"question": question, "understood": explain, "total": total,
            "offset": offset, "limit": limit, "results": results}


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(search(" ".join(sys.argv[1:])), ensure_ascii=False, indent=2)[:4000])
