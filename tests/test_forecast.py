"""Risk Forecast of the public site: made from the card file, with the standard library only."""
import json, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import forecast_site as fs
from cyberwatch.forecast import outlook

bad = []
def ok(name, cond):
    if not cond: bad.append(name); print("FAIL", name)

now = datetime(2026, 12, 24, 15, 0, tzinfo=fs.DHAKA)
cards = [{"date": (now - timedelta(days=d)).strftime("%d %b %Y"), "title": f"Bank number {d}-{n} hit by data breach", "target": "Bank",
          "country": "Bangladesh" if n == 0 else "Japan", "impact": "", "group": "", "attacker": "", "sources": [f"https://a.com/{d}/{n}"]}
         for d in range(0, 14) for n in range(4)]
d = Path(tempfile.mkdtemp())
(d / "incidents.json").write_text(json.dumps({"incidents": cards + [dict(cards[9])] + [{"date": None, "title": "no date"}]}))
ok("first time", fs.due(d / "f.json", now))
r = outlook.write(d / "incidents.json", d / "f.json", now)
w = r["windows"]["7"]
ok("seven days of four a day", w["total"]["point"] == 28)
ok("kind and target", w["types"][0]["name"] == "Data breach & leak" and w["sectors"][0]["name"] == "Bank & finance")
ok("Bangladesh", w["bangladesh"]["point"] == 7)
ok("link kept", r["items"][0]["link"].startswith("https://a.com/"))
ok("fresh for 3 hours", not fs.due(d / "f.json", now + timedelta(hours=2)) and fs.due(d / "f.json", now + timedelta(hours=3)))
ok("new day", fs.due(d / "f.json", now + timedelta(hours=9, minutes=1)))
print("forecast: all passed" if not bad else f"forecast: {len(bad)} failed")
sys.exit(1 if bad else 0)
