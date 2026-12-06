"""Render a review paper (paper.json from the upsc-question-framer skill) as two PDFs.

    python render_pdf.py paper.json --out-dir out/

Writes <date>-<cycle>-paper.pdf (questions + answer grid, no answers) and
<date>-<cycle>-answer-key.pdf (answers, explanations, traps, Mains outlines).
Needs reportlab (pip install reportlab).
"""
import argparse
import json
import os
import sys
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from reportlab.lib.fonts import addMapping
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

LETTERS = "abcd"


def _register_unicode_font():
    """Use DejaVu Sans when installed so symbols like ↔ and → print; otherwise fall back to Helvetica."""
    for folder in ("/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/Library/Fonts", "C:/Windows/Fonts"):
        regular, bold = os.path.join(folder, "DejaVuSans.ttf"), os.path.join(folder, "DejaVuSans-Bold.ttf")
        if os.path.exists(regular) and os.path.exists(bold):
            pdfmetrics.registerFont(TTFont("DejaVu", regular))
            pdfmetrics.registerFont(TTFont("DejaVu-Bold", bold))
            addMapping("DejaVu", 0, 0, "DejaVu")
            addMapping("DejaVu", 1, 0, "DejaVu-Bold")
            addMapping("DejaVu", 0, 1, "DejaVu")
            addMapping("DejaVu", 1, 1, "DejaVu-Bold")
            return "DejaVu", "DejaVu-Bold"
    return None, None


FONT, FONT_BOLD = _register_unicode_font()
FALLBACK = {"↔": "<->", "→": "->", "←": "<-", "✓": "v", "×": "x", "–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"'}


def clean(text):
    text = str(text or "")
    if not FONT:
        for char, plain in FALLBACK.items():
            text = text.replace(char, plain)
    return text
FORMAT_LABELS = {
    "direct": "Single answer", "two-statement": "Two statements", "statement-select": "Pick the statements",
    "how-many-statements": "How many correct", "how-many-items": "How many of the above",
    "statement-I-II": "Statement-I / II", "statement-I-II-III": "Statement-I / II / III", "pair-matching": "Pair matching",
    "match-list": "List-I / List-II", "assertion-reason": "Assertion-Reason", "ordering": "Ordering",
    "cross-topic": "Cross-topic",
}
ROMAN = ["I", "II", "III", "IV"]
SHAPES = {"describe": "describe: facts and features, no verdict", "analyse": "analyse: parts, links, more than one side",
          "judge": "judge: both sides with evidence, then a verdict", "compare": "compare: side by side, ideally a table"}
FRAMES = {"plain": "single issue", "two-part": "two parts: separate headings, equal words",
          "current-hook": "current development", "no-directive": "no directive word", "data-based": "data or report based"}
CYCLE_LABELS = {"weekly": "Weekly review", "biweekly": "Bi-weekly review", "monthly": "Monthly review",
                "quarterly": "Quarterly review"}

base = getSampleStyleSheet()
STYLES = {
    "title": ParagraphStyle("title", parent=base["Title"], fontSize=17, spaceAfter=4),
    "sub": ParagraphStyle("sub", parent=base["Normal"], fontSize=9, textColor=colors.HexColor("#555555"), alignment=TA_CENTER),
    "h2": ParagraphStyle("h2", parent=base["Heading2"], fontSize=13, spaceBefore=10, spaceAfter=6),
    "body": ParagraphStyle("body", parent=base["Normal"], fontSize=10, leading=13.5),
    "q": ParagraphStyle("q", parent=base["Normal"], fontSize=10, leading=13.5, spaceBefore=6),
    "item": ParagraphStyle("item", parent=base["Normal"], fontSize=10, leading=13.5, leftIndent=14),
    "opt": ParagraphStyle("opt", parent=base["Normal"], fontSize=10, leading=13.5, leftIndent=14),
    "meta": ParagraphStyle("meta", parent=base["Normal"], fontSize=8, textColor=colors.HexColor("#777777"), leftIndent=14),
    "key": ParagraphStyle("key", parent=base["Normal"], fontSize=9.5, leading=12.5, leftIndent=14),
}


if FONT:
    for _style in STYLES.values():
        _style.fontName = FONT_BOLD if _style.name in ("title", "h2") else FONT


def p(text, style="body"):
    return Paragraph(escape(clean(text)).replace("\n", "<br/>"), STYLES[style])


def rich(html, style="body"):
    return Paragraph(clean(html), STYLES[style])


def header(paper, kind):
    label = paper.get("title") or CYCLE_LABELS.get(paper.get("cycle"), "Review")
    window = paper.get("window") or {}
    sub = " · ".join(x for x in [paper.get("date"), f"covers {window.get('from')} to {window.get('to')}" if window else ""] if x)
    return [p(f"{label}: {kind}", "title"), p(sub, "sub"), Spacer(1, 6 * mm)]


def mcq_block(q, with_key=False):
    flow = [rich(f"<b>{q.get('n')}.</b> {escape(q.get('stem') or '')}", "q")]
    labelled = str(q.get("format") or "").startswith("statement-I")
    for i, statement in enumerate(q.get("statements") or [], 1):
        label = f"Statement-{ROMAN[i - 1]}:" if labelled and i <= len(ROMAN) else f"{i}."
        flow.append(p(f"{label} {statement}", "item"))
    pairs = q.get("pairs") or []
    if pairs and q.get("format") == "match-list":
        # List-I is lettered A, B, C...; List-II is numbered; each row of `pairs` is [List-I item, List-II item].
        rows = [[rich("<b>List-I</b>"), rich("<b>List-II</b>")]]
        rows += [[p(f"{chr(65 + i)}. {left}"), p(f"{i + 1}. {right}")] for i, (left, right) in enumerate(pairs)]
        table = Table(rows, colWidths=[78 * mm, 78 * mm], hAlign="LEFT")
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 4)]))
        flow += [Spacer(1, 2), table]
    elif pairs:
        rows = [[p(f"{i}. {left}"), p(right)] for i, (left, right) in enumerate(pairs, 1)]
        table = Table(rows, colWidths=[78 * mm, 78 * mm], hAlign="LEFT")
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 4)]))
        flow += [Spacer(1, 2), table]
    if q.get("question"):
        flow.append(p(q["question"], "item"))
    for letter, option in zip(LETTERS, q.get("options") or []):
        flow.append(p(f"({letter}) {option}", "opt"))
    if with_key:
        flow.append(rich(f"<b>Answer: ({escape(str(q.get('answer', '?')))})</b>", "key"))
        for label, field in (("Why", "explanation"), ("Trap", "trap"), ("Source", "source"), ("Fix in notes", "notesCheck")):
            if q.get(field):
                flow.append(rich(f"<b>{label}:</b> {escape(str(q[field]))}", "key"))
    meta = " · ".join(x for x in [q.get("topic"), FORMAT_LABELS.get(q.get("format"), q.get("format")), q.get("difficulty")] if x)
    flow.append(p(meta, "meta"))
    return KeepTogether(flow)


def answer_grid(count):
    """An OMR-style grid: question number and four bubbles, five columns."""
    cells = [f"{n}.  (a) (b) (c) (d)" for n in range(1, count + 1)]
    cols = 4
    rows = [cells[i:i + cols] + [""] * (cols - len(cells[i:i + cols])) for i in range(0, len(cells), cols)]
    table = Table(rows, colWidths=[44 * mm] * cols, hAlign="LEFT")
    table.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 8.5), ("FONTNAME", (0, 0), (-1, -1), FONT or "Helvetica"), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey)]))
    return table


def mains_block(q, with_key=False):
    head = f"<b>{q.get('n')}.</b> {escape(q.get('question') or '')}"
    flow = [rich(head, "q"),
            p(f"{q.get('marks')} marks · {q.get('words')} words · {q.get('paper') or ''} · {q.get('topic') or ''}"
              + (" · cross-topic" if q.get("crossTopic") else "")
              + (f" · tracker topic: {', '.join(q['topicIds'])}" if q.get("topicIds") else ""), "meta")]
    outline = q.get("outline") or {}
    if with_key and (q.get("directiveGroup") or q.get("frame")):
        directive = q.get("directive") or "no directive word: answer as Critically examine"
        shape = SHAPES.get(q.get("directiveGroup"), "")
        frame = FRAMES.get(q.get("frame"), "")
        flow.append(rich(f"<b>Directive:</b> {escape(directive)}" + (f" ({escape(shape)})" if shape else "")
                         + (f" · <b>Frame:</b> {escape(frame)}" if frame else ""), "key"))
    if with_key and outline:
        if outline.get("structure"):
            flow.append(rich(f"<b>Structure:</b> {escape(str(outline['structure']))}", "key"))
        for label, field in (("Demand", "demand"), ("Intro", "intro")):
            if outline.get(field):
                flow.append(rich(f"<b>{label}:</b> {escape(str(outline[field]))}", "key"))
        if outline.get("body"):
            flow.append(rich("<b>Body:</b>", "key"))
            flow += [p(f"• {point}", "key") for point in outline["body"]]
        if outline.get("examples"):
            flow.append(rich("<b>Examples / data:</b> " + escape("; ".join(map(str, outline["examples"]))), "key"))
        for label, field in (("Way forward", "wayForward"), ("Conclusion", "conclusion")):
            if outline.get(field):
                flow.append(rich(f"<b>{label}:</b> {escape(str(outline[field]))}", "key"))
    return KeepTogether(flow)


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont(FONT or "Helvetica", 8)
    canvas.setFillColor(colors.grey)
    canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc.page}")
    canvas.drawString(15 * mm, 10 * mm, doc.title)
    canvas.restoreState()


def build(paper, path, with_key):
    kind = "answer key" if with_key else "question paper"
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title=f"{paper.get('title') or 'Review'} · {paper.get('date', '')} · {kind}")
    flow = header(paper, kind)
    prelims, mains = paper.get("prelims") or [], paper.get("mains") or []
    if not with_key:
        minutes = round(len(prelims) * 1.2 + sum(7 if m.get("marks") == 10 else 11 for m in mains))
        lines = list(paper.get("instructions") or [])
        if prelims:
            lines.insert(0, f"Prelims: {len(prelims)} questions, about {round(len(prelims) * 1.2)} minutes. 2 marks each; one-third of the marks are deducted for a wrong answer.")
        if mains:
            lines.insert(1 if prelims else 0, f"Mains: {len(mains)} questions, {sum(m.get('marks', 0) for m in mains)} marks. 10-markers in 150 words (7 min), 15-markers in 250 words (11 min).")
        lines.append(f"Total writing time: about {minutes} minutes. Answer key in the separate PDF: open it only after you finish.")
        flow += [p(f"• {line}") for line in lines] + [Spacer(1, 4 * mm)]
    if prelims:
        flow.append(p("Part A · Prelims", "h2"))
        flow += [mcq_block(q, with_key) for q in prelims]
        if with_key:
            flow += [Spacer(1, 4 * mm), p("Answer summary", "h2"),
                     p("   ".join(f"{q.get('n')}-{q.get('answer')}" for q in prelims))]
        else:
            flow += [Spacer(1, 4 * mm), p("Answer grid", "h2"), answer_grid(len(prelims))]
    if mains:
        if prelims:
            flow.append(PageBreak())
        flow.append(p("Part B · Mains", "h2"))
        flow += [mains_block(q, with_key) for q in mains]
    if with_key and paper.get("notesChecklist"):
        flow += [p("After the paper: check your notes for", "h2")] + [p(f"• {x}") for x in paper["notesChecklist"]]
    doc.build(flow, onFirstPage=footer, onLaterPages=footer)


def validate(paper):
    problems = []
    for q in paper.get("prelims") or []:
        if len(q.get("options") or []) != 4:
            problems.append(f"Prelims {q.get('n')}: needs 4 options")
        if str(q.get("answer", "")).lower() not in LETTERS:
            problems.append(f"Prelims {q.get('n')}: answer must be a, b, c or d")
    for q in paper.get("mains") or []:
        if q.get("marks") not in (10, 15, 20, 125):
            problems.append(f"Mains {q.get('n')}: unusual marks {q.get('marks')}")
    fmts = [q.get("format") for q in paper.get("prelims") or []]
    # A warm-up paper reprints official PYQs as UPSC set them, so their format mix is not ours to balance.
    if paper.get("mode") != "pyq-warmup" and len(fmts) >= 10 and max(fmts.count(f) for f in set(fmts)) > 0.4 * len(fmts):
        problems.append("Prelims: one format is over 40% of the paper; follow formatSlots from the plan")
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("paper")
    parser.add_argument("--out-dir", default=".")
    args = parser.parse_args()
    with open(args.paper, encoding="utf-8") as handle:
        paper = json.load(handle)
    problems = validate(paper)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        sys.exit(1)
    os.makedirs(args.out_dir, exist_ok=True)
    stem = f"{paper.get('date', 'review')}-{paper.get('cycle', 'review')}"
    paths = [os.path.join(args.out_dir, f"{stem}-paper.pdf"), os.path.join(args.out_dir, f"{stem}-answer-key.pdf")]
    build(paper, paths[0], with_key=False)
    build(paper, paths[1], with_key=True)
    print("\n".join(paths))


if __name__ == "__main__":
    main()
