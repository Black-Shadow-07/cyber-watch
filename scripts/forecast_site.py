"""Risk Forecast of the public site: data/incidents.json -> data/forecast.json.

Runs in the collector after each collection. The numbers change little within a day, so the file is made again
only every 3 hours, or when a new day starts (Dhaka time). Use --force to make it now. Standard library only."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cyberwatch.forecast import outlook  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
DHAKA = timezone(timedelta(hours=6))
EVERY = timedelta(hours=3)


def due(path, now):
    try:
        made = datetime.fromisoformat(json.loads(path.read_text(encoding="utf-8"))["made_at"])
        return made.date() != now.date() or not timedelta(0) <= now - made < EVERY
    except (OSError, ValueError, KeyError, TypeError):
        return True


if __name__ == "__main__":
    now, out = datetime.now(DHAKA), DATA / "forecast.json"
    if "--force" in sys.argv or due(out, now):
        r = outlook.write(DATA / "incidents.json", out, now)
        print(f"risk forecast: {r['reports']} reports, {r['complete_days']} full days")
    else:
        print("risk forecast: still fresh")
