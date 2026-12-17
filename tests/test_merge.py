"""Source counting and story merging. Run: python tests/test_merge.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch.merge import add_link, card_ids, collapse, set_sources  # noqa: E402


def card(title, link, date="08 Dec 2026", **kw):
    c = {"title": title, "source": link, "date": date, "status": "Reported", **kw}
    set_sources(c, [link], card_ids(c))
    return c


def run():
    ok = True
    def check(cond, msg):
        nonlocal ok
        if not cond:
            ok = False
            print("FAIL", msg)
    c = card("Zebra Corp hit by cyberattack", "https://a1.example/1")
    for _ in range(3):
        add_link(c, "https://a2.example/2")          # the same link three times counts once
    check(c["source_count"] == 2 and c["status"] == "Confirmed by 2 sources", "a repeated link must count once")
    m = card("Acme hit by attack", "https://a/3", status="Claimed")
    add_link(m, "https://a/4")
    check(m["status"] == "Claimed", "a manual status is never overwritten")
    cards = [card("Woolworths confirms online orders paused after hack", "https://w2.example/2", "09 Dec 2026"),
             card("Woolworths data breach exposes 10 million customers", "https://w1.example/1", "07 Dec 2026", country="Australia"),
             card("Hackers hit Canada government platforms", "https://c/1"),
             card("Hackers hit UK government platforms", "https://u/1")]
    out = collapse(cards)
    woolies = [x for x in out if "Woolworths" in x["title"]]
    check(len(woolies) == 1 and woolies[0]["source_count"] == 2, "same organisation within 7 days is one card")
    check(sum(1 for x in out if "government platforms" in x["title"]) == 2, "different countries stay separate")
    check(all(x["source_count"] == len(x["publishers"]) for x in out), "count equals distinct outlets")
    a = "Payment network of Zylo Bank breached, customers locked out"
    b = "Zylo Bank payment outage blamed on intrusion by unknown actors"
    retold = collapse([card(a, "https://z/2", "10 Dec 2026"), card(b, "https://z/1", "09 Dec 2026")])
    check(len(retold) == 1, "the same story in other words, a day apart, is one card")
    apart = collapse([card(a, "https://z/4", "20 Dec 2026"), card(b, "https://z/3", "09 Dec 2026")])
    check(len(apart) == 2, "the same words far apart in time stay separate")
    filler = collapse([card("Pharmacy chain Alphacare: what members need to know", "https://h/1", "09 Dec 2026"),
                       card("Airline Skyjet outage: what travellers need to know", "https://h/2", "09 Dec 2026")])
    check(len(filler) == 2, "shared filler words alone never join two stories")
    from cyberwatch.merge import victims
    check(victims("DOJ confirms probe into cyberattack that hit emergency comms system") ==
          victims("US Justice Department confirms cyberattack amid AI hacking wave") == {"justice:US"}, "DOJ is the Justice Department")
    check(victims("DOJ Seizes $3M in USDT as Global Operation Disrupts Akira Ransomware") == set(), "DOJ acting is not a victim")
    check(victims("Queensland Justice Department hit by cyberattack") == {"justice:Australia"}, "a state justice department keeps its country")
    check(victims("Alberta Government Data Breach Claim: Hacker Group Azur Says") ==
          victims("Experts echo Ottawa's cyberattack warnings as Alberta confirms breach") == {"state:alberta"}, "Alberta government is one victim")
    check(victims("Texas county hit by ransomware") == set(), "a state name alone is not a victim")
    doj_a = card("DOJ confirms probe into cyberattack that hit emergency comms system", "https://d1.example/1", "17 Dec 2026", details=2)
    doj_b = card("US Justice Department confirms cyberattack amid AI hacking wave", "https://d2.example/2", "17 Dec 2026", details=2)
    check(len(collapse([doj_b, doj_a])) == 1, "two new reports of the same victim are one card")
    old_a = card("DOJ confirms probe into cyberattack that hit emergency comms system", "https://d1.example/1", "17 Dec 2026")
    check(len(collapse([doj_b, old_a])) == 2, "cards collected before the new rules are not joined by it")
    for test in (test_one_link_per_outlet, test_old_card_repeated_outlet):
        try:
            test()
        except AssertionError as e:
            check(False, f"{test.__name__}: {e}")
    print("merge:", "all passed" if ok else "failures above")
    return ok


def test_one_link_per_outlet():
    from cyberwatch.merge import add_link
    card = {"title": "X hacked", "source": "https://news.google.com/rss/articles/A",
            "sources": ["https://news.google.com/rss/articles/A"],
            "source_names": {"https://news.google.com/rss/articles/A": "BleepingComputer"},
            "link_ids": [], "publishers": ["bleepingcomputer"], "source_count": 1, "status": "Reported"}
    # The same outlet again (its own link): replaces the Google News link, counted once.
    add_link(card, "https://www.bleepingcomputer.com/news/x/", "BleepingComputer")
    assert card["sources"] == ["https://www.bleepingcomputer.com/news/x/"], card["sources"]
    assert card["source_count"] == 1 and card["status"] == "Reported"
    # The same outlet through Google News again: not shown, not counted.
    add_link(card, "https://news.google.com/rss/articles/B", "BleepingComputer")
    assert len(card["sources"]) == 1 and card["source_count"] == 1
    # A different outlet: shown and counted.
    add_link(card, "https://www.reuters.com/x", "Reuters")
    assert len(card["sources"]) == 2 and card["status"] == "Confirmed by 2 sources"


def test_old_card_repeated_outlet():
    from cyberwatch.merge import set_sources, card_links, card_ids
    a, b, c = "https://www.bleepingcomputer.com/x/", "https://news.google.com/rss/articles/B", "https://news.google.com/rss/articles/C"
    card = {"sources": [a, b, c], "source_names": {a: "BleepingComputer", b: "BleepingComputer", c: "Startup Fortune"},
            "source_count": 3, "status": "Confirmed by 3 sources"}
    set_sources(card, card_links(card), card_ids(card))
    assert card["sources"] == [a, c] and card["status"] == "Confirmed by 2 sources", card


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
