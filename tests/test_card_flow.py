"""A new card from start to finish, without internet: article read or not, AI answer cut off, asked again, another outlet
readable, and the row in the database. Run: python tests/test_card_flow.py"""
import json
import sqlite3
import sys
import tempfile
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
try:  # the database and the local servers exist only on the PC, not on GitHub
    import build_cyberwatch_db as db  # noqa: E402
    import site_files  # noqa: E402
except ImportError:
    db = site_files = None
from cyberwatch import ai, article, classify, collect, extract, merge, standard  # noqa: E402

GOOD = {"country": "USA (Northbrook, Illinois)", "target": "Allstate (insurer)", "hacked_by": "Unknown", "method": "",
        "country_basis": "likely",
        "loss": "Allstate, a US insurer, had its systems hit by cyberattacks after it cut technology jobs. The number of customers affected is not stated.",
        "confirmation": "reported, not confirmed"}
fails = []


def check(cond, msg):
    if not cond:
        fails.append(msg)
        print("FAIL", msg)


def claude(text, stop="end_turn"):
    return {"stop_reason": stop, "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}],
            "usage": {"input_tokens": 10, "output_tokens": 10}}


def run():
    ai.config = lambda: ("claude", "claude-haiku-5-5", "k" * 30)
    ai._log_call = lambda *a: None
    sent, answers = [], []

    def post(url, body, headers):
        sent.append(body)
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    ai._post = post
    item = {"title": "Allstate cut tech roles before cyberattacks hit systems", "link": "https://a.example/1", "summary": "",
            "publisher": "TechGig", "pub": "", "_date": "24 Dec 2026"}
    import datetime as dt
    now = dt.datetime.now(dt.timezone.utc)
    card = dict(collect.new_card(item, now, "now"), details=2)

    # 1. The article could not be read: the AI is asked from the headline, the answer is cut off, then it is asked again.
    answers += [claude('{"country": "U', "max_tokens"), claude(json.dumps(GOOD))]
    check(collect.ai_fill(card, "", "TechGig") is None and card["ai_try"] == 1 and "cut off" in card["ai_status"], "cut-off answer is kept for later")
    check(sent[0]["max_tokens"] >= 4000 and sent[0]["output_config"]["format"]["type"] == "json_schema", "enough room and a fixed shape")
    check("could not be opened" in sent[0]["messages"][0]["content"] and "TechGig" in sent[0]["messages"][0]["content"], "headline request")
    collect.ARTICLE_LOG = Path(tempfile.mkdtemp()) / "none.jsonl"
    collect.retry_ai([card, {"title": "old card without the mark", "details": 2}])
    check(card["country"] == "US" and card["target"].startswith("Allstate") and "ai_try" not in card, f"second try fills the card: {card}")
    check(len(sent) == 2, "old cards are not asked again")

    check(card["country_likely"] is True and len(card["impact"].split()) >= 18, f"standard loss text: {card['impact']}")
    # An answer with a label instead of a sentence is asked for once more.
    n = len(sent)
    answers += [claude(json.dumps(dict(GOOD, loss="Services offline", target="Unknown"))), claude(json.dumps(GOOD))]
    out = ai.describe("t", "article")
    check(len(sent) == n + 2 and "target is empty; loss is not" in sent[-1]["messages"][0]["content"] and out["target"], "asked again for the missing fields")
    n = len(sent)
    answers += [claude(json.dumps(dict(GOOD, loss="word " * 60))), claude(json.dumps(GOOD))]
    out = ai.describe("t", "article")
    check(len(sent) == n + 2 and len(out["loss"].split()) < 42, "a loss text that is too long is asked for again")
    check(collect.outlet("The Copenhagen Post", "https://cphpost.dk/a/b") == "The Copenhagen Post, cphpost.dk" and collect.outlet("X", "https://news.google.com/a") == "X", "outlet address")
    check(ai._whole_sentences("One two three. " + "Word " * 45 + "end.") == "One two three." and ai._whole_sentences("Short one. Second.") == "Short one. Second.", "cut at a sentence")
    # Without AI the loss is still a sentence, and people going offline are not a service outage.
    check("offline" not in extract.impact_line("Hong Kong braces for cyberattack surge over holidays as IT experts go offline"), "experts offline is no outage")

    # AI disconnected: the fixed rules bring the card to the same standard, and the AI takes over when it is back.
    on, ai.config = ai.config, lambda: None
    def rules(title, text="", link="https://x.example/1"):
        rec = dict(collect.new_card(dict(item, title=title, link=link), now, "now"), details=2)
        collect.ai_fill(rec, text)
        standard.fill(rec, text, link)
        return rec
    k = rules("460 Files Leaked: South Korea's Power Giant Hit by Data Breach")
    check(k["country"] == "South Korea" and "460 files are affected" in k["impact"] and k["ai_try"] == 1, f"rules: {k['impact']}")
    k = rules("IT vendor breach hits 32,000 Sunset Boulevard customers", link="https://cphpost.dk/a")
    check(k["country"] == "Denmark" and k["country_likely"] and k["target"].startswith("Suspected: "), f"rules: {k['country']} {k['target']}")
    k = rules("Hong Kong braces for cyberattack surge over holidays as IT experts go offline")
    check(k["country"] == "Hong Kong" and k["impact"].startswith("No single attack is reported."), f"rules: {k['impact']}")
    check("denies" in rules("Indian Bank denies cyber attack")["impact"], "a denial is not written as an attack")
    k = rules("Bank hit by ransomware", "Officials spoke. Police said 5,000 customers of another firm were hit last year.")
    check("5,000" not in k["impact"], "a number about another case is left out")
    for t in ("Allstate cut tech roles before cyberattacks hit systems", "Cyberattack", "Data breach notice"):
        check(12 <= len(rules(t)["impact"].split()) <= 35, "full sentence: " + rules(t)["impact"])
    for t, want in (("The Commerce Insurance Co. Data Breach Affects 14,720", "14,720 people"), ("Hong Kong: Zurich Insurance data breach hits over 38,000 customers", "Over 38,000 customers"),
                    ("Vendor breach hits 32,000 Sunset Boulevard customers", "32,000 customers"), ("More than 212,000 Texans affected by Quest data breach", "More than 212,000 people")):
        z = rules(t)
        check(want in z["impact"], f"right number: {z['impact']}")
    check(rules("Hong Kong: Zurich Insurance data breach hits over 38,000 customers")["country"] == "Hong Kong", "place before the name")
    z = rules("$30 AI hacks and virtual weddings: The messy rise of Agentic AI", link="https://thefinancialexpress.com.bd/x")
    check(z["impact"].startswith("No single attack") and z["target"] and z["country"] == "Bangladesh", f"opinion is no attack: {z['impact']}")
    old = {"title": "Bank hacked", "details": 2, "impact": "Systems breached", "found_iso": now.isoformat(), "country": "India"}
    older = dict(old, found_iso="2026-12-01T00:00:00+00:00")
    collect.heal_recent([old, older], now)
    check(len(old["impact"].split()) > 10 and old["ai_try"] == 1 and older["impact"] == "Systems breached", "only recent cards are healed")
    kept = {"title": "Bank hacked", "details": 2, "read": "article", "impact": "Attackers copied the names and account numbers of two million customers of the bank.", "found_iso": now.isoformat()}
    line = kept["impact"]
    collect.heal_recent([kept], now)
    check(kept["impact"] == line, "a good line from an article that was read is kept")
    paper = {"title": "Agentic AI is rising", "details": 2, "country": "", "source_names": {"https://thefinancialexpress.com.bd/x": "The Financial Express"}}
    collect.fill_bangladesh([paper])
    check(paper["country"] == "Bangladesh" and paper["country_likely"], "country known only from the paper is marked likely")
    check(ai._short_target("Today FM 'Cash Machine' competition customer contact system (Bauer Media Audio Ireland, run by an external service provider)")
          == "Today FM 'Cash Machine' competition customer contact system", "target is short")
    check(ai._attacker("Unknown (no attacker, malware, or CVE named)") == "" and ai._attacker("Unknown (NemesIIS flaw)") and ai._attacker("LockBit") == "LockBit", "attacker text")
    collect.retry_ai([k])
    check(k["ai_try"] == 1, "nothing is asked while AI is off")
    ai.config = on
    answers += [claude(json.dumps(GOOD))]
    k["ai_try"], ai._stopped = 2, "quota"
    collect.retry_ai([k])
    check(k["ai_try"] == 2, "a card that was not asked does not lose a try")
    ai._stopped = ""
    collect.retry_ai([k])
    check(k.get("ai") == "claude" and "ai_try" not in k, "AI connected again: the card is improved")

    # 2. An older model refuses the new options: asked once more without them.
    answers += [urllib.error.HTTPError("u", 400, "bad", {}, None), claude("Here: " + json.dumps(GOOD))]
    check(ai.describe("t", "x") and "output_config" not in sent[-1], "old model still works")

    # 3. A headline card takes the AI fields of another card of the same story that was read in full.
    full = dict(card, ai_from="article", target="Allstate Corp", target_key="Allstate Corp", read="article", source="https://b.example/2",
                sources=["https://b.example/2"], link_ids=[merge.link_id("https://b.example/2")])
    head = dict(card, ai_from="headline", read="headline")
    merge.merge_card(head, full)
    check(head["target"] == "Allstate Corp" and head["read"] == "article", "full article wins over the headline")

    # 4. Two attacks that share only a guess or a sector stay two cards.
    def c(t, **k):
        return {"title": t, "date": "24 Dec 2026", "source": "https://x/" + t[:9], "sources": ["https://x/" + t[:9]], "details": 2, **k}
    for g in ("Suspected: financial institution", "Bank"):
        two = [c("Payment app outage after cyberattack at regional lender", target=g, target_key=g, country="India"),
               c("Ransomware crew leaks payroll files of savings group", target=g, target_key=g, country="India")]
        check(len(merge.collapse(two)) == 2, f"different attacks stay apart: {g}")
    same = [c("Over Tk1 crore stolen in cyber heist", target="Krishi Bank", target_key="Krishi Bank", country="Bangladesh"),
            c("Hackers hit state lender servers", target="Krishi Bank", target_key="Krishi Bank", country="Bangladesh")]
    check(len(merge.collapse(same)) == 1, "the same named victim still joins")

    # 5. Violence is not a cyber attack.
    for t in ("Man hacked to death in Narsingdi", "Youth hacked, body found in Dhaka", "Army jawan held for extortion", "Two hacked dead in Gazipur"):
        check(classify.classify_incident(t) == "", "dropped: " + t)
    for t in ("Two hospitals hacked in Ohio", "Leader's website hacked", "Man arrested for hacking bank servers after data breach",
              "Hacked Russian Records Put War Dead at Up to 450,000", "NCTB website hacked", "Three banks hacked, customer data stolen"):
        check(classify.classify_incident(t) == "incident", "kept: " + t)

    # 5b. A headline that only shares a word with cyber news is judged by its article.
    plain = "Police said the group stopped drivers at night, searched them and took money from them. " * 8
    cyber = "The company said hackers entered its servers and copied customer data before the systems were closed. " * 8
    for t in ("Party leader faces allegations of extortion using MP-provided microbus", "Four dead after gas leak at factory",
              "Aid restricted in breach of ceasefire deal", "24 gang members held, stolen property recovered"):
        check(classify.not_cyber(t, plain) and classify.not_cyber(t), "not cyber news: " + t)
    check(classify.not_cyber("Leaked memo reveals new partnership", plain), "a leak without computers in the article")
    for t in ("JRE MALL breach puts up to 234,035 orders in scope", "Data-extortion group claims One Medical", "NCTB website hacked",
              "Russian Drone Crashes in Poland After Airspace Breach"):
        check(not classify.not_cyber(t), "kept without an article: " + t)
    check(not classify.not_cyber("Retailer confirms breach", cyber), "kept by its article")
    check(not classify.not_cyber("Russian Drone Crashes in Poland After Airspace Breach", plain), "airspace news stays")

    for t in ("Woolworths Group hacked, customers warned", "Bon Group says investigation found no data leak", "IT team restores systems after attack"):
        check(extract.pick_group(t) == "", "a company is not the attacker: " + t)
    for t, g in (("LockBit claims attack", "LockBit"), ("Files stolen by Akira ransomware group", "Akira"), ("Ransomware group Xtorq claims bank hack", "Xtorq"), ("Vexor gang leaks data", "Vexor gang")):
        check(extract.pick_group(t) == g, f"attacker {t}: {extract.pick_group(t)}")

    # 6. The article text inside a script page is found; a page marked as paid is left alone.
    for free, want in ((True, True), (False, False)):
        p = article._Text()
        p.feed('<script type="application/ld+json">' + json.dumps({"@graph": [{"articleBody": "Attack text. " * 40, "isAccessibleForFree": free}]})
               + "</script><p>short</p>")
        check((len(p.body) > 200) == want, f"JSON-LD free={free}")

    if db is None:
        print("card flow:", "all passed (without the PC parts)" if not fails else "failures above")
        return not fails

    # 7. Database: a changed card updates its own row, and the full text is saved.
    base = Path(tempfile.mkdtemp()) / "a" / "b" / "site"
    (base / "data").mkdir(parents=True)
    (base / "local_data").mkdir()
    rec = dict(card, country="")
    inc = base / "data" / "incidents.json"
    inc.write_text(json.dumps({"incidents": [rec]}), encoding="utf-8")
    (base / "local_data" / "article_texts.jsonl").write_text(json.dumps({"title": rec["title"], "urls": rec["sources"], "text": "full text"}), encoding="utf-8")
    import os
    here = os.getcwd()
    os.chdir(base)   # run.py passes just "data"
    try:
        db.sync(Path("data"), quiet=True)
        merge.add_link(rec, "https://c.example/3", "Third")
        rec["country"], rec["source"] = "US", "https://c.example/3"
        inc.write_text(json.dumps({"incidents": [rec]}), encoding="utf-8")
        db.sync(Path("data"), quiet=True)
        db.sync(Path("data"), quiet=True)
    finally:
        os.chdir(here)
    con = sqlite3.connect(base / "data" / "cyberwatch.db")
    check(con.execute("SELECT COUNT(*), MAX(country), MAX(source_count) FROM incidents").fetchone() == (1, "US", 2), "one row, updated")
    check(con.execute("SELECT COUNT(*) FROM article_texts").fetchone()[0] == 1, "full text saved")
    check(con.execute("SELECT COUNT(*) FROM incidents_fts WHERE incidents_fts MATCH 'allstate'").fetchone()[0] == 1, "search finds it once")
    con.close()

    # 8. Private files are never sent.
    for bad in ("/.env", "/Api%20Keys/test.txt", "/settings.json", "/data/cyberwatch.db", "/data/state.json", "/local_data/article_texts.jsonl", "/run.py",
                "/admin-panel/private/auth.json", "/data/../settings.json", "/data/%2e%2e/.env", "/.env::$DATA", "/data/state.json.", "/DATA/STATE.JSON", "/assets/..%5c.env"):
        check(site_files.public_file(bad) is None, "refused: " + bad)
    for good in ("/", "/assets/js/app.js", "/data/incidents.json"):
        check(site_files.public_file(good) is not None, "allowed: " + good)
    print("card flow:", "all passed" if not fails else "failures above")
    return not fails


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
