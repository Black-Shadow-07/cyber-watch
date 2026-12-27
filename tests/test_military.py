"""Military & intelligence reports: the right body, hit or attacker, and no plans, opinions or crime news."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch.forecast.data import military_body  # noqa: E402

CASES = [  # title, group, expected (name, role) or None
    ("Hackers breach DGFI server, files leaked online", "", ("DGFI", "hit")),
    ("Bangladesh Army website hacked", "", ("Bangladesh Army", "hit")),
    ("Bangladesh Navy email accounts exposed in data leak", "", ("Bangladesh Navy", "hit")),
    ("Hackers Breach U.S. Cyber Command, FBI, and UN Agency Networks", "", ("US Cyber Command", "hit")),
    ("The Pentagon Has Been Hacked", "", ("Pentagon", "hit")),
    ("Pete Hegseth's Defense Department Hacked by Foreign Adversaries", "", ("Pentagon", "hit")),
    ("Indian Army data leaked on dark web", "", ("Indian military", "hit")),
    ("UK Sanctions Russian FSB Unit Over Cyberattack On Energy Sector", "", ("Russian FSB", "attacker")),
    ("Britain has accused Russia's FSB of a cyberattack on the country's energy infrastructure", "", ("Russian FSB", "attacker")),
    ("Hackers breach FSB contractor and leak files", "", ("Russian FSB", "hit")),
    ("Hackers Hit 2 Polish Energy Companies, Cause Disruption", "Sandworm", ("Russian GRU", "attacker")),
    ("County website offline after cyberattack", "Suspected: IRGC-linked group", ("Iranian IRGC", "suspected")),
    ("City website hacked", "Unknown (no link to the GRU was found)", None),
    ("Ex-army man hacks wife to death with koyta in Vasco", "", None),
    ("Use homing pigeons during cyber attack blackouts, says Army spymaster", "", None),
    ("Malaysia military on highest cyberattack readiness", "", None),
    ("The military has a cyber attack plan, but what about the rest of us?", "", None),
    ("Salvation Army donor data breach", "", None),
    ("Israel restricted Gaza aid for months in breach of Trump ceasefire deal, military data shows", "", None),
    ("Bank customers' data stolen", "", None),
    ("Party links NSA order to leak of mine papers", "", None),   # in India NSA is also a law
]
bad = 0
for title, grp, want in CASES:
    b = military_body(title, "", grp)
    got = (b["name"], b["role"]) if b else None
    if got != want:
        bad += 1
        print("FAILED:", title, "->", got, "expected", want)
print("military:", "all passed" if not bad else "%d failed" % bad)
sys.exit(1 if bad else 0)
