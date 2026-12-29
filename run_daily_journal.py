"""Daily work journal as a PDF (Jonathan asked 25 Dec 2026).

One PDF a day for his Google Drive folder "Buffett Engine - Daily work": what was read, what the
filings said, the values the engine holds for each company, and what looks wise to do or not do.

Sources (all in the repo, nothing is invented here):
  paper/reads.csv              filings read that day (read_on == date), with scope, summary, effect
  paper/fund/value_checks.csv  latest value range per holding (and any re-check made that day)
  paper/fund/nav.csv           fund value vs benchmarks, if the marks are in the working copy
  paper/reader/today.md        the AI filing reader's daily summary, if it ran
  paper/fund/IMPROVEMENT.md    weekly-log entries dated that day (nightly tests, reading notes)
  paper/daily/notes/<date>.md  the session's own judgement: what is wise to do / not do, open questions
  knowledge/lessons/<date>.md  what the Engine learned about an industry or business; knowledge/ holds the files

Usage: python run_daily_journal.py [YYYY-MM-DD] [--since YYYY-MM-DD] [--lessons-since YYYY-MM-DD]
       python run_daily_journal.py --knowledge OUT.pdf   the whole circle of competence as one PDF
Writes paper/daily/<date>.pdf. --since widens the reads window (e.g. a day the job was skipped).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "paper" / "daily"
NOTES = OUT / "notes"
KNOW = ROOT / "knowledge"
HOLD_CIK = {"SAFE": "1095651", "EGAN": "1066194", "FRPH": "844059", "BL": "1666134"}

ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=17, spaceAfter=6)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=13, spaceBefore=10, spaceAfter=4)
H3 = ParagraphStyle("h3", parent=ss["Heading3"], fontSize=11, spaceBefore=6, spaceAfter=2)
BODY = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9.5, leading=12.5)
SMALL = ParagraphStyle("s", parent=BODY, fontSize=8, leading=10)
BULLET = ParagraphStyle("bl", parent=BODY, leftIndent=14, bulletIndent=2, spaceAfter=2)
GREY = ParagraphStyle("g", parent=SMALL, textColor=colors.grey)


def P(text: str, style=BODY) -> Paragraph:
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), style)


def md_inline(text: str) -> str:
    """Escape, then turn **bold** into <b> and *italic* into <i>; a [link](target) keeps its words."""
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", escape(text)).replace("`", "")
    t = re.sub(r"(?<![*\w])\*(?![*\s])([^*]+?)\*(?!\*)", r"<i>\1</i>", t)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)


def md_block(md: str) -> list:
    """Tiny markdown: headings, bullets, numbered lists, tables, paragraphs."""
    out, para, item, rows = [], [], [], []

    def flush():
        if para:
            out.append(Paragraph(md_inline(" ".join(para)), BODY))
            para.clear()
        if item:
            out.append(Paragraph(md_inline(" ".join(item[1:])), BULLET, bulletText=item[0]))
            item.clear()
        if rows:
            cells = [[Paragraph(md_inline(c.strip()), SMALL) for c in r.strip("|").split("|")] for r in rows
                     if not re.fullmatch(r"[|\s:-]+", r)]
            n = max(len(r) for r in cells)
            cells = [r + [Paragraph("", SMALL)] * (n - len(r)) for r in cells]
            out.extend([table(cells, [7.3 * inch / n] * n), Spacer(1, 6)])
            rows.clear()

    for line in md.splitlines():
        s = line.strip()
        mark = re.match(r"([-*]|\d+\.) +(.*)", s)
        if s.startswith("|"):
            if not rows:
                flush()
            rows.append(s)
        elif not s:
            flush()
        elif s.startswith("## "):
            flush(); out.append(Paragraph(md_inline(s[3:]), H2))
        elif s.startswith("### "):
            flush(); out.append(Paragraph(md_inline(s[4:]), H3))
        elif s.startswith("# "):
            flush(); out.append(Paragraph(md_inline(s[2:]), H1))
        elif mark:
            flush(); item.extend(["•" if mark[1] in "-*" else mark[1], mark[2]])
        elif item:
            item.append(s)
        else:
            if rows:
                flush()
            para.append(s)
    flush()
    return out


def table(rows, widths, header=True, size=SMALL):
    data = [[c if isinstance(c, Paragraph) else P(c, size) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
          ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")))
    t.setStyle(TableStyle(st))
    return t


def load_csv(path: Path) -> list[dict]:
    return list(csv.DictReader(path.open())) if path.exists() else []


MAX_PARSED_ROWS = 15


def reads_section(day: str, since: str) -> list:
    rows = [r for r in load_csv(ROOT / "paper/reads.csv") if since <= r["read_on"] <= day]
    story = [Paragraph("Documents read", H2)]
    if not rows:
        return story + [P("No filings were logged as read in this window.")]
    mine = [r for r in rows if r["reader"] != "ai"]
    ai = [r for r in rows if r["reader"] == "ai"]
    full = sum(r["scope"] == "full" for r in mine)
    parsed = sum(r["scope"] == "parsed" for r in mine)
    part = sum(r["scope"].startswith("partial") for r in mine)
    story.append(P(f"{len(mine)} filings logged by Claude: {full} read in full, {parsed} structured forms parsed "
                   f"(insider and ownership forms read field by field), {part} only partly read (these do not count "
                   f"as read). {len(ai)} more were read by the AI filing reader."))
    story.append(P("'Full' means every document and exhibit in the filing was read. A partial read says what was "
                   "and was not covered.", GREY))
    by_sym: dict[str, list] = {}
    for r in mine:
        by_sym.setdefault(r["symbol"], []).append(r)
    for sym in sorted(by_sym):
        story.append(Paragraph(f"{escape(sym)} ({len(by_sym[sym])})", H3))
        rows_s = by_sym[sym]
        parsed_s = [r for r in rows_s if r["scope"] == "parsed"]
        if len(parsed_s) > MAX_PARSED_ROWS:
            # A first catch-up of a year of insider forms would fill hundreds of pages: count them instead,
            # and still list every open-market buy, the signal worth seeing.
            effects: dict[str, int] = {}
            for r in parsed_s:
                effects[r["effect"] or "no trade signal"] = effects.get(r["effect"] or "no trade signal", 0) + 1
            forms = sorted({r["form"] for r in parsed_s})
            story.append(P(f"{len(parsed_s)} structured forms parsed ({', '.join(forms)}), filed "
                           f"{min(r['filed'] for r in parsed_s)} to {max(r['filed'] for r in parsed_s)}: "
                           + "; ".join(f"{n} {escape(k)}" for k, n in sorted(effects.items(), key=lambda x: -x[1]))
                           + ". Open-market buys are listed below; the rest are in paper/reads.csv."))
            rows_s = [r for r in rows_s if r["scope"] != "parsed" or "buy" in (r["effect"] or "")]
            if not rows_s:
                continue
        tbl = [["Form / filed", "Scope", "Key findings", "Effect on thesis or value"]]
        for r in sorted(rows_s, key=lambda x: x["filed"]):
            tbl.append([Paragraph(f"{escape(r['form'])}<br/>{escape(r['filed'])}<br/>"
                                  f"<font size=6 color='grey'>{escape(r['accession'])}</font>", SMALL),
                        P(r["scope"]), P(r["summary"]), P(r["effect"])])
        story.append(table(tbl, [0.95 * inch, 0.6 * inch, 3.9 * inch, 1.65 * inch]))
    if ai:
        story.append(Paragraph("AI filing reader (first pass)", H3))
        mat = [r for r in ai if "material" in (r["effect"] or "").lower()]
        story.append(P(f"{len(ai)} filings across {len({r['symbol'] for r in ai})} stocks; "
                       f"{len(mat)} labelled material. Its labels are generous, so treat them as a pointer, not a verdict."))
    return story


def values_section(day: str) -> list:
    vc = load_csv(ROOT / "paper/fund/value_checks.csv")
    story = [Paragraph("Valuations the engine holds", H2)]
    if not vc:
        return story + [P("No value checks on file.")]
    latest: dict[str, dict] = {}
    for r in vc:
        if r["date"] <= day:
            latest[r["symbol"]] = r
    tbl = [["Company", "Value low", "Value base", "Price at check", "Checked / read through", "Verdict"]]
    for sym, r in sorted(latest.items()):
        tbl.append([sym, f"${r['value_low']}", f"${r['value_base']}", f"${r['price']}",
                    f"{r['date']} / {r['read_through']}", r["verdict"]])
    story.append(table(tbl, [0.75 * inch, 0.7 * inch, 0.75 * inch, 0.8 * inch, 1.3 * inch, 2.8 * inch]))
    story.append(P("Low value is the price below which the engine is comfortable buying; base value is where it "
                   "sells. Values change only at a review, after the newest filings are read.", GREY))
    for sym, r in sorted(latest.items()):
        story.append(Paragraph(f"<b>{escape(sym)}:</b> {escape(r['note'])}", SMALL))
        story.append(Spacer(1, 3))
    return story


def fund_section(day: str) -> list:
    nav = load_csv(ROOT / "paper/fund/nav.csv")
    rows = [r for r in nav if r["date"] <= day]
    if not rows:
        return [Paragraph("Fund", H2), P("Fund marks were not in the working copy for this date.")]
    last = rows[-1]
    f, s, tb = float(last["fund"]), float(last["SPY"]), float(last["fund_tbills"])
    return [Paragraph("Fund", H2),
            P(f"Close of {last['date']}: fund ${f:,.0f} ({f / 1000 - 100:+.1f}% since 21 Dec 2026); "
              f"SPY ${s:,.0f} ({s / 1000 - 100:+.1f}%); same fund with idle money in T-bills ${tb:,.0f} "
              f"({tb / 1000 - 100:+.1f}%).")]


def log_section(day: str) -> list:
    path = ROOT / "paper/fund/IMPROVEMENT.md"
    if not path.exists():
        return []
    d = dt.date.fromisoformat(day)
    tag = f"- {d.day} {d.strftime('%b')} "
    entries = [l[2:] for l in path.read_text().splitlines() if l.startswith(tag)]
    if not entries:
        return []
    return [Paragraph("Engine work log", H2)] + [P(e) for e in entries]


def knowledge_section(day: str, since: str) -> list:
    """The day's lessons, then the circle of competence as it stands."""
    out = []
    for p in sorted((KNOW / "lessons").glob("*.md")):
        if since <= p.stem <= day:
            out += md_block(p.read_text()) + [Spacer(1, 4)]
    if not out:
        return []
    out = [Paragraph("What the Engine learned", H2)] + out
    circle = KNOW / "CIRCLE.md"
    if circle.exists():
        body = circle.read_text().split("\n", 1)[1]
        out += [Paragraph("Circle of competence", H2)] + md_block(body.replace("\n## ", "\n### "))
    return out


def knowledge_book(out: Path) -> Path:
    """Every industry lesson and company file in one PDF, to read away from the repo."""
    files = [KNOW / "CIRCLE.md", *sorted((KNOW / "industries").glob("*.md")),
             *sorted((KNOW / "companies").glob("*/business.md"))]
    story = []
    for f in files:
        story += ([PageBreak()] if story else []) + md_block(f.read_text())
    story += [Spacer(1, 10), P("Written by an AI for testing the engine on paper; not advice.", GREY)]
    SimpleDocTemplate(str(out), pagesize=letter, leftMargin=0.55 * inch, rightMargin=0.55 * inch,
                      topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                      title="Buffett Engine: circle of competence").build(story, onFirstPage=_footer, onLaterPages=_footer)
    return out


def ai_reader_section() -> list:
    p = ROOT / "paper/reader/today.md"
    if not p.exists():
        return []
    txt = p.read_text().strip().splitlines()[:40]
    return [Paragraph("AI filing reader: latest summary", H2), P("\n".join(txt), SMALL)]


def build(day: str, since: str, lessons_since: str | None = None) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{day}.pdf"
    d = dt.date.fromisoformat(day)
    story = [Paragraph(f"Buffett Engine: daily work, {d.strftime('%A %-d %B %Y')}", H1),
             P("Paper money for testing the engine; not advice.", GREY), Spacer(1, 6)]
    notes = NOTES / f"{day}.md"
    if notes.exists():
        story += md_block(notes.read_text())
    else:
        story.append(P("No judgement notes were written for this day."))
    story += knowledge_section(day, lessons_since or since)
    story += fund_section(day)
    story += values_section(day)
    story += reads_section(day, since)
    story += log_section(day)
    story += ai_reader_section()
    doc = SimpleDocTemplate(str(out), pagesize=letter, leftMargin=0.55 * inch, rightMargin=0.55 * inch,
                            topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                            title=f"Buffett Engine daily work {day}")
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return out


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.grey)
    canvas.drawRightString(letter[0] - 0.55 * inch, 0.35 * inch, f"page {doc.page}")
    canvas.restoreState()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("day", nargs="?", default=str(dt.date.today()))
    ap.add_argument("--since")
    ap.add_argument("--lessons-since")
    ap.add_argument("--knowledge", metavar="OUT.pdf")
    a = ap.parse_args()
    print(knowledge_book(Path(a.knowledge)) if a.knowledge
          else build(a.day, a.since or a.day, a.lessons_since))
