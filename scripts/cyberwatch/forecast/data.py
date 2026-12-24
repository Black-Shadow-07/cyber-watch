"""Read incidents from the local SQLite database (read-only) and turn them into daily counts."""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime
from pathlib import Path

try:
    import pandas as pd   # only for the older backtest tools; the forecast itself does not need it
except ImportError:
    pd = None

# Severe = a cyber attack where a named military, air-force, army, navy or intelligence/secret agency is
# in the title or is the attacker. The target field is not used: it is filled automatically and often
# picks up a wrong name (for example "Warren Air Force" on a story about Wyoming state servers).
# Edit these lists to change what counts as severe.
AGENCY_TERMS = ["air force", "airforce", "army", "navy", "naval forces", "armed forces", "pentagon",
                "military intelligence", "military agency", "military base", "defence ministry", "defense ministry",
                "ministry of defence", "ministry of defense", "military forces", "military hospital",
                "intelligence agency", "intelligence service", "secret service", "spy agency", "espionage agency",
                "cia", "mi6", "mi5", "gchq", "mossad", "fsb", "gru", "isi", "dgfi", "nsa", "nsi"]
SEVERE_WORDS = [re.compile(r"\b" + re.escape(w) + r"\b", re.I) for w in AGENCY_TERMS]
DATE_FMT = "%d %b %Y"


# Phrases that contain an agency word but do not mean the agency.
NOT_AGENCY = re.compile(
    r"\bsalvation army\b|\barmy of\b|\b(?:crypto|cyber|electronic|bot|troll) army\b"
    r"|\b(?:ex|former)[- ](?:\w+ )?(?:army|navy|air force|cia|nsa|pentagon|mi5|mi6)\b", re.I)
# The title must describe an attack, breach, leak or outage.
ATTACK = re.compile(
    r"hack|breach|cyber[- ]?attack|cyber[- ]?espionage|espionage|malware|ransomware|spyware|phish|leak|stolen"
    r"|steal|compromis|expos|intrusion|infiltrat|wiped|\bddos\b|outage|offline", re.I)
# Titles about products, plans, courts or ordinary crime, not about an attack that happened.
NOT_ATTACK = re.compile(
    r"\bdeploys\b|\bpays \$|\bai (?:cyber )?agents?\b|\bai tools\b|\bto counter\b|\bzero-trust\b|\bpigeons?\b"
    r"|\bmay not be\b|\blawsuit\b|\bclass action\b|\bsentenced\b|\bprison\b|\brecruits\b|\bto death\b"
    r"|\bwent to court\b|\blied about\b|\bwe need an?\b", re.I)
REPEAT_DAYS = 7  # the same title within this many days is one incident


def severe_term(title, attacker="", grp=""):
    """The agency name that makes this incident severe, or None."""
    title = title or ""
    if not ATTACK.search(title) or NOT_ATTACK.search(title):
        return None
    blob = NOT_AGENCY.sub(" ", " | ".join([title, attacker or "", grp or ""]))
    for rx in SEVERE_WORDS:
        m = rx.search(blob)
        if m:
            return m.group(0)
    return None


def severe_terms(rows):
    """rows: (key, day, title, attacker, grp). Returns {key: agency name} for severe incidents,
    counting a repeated title only once. The forecast and the page both use this."""
    out, last = {}, {}
    for key, day, title, attacker, grp in sorted(rows, key=lambda r: (r[1], str(r[0]))):
        term = severe_term(title, attacker, grp)
        if term is None:
            continue
        norm = re.sub(r"\W+", " ", title.lower()).strip()
        prev = last.get(norm)
        last[norm] = day
        if prev is not None and (day - prev).days <= REPEAT_DAYS:
            continue
        out[key] = term
    return out


def load_incidents(db_path: Path) -> pd.DataFrame:
    """One row per incident: date (event date shown on the card), severe flag. Read-only connection."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"  # file:///C:/... on Windows, file:///tmp/... here
    con = sqlite3.connect(uri, uri=True)
    try:
        rows = con.execute("select id, date, title, attacker, grp from incidents").fetchall()
    finally:
        con.close()
    parsed = []
    for iid, d, title, attacker, grp in rows:
        try:
            day = datetime.strptime((d or "").strip(), DATE_FMT).date()
        except ValueError:
            continue  # rows without a readable date are left out and counted in the report
        parsed.append((iid, day, title, attacker, grp))
    severe = severe_terms(parsed)
    return pd.DataFrame([{"id": r[0], "date": pd.Timestamp(r[1]), "severe": r[0] in severe} for r in parsed])


def daily_counts(df: pd.DataFrame) -> pd.DataFrame:
    """Calendar-day series (no gaps): total incidents and severe incidents per day."""
    if df.empty:
        return pd.DataFrame(columns=["total", "severe"])
    g = df.groupby("date").agg(total=("id", "count"), severe=("severe", "sum"))
    idx = pd.date_range(g.index.min(), g.index.max(), freq="D")
    return g.reindex(idx, fill_value=0).astype(int)
