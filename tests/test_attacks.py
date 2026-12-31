"""One attack told by many papers counts once; different attacks and everything about Bangladesh stay apart."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch import attacks as a  # noqa: E402

bad = []


def ok(name, good):
    if not good:
        bad.append(name)
        print("FAILED:", name)


def card(title, country="", day="30 Dec 2026", **more):
    return {"title": title, "country": country, "date": day, "source": "https://x.example/" + title, "source_count": 1, "impact": "", **more}


cards = [card("Ransomware Attack on Dukcapil Highlights Hardware Procurement Issues", "Indonesia", keywords=["dukcapil", "teguh", "regions"]),
         card("Dukcapil Reports Services in 514 Regions Have Recovered After Ransomware Attack", "Indonesia", keywords=["dukcapil", "teguh", "regions"]),
         card("Motive Behind Ransomware Attack on Dukcapil Server Remains a Mystery", "Indonesia", "31 Dec 2026", keywords=["dukcapil", "teguh", "regions"]),
         card("37signals breach affects 76,000 user accounts", "Pakistan", keywords=["signals", "apple", "products", "hansson"]),
         card("Basecamp and HEY maker discloses data breach affecting 76,000 accounts", "Brazil", keywords=["signals", "apple", "products", "hansson"]),
         card("Krishi Bank hit by cyberattack", "Bangladesh"), card("Krishi Bank hit by cyberattack in India", "India"),
         card("Cyberattacks on banks double in 2026", "India"), card("Cyberattacks on banks double in 2026, says Dhaka", "Bangladesh"),
         card("Old story of Dukcapil server", "Indonesia", "01 Nov 2026"),
         *[card(f"Company {w} hacked", "US") for w in "Alpha Bravo Charlie Delta Foxtrot Golf Hotel India Juliett Kilo".split()]]
a.mark(cards)
of = [c.get("attack") for c in cards]
ok("three reports of one attack", of[0] and of[0] == of[1] == of[2])
ok("same large number and keywords, wrong countries", of[3] and of[3] == of[4])
ok("Bangladesh is never joined with another country", not of[5] or of[5] != of[6])
ok("a total of the year is no attack", cards[7].get("kind") == "talk")
ok("news about Bangladesh always counts", cards[8].get("kind") == "new")
ok("weeks apart is another attack", of[9] is None)
ok("different companies stay apart", not any(of[10:]))
ok("each attack once", len(a.count_once(cards)) == len(cards) - 2 - 1 - 1)
before = of
a.mark(cards)
ok("the numbers stay in the next run", before == [c.get("attack") for c in cards])

print("attacks: all passed" if not bad else f"attacks: {len(bad)} FAILED")
sys.exit(1 if bad else 0)
