"""Run the Risk Forecast once: python scripts/forecast.py (the code lives in scripts/cyberwatch/forecast/)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cyberwatch.forecast.run_forecast import run_safe  # noqa: E402

if __name__ == "__main__":
    result = run_safe()
    if result is None:
        print("Risk forecast failed. See local_data/forecast/forecast-error.log")
        sys.exit(1)
    print("Risk forecast written to local_data/forecast/forecast.json")
