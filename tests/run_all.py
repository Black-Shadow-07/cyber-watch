"""Run every check: python tests/run_all.py"""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
failed = [t.name for t in sorted(here.glob("test_*.py")) if subprocess.call([sys.executable, str(t)]) != 0]
print("ALL PASSED" if not failed else f"FAILED: {', '.join(failed)}")
sys.exit(1 if failed else 0)
