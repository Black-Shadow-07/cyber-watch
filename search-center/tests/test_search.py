"""Checks for the search. Run:  python search-center/tests/test_search.py
Needs search.db (run build_index.py first). Uses only the standard library.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from search_core import parse_query, search  # noqa: E402


class ParseTests(unittest.TestCase):
    def test_bangla_country_with_case_ending(self):
        self.assertEqual(parse_query("বাংলাদেশের নিউজ")["filters"]["country"], "Bangladesh")

    def test_bangla_country_mixed_with_english(self):
        self.assertEqual(parse_query("কানাডায় Canada attacks")["filters"]["country"], "Canada")

    def test_english_date(self):
        f = parse_query("10 Dec 2026")["filters"]
        self.assertEqual((f["date_from"], f["date_to"]), ("2026-12-10", "2026-12-10"))

    def test_bangla_digits_and_month(self):
        f = parse_query("১০ ডিসেম্বর ২০২৬")["filters"]
        self.assertEqual(f["date_from"], "2026-12-10")

    def test_slash_date_is_day_first(self):
        f = parse_query("10/12/2026")["filters"]
        self.assertEqual(f["date_from"], "2026-12-10")

    def test_month_and_year(self):
        f = parse_query("December 2026")["filters"]
        self.assertEqual((f["date_from"], f["date_to"]), ("2026-12-01", "2026-12-31"))

    def test_day_only_bangla(self):
        self.assertEqual(parse_query("১০ তারিখে")["filters"]["day"], 10)

    def test_email_and_phone(self):
        q = parse_query("test@example.com +8801712345678")
        self.assertEqual(q["filters"]["emails"], ["test@example.com"])
        self.assertEqual(q["filters"]["phones"], ["8801712345678"])

    def test_bank_and_attack_topics(self):
        names = [c[0] for c in parse_query("bank cyberattacks")["concepts"]]
        self.assertIn("bank", names)
        self.assertIn("attack", names)

    def test_bangla_topic(self):
        names = [c[0] for c in parse_query("ব্যাংকে হ্যাক")["concepts"]]
        self.assertIn("bank", names)
        self.assertIn("attack", names)


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db = os.path.join(os.path.dirname(HERE), "search.db")
        if not os.path.exists(db):
            raise unittest.SkipTest("search.db নেই, আগে build_index.py চালান")

    def test_country_results_are_that_country(self):
        r = search("Canada attacks", limit=50)
        self.assertGreater(r["total"], 0)
        for item in r["results"]:
            text = (item["title"] + " " + item["country"]).lower()
            self.assertIn("canad", text)

    def test_date_results_have_that_date(self):
        r = search("10 Dec 2026", limit=50)
        self.assertGreater(r["total"], 0)
        self.assertTrue(all(x["date"] == "2026-12-10" for x in r["results"]))

    def test_unknown_email_is_reported_not_guessed(self):
        r = search("nobody@nowhere.invalid")
        self.assertEqual(r["total"], 0)
        self.assertTrue(any("no such email address" in line for line in r["understood"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
