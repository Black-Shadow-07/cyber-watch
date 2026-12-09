"""Run one collection: python scripts/collect.py (the code lives in scripts/cyberwatch/)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cyberwatch.collect import main  # noqa: E402

if __name__ == "__main__":
    main()
