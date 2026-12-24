"""Read incidents from the local SQLite database (read-only) and turn them into daily counts."""
import re
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

# Severe = a named military, air-force, army, navy or intelligence/secret agency is the target or actor.
# Generic words ("military", "defence", "intelligence") are not enough, because they match ordinary cyber news.
# Edit these lists to change what counts as severe; the backtest report lists every match.
AGENCY_TERMS = ["air force", "airforce", "army", "navy", "naval forces", "armed forces", "pentagon",
                "military intelligence", "military agency", "military base", "defence ministry", "defense ministry",
                "ministry of defence", "ministry of defense", "military forces", "military hospital",
                "intelligence agency", "intelligence service", "secret service", "spy agency", "espionage agency",
                "cia", "mi6", "mi5", "gchq", "mossad", "fsb", "gru", "isi", "dgfi", "nsa", "nsi"]
SEVERE_WORDS = [re.compile(r"\b" + re.escape(w) + r"\b", re.I) for w in AGENCY_TERMS]
DATE_FMT = "%d %b %Y"


def is_severe(*texts: str) -> bool:
    blob = " ".join(t or "" for t in texts)
    return any(rx.search(blob) for rx in SEVERE_WORDS)


def load_incidents(db_path: Path) -> pd.DataFrame:
    """One row per incident: date (event date shown on the card), severe flag. Read-only connection."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"  # file:///C:/... on Windows, file:///tmp/... here
    con = sqlite3.connect(uri, uri=True)
    try:
        rows = con.execute("select id, date, title, target, attacker, grp from incidents").fetchall()
    finally:
        con.close()
    out = []
    for iid, d, title, target, attacker, grp in rows:
        try:
            day = datetime.strptime((d or "").strip(), DATE_FMT).date()
        except ValueError:
            continue  # rows without a readable date are left out and counted in the report
        out.append({"id": iid, "date": pd.Timestamp(day), "severe": is_severe(title, target, attacker, grp)})
    return pd.DataFrame(out)


def daily_counts(df: pd.DataFrame) -> pd.DataFrame:
    """Calendar-day series (no gaps): total incidents and severe incidents per day."""
    if df.empty:
        return pd.DataFrame(columns=["total", "severe"])
    g = df.groupby("date").agg(total=("id", "count"), severe=("severe", "sum"))
    idx = pd.date_range(g.index.min(), g.index.max(), freq="D")
    return g.reindex(idx, fill_value=0).astype(int)
