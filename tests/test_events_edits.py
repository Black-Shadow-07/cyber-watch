"""Same-event grouping, crime news and countries, and corrections made by hand."""
import datetime as dt
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from cyberwatch import card_edits, events  # noqa: E402
from cyberwatch.collect import fill_bangladesh, is_crime_news  # noqa: E402

bad = []


def check(name, ok):
    if not ok:
        bad.append(name)


def card(title, day, country="", target="", **more):
    return {"title": title, "date": f"{day:02d} Dec 2026", "country": country, "target": target, "source": "https://x.example/" + str(abs(hash(title))), **more}


TODAY = dt.date(2026, 12, 27)
bank = [card(f"Bank {n} money stolen in cyberattack, report {n}", 20 + n % 3, "Bangladesh", "Bank") for n in range(8)]
woolies = [card("Woolworths shelves empty after cyberattack", 9, "Australia"), card("Hackers sell Woolworths records", 11, "Australia"),
           card("Woolworths recovers", 25, "Australia")]
other = [card("Omaha offices closed by ransomware", 16, "US"), card("Hackers hit Dutch pool", 16, "Netherlands"),
         card("CIA was hacked", 10, "US"), card("Hackers breach CIA system", 11, "US")]
cards = bank + woolies + other
n = events.mark(cards, TODAY)
check("bank wave is one event", len({c.get("event") for c in bank}) == 1 and bank[0].get("event"))
check("same company in days is one event", woolies[0]["event"] == woolies[1]["event"])
check("two weeks later is another event", woolies[2].get("event") != woolies[0]["event"])
check("same agency is one event", other[2]["event"] == other[3]["event"])
check("single reports have no event", not other[0].get("event") and not other[1].get("event"))
check("three events", n == 3)
before = [c.get("event") for c in cards]
events.mark(cards, TODAY)
check("numbers stay the same in the next run", before == [c.get("event") for c in cards])
check("no cards", events.mark([], TODAY) == 0)

for t in ("AL leader hacked by fellow activists in Rajshahi", "Businessman hacked, Tk 6 lakh looted in Chattogram",
          "Police inspector hacked by 'muggers' in Khulna", "HACKING OF TRADER ON ELEPHANT ROAD: Two placed on remand"):
    check("crime: " + t, is_crime_news(t))
for t in ("NRB Bank hacked, Tk 21 crore stolen", "Website of student group hacked by activists' rivals", "Police server hacked by Lazarus",
          "Trader accounts hacked in crypto breach"):
    check("not crime: " + t, not is_crime_news(t))

from cyberwatch import standard  # noqa: E402
from cyberwatch.classify import classify_incident, not_cyber  # noqa: E402
for t in ("Expatriate hacked in Noakhali for refusing to pay extortion money", "Man arrested for hacking wife, son to death in MP's Damoh",
          "Man hacked dead \u2018by wife\u2019 in Khulna", "Mother, daughter hacked dead inside home in Chittagong", "Jubo Dal leader hacked in Feni",
          "Youth hacked over extortion in Savar", "Teacher hacked by miscreants in Cumilla", "Motorcycle-borne assailants hack man to death in Khulna",
          "Attackers dance after hacking Bengaluru man 68 times with iron straps"):
    check("blade: " + t, not_cyber(t) and not classify_incident(t))
for t in ("Bangladesh Bank hacked", "Farmer's Facebook account hacked", "Expatriates' portal hacked", "Extortion Group Claims It Hacked AstraZeneca",
          "Hacked Russian Records Put War Dead at Up to 450,000", "Student hacked university website", "Kaliti Hacked: Homebuyers' Data Exposed",
          "Official interdicted over $2.5M treasury hack, found dead", "Man who hacked the US government reveals five predictions for 2027"):
    check("not blade: " + t, not not_cyber(t))
for t in ("7 BNP leaders, activists hacked by attackers arriving on speedboats in Manikganj", "Youth hacked to death by friend in Habiganj for a iPhone",
          "Police inspector hacked, AL activists block roads, vandalise offices in Gopalganj", "Muktijoddha Sainik Dal leader hacked in Khulna",
          "Prothom Alo photojournalist hacked and beaten in Munshiganj, BNP leader detained", "Juba Dal leader hacked to death in Bogura",
          "Caught On Camera: Karnataka Woman Waiting For Bus, Hacked To Death With Machete", "Gilbert Hack Obituary - Wolseley, SK",
          "Where is K Suraj, the migrant worker from Odisha who was hacked with sickle in Tamil Nadu", "Castlevania Gets A Complete Overhaul In NEW ROM Hack",
          "McDonald's Fries Get An In-N-Out-Style Upgrade With This Simple Hack"):
    check("other hack: " + t, not_cyber(t) and not classify_incident(t))
for t in ("BJP Leader Murli Manohar Joshi Says X Account Hacked", "Bloc Qu\u00e9b\u00e9cois leader's X account hacked in apparent crypto scam",
          "Quest Diagnostics: Healthcare Giant Serving Half of America's Hospitals and Doctors Has Been Hacked", "College Board gets hacked before major deadlines",
          "Sixteen teachers hacked after cybersecurity breach", "Why are US water systems so easy to hack? Exposed controllers, small utilities and weak rules",
          "Biman hacked", "Dhaka University hacked", "The Massive Madison Square Garden Hack Exposed Celebrities and Customers"):
    check("real hack: " + t, not not_cyber(t))
from cyberwatch.classify import is_name_only  # noqa: E402
check("a name and a place", is_name_only("Rahim hacked in Feni") and is_name_only("Ariful Islam hacked in Bogura"))
check("an organisation and a place", not any(map(is_name_only, ("NCTB hacked in Dhaka", "Sonali Bank hacked in Dhaka", "Rajshahi University hacked in Bangladesh"))))
check("the article has the last word", not not_cyber("Teacher hacked in Cumilla", "Thieves took her password and emptied the account. " * 12))
check("no attack is invented", "cyberattack" not in standard.loss("Biman hacked", target="Biman"))

wrong = [card("Cyberattacks disrupt services, govt websites in Libya", 20, "Bangladesh"), card("Canadians rush to withdraw cash", 25, "Bangladesh"),
         card("Cyberattacks hit banks, agencies worldwide", 21, "Bangladesh"), card("Bangladesh and Libya hit", 21, "Bangladesh")]
fill_bangladesh(wrong)
check("countries put right", [c["country"] for c in wrong] == ["Libya", "Canada", "Multiple countries", "Bangladesh"])

with tempfile.TemporaryDirectory() as d:
    f = Path(d) / "sub" / "card_edits.json"
    c = card("Bank hit", 20, "Bangladesh", "Bank", country_likely=True)
    key = card_edits.key_of(c)
    card_edits.save(key, {"country": " Nepal ", "status": "Verified"}, f)
    card_edits.save(key, {"target": "NRB Bank"}, f)
    check("edits are kept and applied", card_edits.apply([c], f) == 1 and (c["country"], c["target"], c["status"]) == ("Nepal", "NRB Bank", "Verified") and "country_likely" not in c)
    check("other cards untouched", card_edits.apply([card("Else", 20)], f) == 0)
    for wrong_fields in ({"title": "x"}, {"country": "x" * 61}, {"status": "Fake"}, {}, None, {"target": 5}):
        try:
            card_edits.save(key, wrong_fields, f)
            check(f"refused: {wrong_fields}", False)
        except ValueError:
            pass
    f.write_text("{damaged", encoding="utf-8")
    check("a damaged file is no edits", card_edits.load(f) == {})

print("events and edits: all passed" if not bad else "FAILED: " + "; ".join(bad))
sys.exit(1 if bad else 0)
