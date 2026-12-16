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
    c = card("Zebra Corp hit by cyberattack", "https://a/1")
    for _ in range(3):
        add_link(c, "https://a/2")          # the same link three times counts once
    check(c["source_count"] == 2 and c["status"] == "Confirmed by 2 sources", "a repeated link must count once")
    m = card("Acme hit by attack", "https://a/3", status="Claimed")
    add_link(m, "https://a/4")
    check(m["status"] == "Claimed", "a manual status is never overwritten")
    cards = [card("Woolworths confirms online orders paused after hack", "https://w/2", "09 Dec 2026"),
             card("Woolworths data breach exposes 10 million customers", "https://w/1", "07 Dec 2026", country="Australia"),
             card("Hackers hit Canada government platforms", "https://c/1"),
             card("Hackers hit UK government platforms", "https://u/1")]
    out = collapse(cards)
    woolies = [x for x in out if "Woolworths" in x["title"]]
    check(len(woolies) == 1 and woolies[0]["source_count"] == 2, "same organisation within 7 days is one card")
    check(sum(1 for x in out if "government platforms" in x["title"]) == 2, "different countries stay separate")
    check(all(x["source_count"] == len(card_ids(x)) for x in out), "count equals distinct link ids")
    a = "Payment network of Zylo Bank breached, customers locked out"
    b = "Zylo Bank payment outage blamed on intrusion by unknown actors"
    retold = collapse([card(a, "https://z/2", "10 Dec 2026"), card(b, "https://z/1", "09 Dec 2026")])
    check(len(retold) == 1, "the same story in other words, a day apart, is one card")
    apart = collapse([card(a, "https://z/4", "20 Dec 2026"), card(b, "https://z/3", "09 Dec 2026")])
    check(len(apart) == 2, "the same words far apart in time stay separate")
    filler = collapse([card("Pharmacy chain Alphacare: what members need to know", "https://h/1", "09 Dec 2026"),
                       card("Airline Skyjet outage: what travellers need to know", "https://h/2", "09 Dec 2026")])
    check(len(filler) == 2, "shared filler words alone never join two stories")
    print("merge:", "all passed" if ok else "failures above")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
