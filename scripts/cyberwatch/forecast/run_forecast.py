"""Risk Forecast, Phase 1 (data, forecasts, backtest). Writes local_data/forecast/forecast.json.

Called automatically after each collection run (see collect hook). It only reads the database,
and it never raises to the caller: a failure is logged and the collector carries on.
Run by hand:  py -3.15 -m cyberwatch.forecast.run_forecast   (from scripts/)
"""
import json
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import backtest, data, models

SITE_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = SITE_ROOT / "data" / "cyberwatch.db"
OUT_PATH = SITE_ROOT / "local_data" / "forecast" / "forecast.json"
DHAKA = timezone(timedelta(hours=6))


def _level_shift(total):
    """Compare the last 16 days with the 60 days before them. A big jump is flagged, not corrected."""
    if len(total) < 80:
        return None
    before = float(total.iloc[-76:-16].mean()) or 1e-6
    recent = float(total.iloc[-16:].mean())
    ratio = recent / before
    return {"ratio": round(ratio, 2), "flag": ratio > 3 or ratio < 1 / 3,
            "before_mean_per_day": round(before, 1), "recent_mean_per_day": round(recent, 1)}


def run(db_path: Path = DB_PATH, out_path: Path = OUT_PATH) -> dict:
    df = data.load_incidents(db_path)
    daily = data.daily_counts(df)
    shift = _level_shift(daily.total)
    caveats = [
        "Forecasts are probabilities and ranges, not certainties.",
        "A severe incident is flagged by agency names in the title, target or attacker (see data.py).",
    ]
    if shift and shift["flag"]:
        caveats.append(f"Daily incident count changed sharply recently (ratio {shift['ratio']}). "
                       "Check the cause before trusting the forecast.")
    result = {
        "made_at": datetime.now(DHAKA).isoformat(timespec="seconds"),
        "data": {
            "incidents_with_date": int(len(df)),
            "days": int(len(daily)),
            "from": str(daily.index.min().date()) if len(daily) else None,
            "to": str(daily.index.max().date()) if len(daily) else None,
            "severe_total": int(df["severe"].sum()) if len(df) else 0,
            "level_shift": shift,
        },
        "total_forecast": {"7": models.ets_total(daily["total"], 7), "30": models.ets_total(daily["total"], 30)},
        "severe_forecast": {"7": models.nb_severe(daily["severe"], 7), "30": models.nb_severe(daily["severe"], 30)},
        "backtest_total": {"7": backtest.backtest_total(daily, 7), "30": backtest.backtest_total(daily, 30)},
        "caveats": caveats,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    tmp.replace(out_path)
    return result


def run_safe(db_path: Path = DB_PATH, out_path: Path = OUT_PATH):
    """For the collector: any error is written to a log line and returns None."""
    try:
        return run(db_path, out_path)
    except Exception:
        log = out_path.parent / "forecast-error.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(datetime.now(DHAKA).isoformat(timespec="seconds") + "\n" + traceback.format_exc() + "\n")
        return None


if __name__ == "__main__":
    res = run_safe()
    if res is None:
        print("Forecast failed. See forecast-error.log")
        sys.exit(1)
    print(json.dumps(res["backtest_total"], ensure_ascii=False, indent=2))
