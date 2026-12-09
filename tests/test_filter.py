"""Measure the headline classifier against labelled real headlines.

Run: python tests/test_filter.py [-v]   (or all tests: python tests/run_all.py)
Each case in filter_cases.json is [headline, expected kind, where it came from].
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cyberwatch import classify as C  # noqa: E402

cases = json.loads((Path(__file__).parent / "filter_cases.json").read_text(encoding="utf-8"))
verbose = "-v" in sys.argv


def old(t):
    return "incident" if C.is_attack(t) else ""


def report(name, fn):
    conf = Counter()
    wrong = []
    for title, want, src in cases:
        got = fn(title)
        conf[(want, got)] += 1
        if got != want:
            wrong.append((want, got or "drop", title))
    kept_inc = conf[("incident", "incident")]
    all_inc = sum(v for (w, _), v in conf.items() if w == "incident")
    shown = sum(v for (_, g), v in conf.items() if g == "incident")
    recall = kept_inc / all_inc
    precision = kept_inc / shown if shown else 0
    adv_ok = conf[("advisory", "advisory")]
    adv_all = sum(v for (w, _), v in conf.items() if w == "advisory")
    exact = sum(v for (w, g), v in conf.items() if w == g or (w == "drop" and g == ""))
    print(f"{name}: incidents kept {kept_inc}/{all_inc} ({recall:.0%}), precision {precision:.0%}, "
          f"advisories {adv_ok}/{adv_all}, all labels right {exact}/{len(cases)}")
    if verbose:
        for w, g, t in wrong:
            if not (w == "drop" and g == "drop"):
                print(f"   want {w:8} got {g:8} | {t[:95]}")
    return recall, precision


if __name__ == "__main__":
    report("old filter", old)
    r, p = report("new filter", C.classify_headline)
    sys.exit(0 if r >= 0.9 and p >= 0.9 else 1)
