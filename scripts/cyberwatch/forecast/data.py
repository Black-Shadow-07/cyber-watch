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

# Military & intelligence = a cyber attack where a military, defence or intelligence body is named in the title or is
# the attacker. The target field is not used: it is filled automatically and often picks up a wrong name.
# (name shown on the page, its country, the words that name it). The first match wins, so exact names come first.
# Add a line here to watch one more body.
_BD, _IN, _PK, _MM, _CN = "Bangladesh", "India", "Pakistan", "Myanmar", "China"
_US, _RU, _IL, _UK, _KP, _IR = "United States", "Russia", "Israel", "United Kingdom", "North Korea", "Iran"
BODIES = [(name, home, re.compile(words, re.I)) for name, home, words in [
    ("DGFI", _BD, r"\bdgfi\b|directorate general of forces intelligence"),
    ("NSI", _BD, r"\bnsi\b|national security intelligence"),
    ("Bangladesh Army", _BD, r"\bbangladesh(?:i)? (?:army|military)\b"),
    ("Bangladesh Navy", _BD, r"\bbangladesh(?:i)? navy\b"),
    ("Bangladesh Air Force", _BD, r"\bbangladesh(?:i)? air ?force\b"),
    ("Bangladesh armed forces", _BD, r"\bbangladesh(?:i)? armed forces\b|armed forces division|\bispr\b.{0,30}bangladesh"),
    ("BGB", _BD, r"\bbgb\b|border guard bangladesh"),
    ("RAB", _BD, r"\brapid action battalion\b|\bRAB (?:website|server|database)"),
    ("Indian military", _IN, r"\bindian? (?:army|navy|air ?force|military|armed forces)\b|\bindia'?s (?:army|navy|military|air force)\b"),
    ("DRDO", _IN, r"\bdrdo\b"),
    ("RAW (India)", _IN, r"research and analysis wing"),
    ("Pakistani military", _PK, r"\bpakistan(?:i|'s)? (?:army|navy|air ?force|military|armed forces)\b"),
    ("ISI", _PK, r"\binter-services intelligence\b|\bISI (?:agent|hack|spy|link|back)"),
    ("Myanmar military", _MM, r"\bmyanmar(?:'s)? (?:army|navy|air force|military|junta)\b|\btatmadaw\b"),
    ("Chinese military", _CN, r"\bchin(?:a's|ese) (?:army|navy|military|air force)\b|people'?s liberation army|\bPLA (?:unit|hack|navy)"),
    ("Chinese MSS", _CN, r"ministry of state security"),
    ("US Cyber Command", _US, r"\bcyber command\b|\bcybercom\b|pentagon'?s elite hacking force|military'?s cyber defenders"),
    ("Pentagon", _US, r"\bpentagon\b|\bdefense department\b|department of defense|department of war"),
    ("NSA", _US, r"\bnsa\b|national security agency"),
    ("CIA", _US, r"\bcia\b"),
    ("US military", _US, r"\b(?:u\.?s\.?|american) (?:army|navy|air ?force|military|armed forces|marine corps|space force)\b"),
    ("Russian FSB", _RU, r"\bfsb\b"),
    ("Russian GRU", _RU, r"\bgru\b|fancy bear|\bapt ?28\b|\bsandworm\b"),
    ("Russian SVR", _RU, r"\bsvr\b|cozy bear|\bapt ?29\b"),
    ("Russian military", _RU, r"\brussian? (?:army|navy|air force|military|soldiers|troops|arms makers|armed forces)\b"),
    ("Unit 8200", _IL, r"\bunit 8200\b"),
    ("Mossad", _IL, r"\bmossad\b"),
    ("Israeli military", _IL, r"\bisrael(?:i|'s)? (?:army|military|air force|defen[cs]e forces)\b|\bidf\b"),
    ("GCHQ, MI5, MI6", _UK, r"\bgchq\b|\bmi5\b|\bmi6\b"),
    ("UK military", _UK, r"\b(?:british|uk|royal) (?:army|navy|air force|military|armed forces)\b|\bUK (?:mod|ministry of defence)\b"),
    ("Ukrainian military", "Ukraine", r"\bukrain(?:e's|ian) (?:army|navy|air force|military|soldiers|armed forces)\b"),
    ("North Korean RGB", _KP, r"reconnaissance general bureau"),
    ("Iranian IRGC", _IR, r"\birgc\b|revolutionary guards?\b"),
    ("Military documents", "", r"\b(?:secret|classified|sensitive)?\s*military (?:\w+ )?(?:documents?|blueprints?|secrets|files)\b"),
    ("Defence ministry", "", r"\bdefen[cs]e ministry\b|ministry of defen[cs]e\b"),
    ("Armed forces", "", r"\barmed forces\b|\bmilitary (?:networks?|servers?|email|website|systems?|hospital|bases?|agency|forces|intelligence)\b"),
    ("Army", "", r"\barmy\b"), ("Navy", "", r"\bnavy\b|\bnaval forces\b"), ("Air force", "", r"\bair ?force\b"),
    ("Intelligence agency", "", r"\bintelligence (?:agency|service)\b|\bsecret service\b|\b(?:spy|espionage) agency\b"),
]]
# Bodies that are normally named as the one behind an attack, unless the title says they were hacked themselves.
OFTEN_ATTACKER = {"Russian FSB", "Russian GRU", "Russian SVR", "Chinese MSS", "Chinese military", "North Korean RGB", "Iranian IRGC",
                  "Mossad", "ISI", "RAW (India)"}
DATE_FMT = "%d %b %Y"


# Phrases that contain an agency word but do not mean the agency.
NOT_AGENCY = re.compile(
    r"\bsalvation army\b|\barmy of\b|\bmilitary city\b|\bnsa (?:order|charges?|act|detention|case)\b|\bunder (?:the )?nsa\b|\bcanadian securities? investors?\b|\b(?:crypto|cyber|electronic|bot|troll) army\b"
    r"|\b(?:ex|former)[- ](?:\w+ )?(?:army|navy|air force|cia|nsa|pentagon|mi5|mi6)\b", re.I)
# The title must describe an attack, breach, leak or outage.
ATTACK = re.compile(
    r"hack|breach|cyber[- ]?attack|cyber[- ]?espionage|espionage|malware|ransomware|spyware|phish|leak|stolen"
    r"|steal|compromis|expos|intrusion|infiltrat|wiped|\bddos\b|outage|offline", re.I)
# Titles about products, plans, courts or ordinary crime, not about an attack that happened.
NOT_ATTACK = re.compile(
    r"\bdeploys\b|\bpays \$|\bai (?:cyber )?agents?\b|\bai tools\b|\bto counter\b|\bzero-trust\b|\bpigeons?\b"
    r"|\bmay not be\b|\blawsuit\b|\bclass action\b|\bsentenced\b|\bprison\b|\brecruits\b|\bto death\b"
    r"|\bwent to court\b|\blied about\b|\bwe need an?\b|\bceasefire\b|\breadiness\b|\b(?:attack|cyberattack) plan\b|\btraces of\b"
    r"|\bturns to ai\b|\baims? to\b|\bpraising\b|\bper (?:\w+ and )?\w+ warnings?\b|\bcyber exercise\b|\bdrills?\b|\bheld for\b"
    r"|\bwhy china\b|\bsuspended by\b|\bin other news\b|\bmeans bigger risk\b|\bblockade\b|\bcargo ship\b", re.I)
REPEAT_DAYS = 7  # the same title within this many days is one incident


def military_body(title, attacker="", grp=""):
    """{"name", "home", "role"} of the military or intelligence body in this report, or None.
    role is "hit", or "attacker" when the body is named as the one behind the attack ("suspected" when that is only a guess)."""
    title = title or ""
    if not ATTACK.search(title) or NOT_ATTACK.search(title):
        return None
    clean = NOT_AGENCY.sub(" ", title)
    for name, home, rx in BODIES:
        m = rx.search(clean)
        if m:
            role = "hit"
            if name in OFTEN_ATTACKER:
                near = clean[max(0, m.start() - 45):m.start()] + "#" + clean[m.end():m.end() + 30]
                hurt = re.search(r"(?:hack(?:s|ed|ers?)?|breach\w*|leak\w*|expos\w*)[^#]{0,30}#|#\W*(?:\w+ ){0,2}(?:hacked|breached|leaked|exposed|data)", near, re.I)
                blamed = re.search(r"accus|sanction|blam|behind|linked|russian? cyber|unit over", title, re.I)
                role = "hit" if hurt and not blamed else "attacker"
            return {"name": name, "home": home, "role": role}
    behind = NOT_AGENCY.sub(" ", " | ".join([attacker or "", grp or ""]))
    if re.match(r"\s*\|?\s*unknown", behind, re.I):   # "Unknown (no link to the GRU ...)" names nobody
        return None
    for name, home, rx in BODIES:
        if home and rx.search(behind):
            return {"name": name, "home": home, "role": "suspected" if re.search("suspect|possibl|linked|pro-", behind, re.I) else "attacker"}
    return None


def severe_term(title, attacker="", grp=""):
    """The name of the military or intelligence body in this report, or None."""
    body = military_body(title, attacker, grp)
    return body["name"] if body else None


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
