"""Field extraction: victim country, attacker country, group, publisher names. Run: python tests/test_extract.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch.extract import extract_fields  # noqa: E402

CASES = [
    # (headline, Google News summary, country, attacker, group)
    ("AI-enabled cyberattack hits Canadian government networks; public websites may go offline",
     "AI-enabled cyberattack hits Canadian government networks; public websites may go offline The Times of India",
     "Canada", "", ""),
    ("Stryker: Pro-Iran hackers claim cyberattack on major US medical device maker", "", "US", "Iran", ""),
    ("Chinese-Speaking Hackers Using Hidden Backdoors to Spy on Government Networks", "", "", "China", ""),
    ("Handala hackers leak documents of Israeli minister", "", "Israel", "", "Handala"),
    ("Indian hacktivists claim DDoS attacks on Bangladesh ministries", "", "Bangladesh", "India", ""),
    ("China-linked hackers likely behind AI-assisted breaches of U.S. government networks", "", "US", "China", ""),
    ("Accenture hit by INC ransomware attack, 35GB of corporate data stolen", "", "", "", "INC"),
]


def run():
    bad = 0
    for title, summary, country, attacker, group in CASES:
        f = extract_fields({"title": title, "summary": summary})
        got = (f["country"], f["attacker"], f["group"])
        if got != (country, attacker, group):
            bad += 1
            print(f"FAIL {title[:60]}: got {got}, want {(country, attacker, group)}")
        if summary and f["impact"]:
            bad += 1
            print(f"FAIL impact should not repeat the headline: {title[:60]}")
    print(f"extract: {len(CASES) - bad}/{len(CASES)} passed")
    return bad == 0


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
