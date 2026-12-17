"""Bangladesh stories (publisher rule, country fill, "hacked" for knife attacks) and title tidying.
Run: python tests/test_bangladesh.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch.classify import classify_headline  # noqa: E402
from cyberwatch.collect import fill_bangladesh  # noqa: E402
from cyberwatch.sources import bangladeshi_publisher, tidy_title  # noqa: E402

CYBER = ["NCTB website hacked, data deleted", "National Savings server hit by 'AI-powered' cyberattack",
         "Youth held for 'hacking NBR customs system'", "Hackers looted Tk 10 crore from bank accounts"]
NOT_CYBER = ["Businessman hacked, Tk 6 lakh looted in Chattogram", "Police inspector hacked by 'muggers' in Khulna",
             "Two DB men hacked, Chhatra League leader snatched in Bagerhat", "Journalist hacked to death in Gazipur",
             "Sonali Bank holds workshop on cyber security governance",
             "Dhaka Bank holds cyber security awareness session for senior management",
             "‘Cybersecurity must be embedded in digital infrastructure’", "Southeast Bank steps up focus on cybersecurity"]


def run():
    ok = True

    def check(cond, msg):
        nonlocal ok
        if not cond:
            ok = False
            print("FAIL", msg)

    for t in CYBER:
        check(classify_headline(t) == "incident", f"should be an incident: {t}")
    for t in NOT_CYBER:
        check(classify_headline(t) == "", f"should be dropped: {t}")
    check(bangladeshi_publisher("Daily Sun") and bangladeshi_publisher("New Age BD"), "known Bangladeshi papers")
    check(bangladeshi_publisher("", "https://www.thedailystar.net.bd/x") and not bangladeshi_publisher("Reuters"),
          ".bd address counts, Reuters does not")
    cards = [{"title": "NCTB website hacked", "country": "", "source_names": {"https://x/1": "Daily Observer"}},
             {"title": "Airline hacked", "country": "", "source_names": {"https://x/2": "Reuters"}},
             {"title": "Singapore airport hacked", "country": "Singapore", "source_names": {"https://x/3": "Daily Sun"}}]
    fill_bangladesh(cards)
    check([c["country"] for c in cards] == ["Bangladesh", "", "Singapore"],
          "only an empty country from a Bangladeshi paper becomes Bangladesh")
    post = ("The New York Times. . A New York Times investigation found that A.I. has quietly revolutionized the "
            "world of cybercrime, making attacks more efficient, pernicious and personal. Reporting this out meant "
            "speaking directly with cyberattackers. https://nytimes.visitlink.me/nVEe4T")
    check(tidy_title(post).startswith("A New York Times investigation found that A.I. has quietly")
          and tidy_title(post).endswith("personal.") and "http" not in tidy_title(post), "a social post becomes one sentence")
    real = "AI cyberattacks can be stopped by . . . playing Tetris? Here’s how"
    check(tidy_title(real) == real, "a normal headline is never changed")
    print("bangladesh and titles:", "all passed" if ok else "failures above")
    return ok


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
