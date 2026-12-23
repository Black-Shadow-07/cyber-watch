"""AI token usage ledger and billing report (PC only).

Every AI call writes one line to local_data/ai_usage.jsonl. That folder is in .gitignore, so usage
and bills never go to GitHub. A line keeps the provider's real token counts when the answer carried
them; otherwise it keeps the rough estimate and says so.
"""
import datetime as dt
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
LEDGER = ROOT / "local_data" / "ai_usage.jsonl"
DHAKA = dt.timezone(dt.timedelta(hours=6))


def record(provider, model, in_tokens, out_tokens, exact, cost_usd, ok=True):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    line = {"at": dt.datetime.now(DHAKA).isoformat(timespec="seconds"), "provider": provider,
            "model": model, "in_tokens": int(in_tokens or 0), "out_tokens": int(out_tokens or 0),
            "exact": bool(exact), "cost_usd": round(float(cost_usd or 0), 6), "ok": bool(ok)}
    with LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


def _lines():
    if not LEDGER.exists():
        return []
    out = []
    for raw in LEDGER.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(raw))
        except ValueError:
            pass
    return out


def summary(start, end):
    """start/end: dates (inclusive, Dhaka). Returns per-model rows and the grand total."""
    by_model = {}
    for r in _lines():
        day = dt.datetime.fromisoformat(r["at"]).astimezone(DHAKA).date()
        if not (start <= day <= end):
            continue
        m = by_model.setdefault(r["model"], {"model": r["model"], "calls": 0, "in": 0, "out": 0,
                                              "cost": 0.0, "exact_calls": 0})
        m["calls"] += 1
        m["in"] += r["in_tokens"]
        m["out"] += r["out_tokens"]
        m["cost"] += r["cost_usd"]
        m["exact_calls"] += 1 if r["exact"] else 0
    rows = sorted(by_model.values(), key=lambda x: -x["cost"])
    total = round(sum(x["cost"] for x in rows), 4)
    return rows, total


def report_pdf(start, end, path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    rows, total = summary(start, end)
    st = getSampleStyleSheet()
    body = [Paragraph("Cyber Watch - AI usage and bill", st["Title"]),
            Paragraph(f"Period: {start:%d %b %Y} to {end:%d %b %Y} (Dhaka time)", st["Normal"]),
            Paragraph(f"Generated: {dt.datetime.now(DHAKA):%d %b %Y, %H:%M} (Dhaka)", st["Normal"]),
            Spacer(1, 12)]
    data = [["Model", "Calls", "Input tokens", "Output tokens", "Cost (USD)", "Basis"]]
    for x in rows:
        basis = "exact" if x["exact_calls"] == x["calls"] else (
            "mixed" if x["exact_calls"] else "estimated")
        data.append([x["model"], x["calls"], f"{x['in']:,}", f"{x['out']:,}", f"${x['cost']:.4f}", basis])
    if not rows:
        data.append(["No AI calls in this period", "", "", "", "", ""])
    data.append(["TOTAL", sum(x["calls"] for x in rows), f"{sum(x['in'] for x in rows):,}",
                 f"{sum(x['out'] for x in rows):,}", f"${total:.4f}", ""])
    t = Table(data, repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334e7d")),
                           ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                           ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                           ("FONTSIZE", (0, 0), (-1, -1), 9)]))
    body += [t, Spacer(1, 12),
             Paragraph("Exact = token counts returned by the provider. Estimated = roughly 4 characters per "
                       "token, used only for calls made before exact counting was added.", st["Normal"])]
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=40, rightMargin=40,
                      topMargin=40, bottomMargin=40).build(body)
    return total


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--from", dest="start", required=True)
    p.add_argument("--to", dest="end", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    total = report_pdf(dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end), a.out)
    print(f"wrote {a.out}, total ${total:.4f}")
