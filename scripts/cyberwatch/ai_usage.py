"""AI token usage ledger and billing report.

Every AI call writes one line to local_data/ai_usage.jsonl. That folder is git-ignored: the raw
ledger stays on the PC. The bill PDF (reports/ai-bill.pdf) is made from it and holds totals only
(no keys, no raw call lines), so it is kept in the PC folder and in git.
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


def first_day():
    """Earliest date in the ledger (Dhaka), or None when nothing has been logged yet."""
    days = [dt.datetime.fromisoformat(r["at"]).astimezone(DHAKA).date() for r in _lines() if r.get("at")]
    return min(days) if days else None


def summary(start, end):
    """start/end: dates (inclusive, Dhaka). Returns per-model rows and the grand total."""
    by_model = {}
    for r in _lines():
        day = dt.datetime.fromisoformat(r["at"]).astimezone(DHAKA).date()
        if not (start <= day <= end):
            continue
        m = by_model.setdefault(r["model"], {"provider": r["provider"], "model": r["model"], "calls": 0,
                                              "in": 0, "out": 0, "cost": 0.0, "exact_calls": 0})
        if not r.get("carry_over"):  # one-off total of earlier usage, not a call
            m["calls"] += 1
            m["exact_calls"] += 1 if r["exact"] else 0
        m["in"] += r["in_tokens"]
        m["out"] += r["out_tokens"]
        m["cost"] += r["cost_usd"]
    rows = sorted(by_model.values(), key=lambda x: -x["cost"])
    total = round(sum(x["cost"] for x in rows), 4)
    return rows, total


SERVICE_NAMES = {
    "custom": "Other AI (custom)",
    "earlier": "Earlier usage (before 23 Dec 2026, estimated total)",
    "claude": "Claude (Anthropic)",
    "openai": "OpenAI",
    "gemini": "Google Gemini",
    "translator": "Paid Translator",
    "twitter": "Twitter/X API",
}
NAVY = "#1e2b47"
BAND = "#334e7d"


def report_pdf(start, end, path):
    """English-only bill. A service appears only if it has usage in the period (so it can be shown later)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    rows, total = summary(start, end)
    st = getSampleStyleSheet()
    title = ParagraphStyle("t", parent=st["Title"], textColor=colors.HexColor(NAVY), fontSize=20, spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=st["Heading2"], textColor=colors.HexColor(NAVY), spaceBefore=10)
    small = ParagraphStyle("s", parent=st["Normal"], fontSize=8.5, textColor=colors.HexColor("#444444"))

    def on_page(canvas, doc):
        w, h = A4
        canvas.saveState()
        canvas.setFillColor(colors.HexColor(NAVY))
        canvas.rect(0, h - 46, w, 46, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 13)
        canvas.drawString(40, h - 29, "Cyber Watch")
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(w - 40, h - 29, "AI Usage Bill")
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.setFont("Helvetica", 8)
        canvas.drawString(40, 24, "Cyber Watch - AI usage bill")
        canvas.drawRightString(w - 40, 24, f"Page {doc.page}")
        canvas.restoreState()

    body = [Paragraph("AI Usage Bill", title),
            Paragraph(f"<b>Period:</b> {start:%d %b %Y} to {end:%d %b %Y} (Dhaka time)", st["Normal"]),
            Paragraph(f"<b>Generated:</b> {dt.datetime.now(DHAKA):%d %b %Y, %H:%M} (Dhaka)", st["Normal"]),
            Spacer(1, 6)]

    grouped = {}
    for x in rows:
        grouped.setdefault(x["provider"], []).append(x)
    if not grouped:
        body.append(Paragraph("No AI usage in this period.", st["Normal"]))
    for prov in [p for p in SERVICE_NAMES if p in grouped] + [p for p in grouped if p not in SERVICE_NAMES]:
        items = grouped[prov]
        body.append(Paragraph(SERVICE_NAMES.get(prov, prov), h2))
        data = [["Model", "Calls", "Input tokens", "Output tokens", "Cost (USD)", "Basis"]]
        for x in items:
            basis = "estimated" if x["calls"] == 0 else "exact" if x["exact_calls"] == x["calls"] else ("mixed" if x["exact_calls"] else "estimated")
            data.append([x["model"], x["calls"], f"{x['in']:,}", f"{x['out']:,}", f"${x['cost']:.4f}", basis])
        sub = sum(x["cost"] for x in items)
        data.append(["Subtotal", sum(x["calls"] for x in items), f"{sum(x['in'] for x in items):,}",
                     f"{sum(x['out'] for x in items):,}", f"${sub:.4f}", ""])
        t = Table(data, repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(BAND)),
                               ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                               ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c2d6")),
                               ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                               ("FONTSIZE", (0, 0), (-1, -1), 8.5)]))
        body.append(t)

    body += [Spacer(1, 14),
             Table([["GRAND TOTAL", f"${total:.4f} USD"]], colWidths=[300, 175],
                   style=TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(NAVY)),
                                     ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                                     ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                                     ("FONTSIZE", (0, 0), (-1, -1), 11),
                                     ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                                     ("TOPPADDING", (0, 0), (-1, -1), 8),
                                     ("BOTTOMPADDING", (0, 0), (-1, -1), 8)])),
             Spacer(1, 12),
             Paragraph("<b>Note.</b> Exact = token counts reported by the provider. Estimated = about 4 characters "
                       "per token, used for calls made before exact counting was added. Services with no usage "
                       "in the period are not listed. Earlier usage is one total taken from the Settings counter, because "
                       "individual calls before 23 Dec 2026 were not logged.", small)]
    SimpleDocTemplate(str(path), pagesize=A4, leftMargin=40, rightMargin=40,
                      topMargin=64, bottomMargin=44).build(body, onFirstPage=on_page, onLaterPages=on_page)
    return total


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--from", dest="start", required=True)
    p.add_argument("--to", dest="end", required=True)
    p.add_argument("--out", default=str(ROOT / "reports" / "ai-bill.pdf"))
    a = p.parse_args()
    total = report_pdf(dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end), a.out)
    print(f"wrote {a.out}, total ${total:.4f}")
