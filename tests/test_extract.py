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


IMPACT = [
    ("Woolworths data breach exposes 10.3 million customers", "10.3 million customers affected; Data exposed"),
    ("Kenya's eCitizen portal suffers DDoS attack", "Website flooded (DDoS)"),
    ("Nestlé Investigates Data Breach After Hackers Demand $8 Million in Bitcoin", "Ransom demand $8 Million"),
]


def run():
    bad = 0
    for title, summary, country, attacker, group in CASES:
        f = extract_fields({"title": title, "summary": summary})
        got = (f["country"], f["attacker"], f["group"])
        if got != (country, attacker, group):
            bad += 1
            print(f"FAIL {title[:60]}: got {got}, want {(country, attacker, group)}")
        if f["impact"].lower().startswith(title.lower()[:30]):
            bad += 1
            print(f"FAIL impact should not repeat the headline: {title[:60]}")
    for title, want in IMPACT:
        got = extract_fields({"title": title, "summary": ""})["impact"]
        if got != want:
            bad += 1
            print(f"FAIL impact for {title[:50]}: got {got!r}, want {want!r}")
    print(f"extract: {len(CASES) + len(IMPACT) - bad}/{len(CASES) + len(IMPACT)} passed")
    return bad == 0


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
