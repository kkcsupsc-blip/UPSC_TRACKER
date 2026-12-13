#!/usr/bin/env python3
"""Render evaluation JSON(s) to one PDF and write each <name>-tracker.json (not with --no-tracker).
Usage: SKILL.md section 7. Needs: pip install reportlab"""
import json, os, re, sys, glob, datetime
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, String, Line, Polygon, Ellipse, Circle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

# ---------- fonts (DejaVu if present so Rs/₹, ±, → etc. render) ----------
BASE, BOLD = "Helvetica", "Helvetica-Bold"
def _find(name):
    for d in ["/usr/share/fonts", "/Library/Fonts", "/System/Library/Fonts",
              os.path.expanduser("~/Library/Fonts"), "C:/Windows/Fonts"]:
        hits = glob.glob(os.path.join(d, "**", name), recursive=True)
        if hits:
            return hits[0]
r, b = _find("DejaVuSans.ttf"), _find("DejaVuSans-Bold.ttf")
if r and b:
    pdfmetrics.registerFont(TTFont("DV", r)); pdfmetrics.registerFont(TTFont("DVB", b))
    BASE, BOLD = "DV", "DVB"
    from reportlab.lib.fonts import addMapping
    addMapping("DV", 0, 0, "DV"); addMapping("DV", 1, 0, "DVB")
    addMapping("DV", 0, 1, "DV"); addMapping("DV", 1, 1, "DVB")

NAVY = colors.HexColor("#1f3a5f"); TEAL = colors.HexColor("#2a7f62")
AMBER = colors.HexColor("#b7791f"); RED = colors.HexColor("#b83232")
LIGHT = colors.HexColor("#eef2f7"); GRID = colors.HexColor("#c9d2de")

ss = getSampleStyleSheet()
S = {
    "title": ParagraphStyle("t", parent=ss["Title"], fontName=BOLD, fontSize=18, textColor=NAVY, spaceAfter=2),
    "sub": ParagraphStyle("s", fontName=BASE, fontSize=9, textColor=colors.grey, alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName=BOLD, fontSize=13, textColor=NAVY, spaceBefore=10, spaceAfter=5),
    "h2": ParagraphStyle("h2", fontName=BOLD, fontSize=11, textColor=TEAL, spaceBefore=6, spaceAfter=3),
    "body": ParagraphStyle("b", fontName=BASE, fontSize=9.5, leading=13.5, spaceAfter=3),
    "small": ParagraphStyle("sm", fontName=BASE, fontSize=8.5, leading=11.5),
    "smallb": ParagraphStyle("smb", fontName=BOLD, fontSize=8.5, leading=11.5),
    "bullet": ParagraphStyle("bl", fontName=BASE, fontSize=9.5, leading=13.5, leftIndent=12, bulletIndent=2, bulletFontName=BASE, spaceAfter=2),
    "sbullet": ParagraphStyle("sbl", fontName=BASE, fontSize=8.5, leading=11.5, leftIndent=12, bulletIndent=2, bulletFontName=BASE, spaceAfter=1),
    "box": ParagraphStyle("box", fontName=BASE, fontSize=7, leading=8.5, alignment=TA_CENTER),
    "big": ParagraphStyle("big", fontName=BOLD, fontSize=26, textColor=NAVY, alignment=TA_CENTER, leading=30),
    "model": ParagraphStyle("m", fontName=BASE, fontSize=9.5, leading=14, spaceAfter=4),
}

RUBRIC = [("Demand of the question", 4), ("Structure", 2), ("Content coverage", 5), ("Examples and data", 3),
          ("Analysis", 3), ("Conclusion", 2), ("Presentation and word limit", 1)]
PAPERS = ["GS Paper I", "GS Paper II", "GS Paper III", "GS Paper IV", "Sociology Paper I", "Sociology Paper II", "Essay"]

def validate(d):
    """Return a list of problems; empty means the tracker can import it."""
    errs = []
    m, sc = d.get("meta") or {}, d.get("score") or {}
    for k in ("question", "max_marks", "word_limit", "topic", "paper", "date"):
        if m.get(k) in (None, ""):
            errs.append(f"meta.{k} is missing")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(m.get("date", ""))):
        errs.append("meta.date must be YYYY-MM-DD")
    if not any(str(m.get("paper", "")).startswith(p) for p in PAPERS):
        errs.append(f"meta.paper must start with one of {PAPERS}")
    if not isinstance(sc.get("awarded"), (int, float)):
        errs.append("score.awarded must be a number")
    elif isinstance(m.get("max_marks"), (int, float)) and not 0 <= sc["awarded"] <= m["max_marks"]:
        errs.append("score.awarded must be between 0 and meta.max_marks")
    rows = {r.get("parameter"): r for r in d.get("rubric") or []}
    for name, pts in RUBRIC:
        r = rows.get(name)
        if not r:
            errs.append(f'rubric row "{name}" is missing (use this exact name)')
        elif r.get("out_of") != pts or not 0 <= r.get("score", -1) <= pts:
            errs.append(f'rubric "{name}": out_of must be {pts} and score 0..{pts}')
    for g in d.get("gaps") or []:
        if not isinstance(g, dict) or not g.get("issue") or not g.get("fix"):
            errs.append("each gap needs issue, why and fix"); break
    dc = d.get("directive_check") or {}
    for k in ("asked", "demands", "answer_reads_like", "note"):
        if not dc.get(k):
            errs.append(f"directive_check.{k} is missing")
    errs += check_flow(dc.get("flow"), "directive_check.flow")
    limit = m.get("word_limit") if isinstance(m.get("word_limit"), (int, float)) else None
    fam = family(dc.get("asked") or m.get("directive"), m)
    errs += check_shape(fam, dc.get("flow"), "directive_check.flow")
    bank = d.get("keyword_bank") or []
    if fam is not None and not 8 <= len(bank) <= 25:
        errs.append("keyword_bank needs 8-25 UPSC terms for this topic (section 5a)")
    errs += check_reading(d.get("question_reading"))
    mas = d.get("model_answers") or []
    if fam is not None and not any(v.get("visual") for v in mas):
        errs.append("add a diagrammatic model answer (a model_answers entry with visual; section 5d)")
    for n, v in enumerate(mas, start=1):
        txt = full_text(v)
        if limit and word_count(txt) > 1.1 * limit:
            errs.append(f"model_answers[{n}]: {word_count(txt)} words (diagram labels included), over the {limit}-word limit")
        errs += check_visual(v, f"model_answers[{n}]")
        errs += check_points(txt, fam, limit, f"model_answers[{n}]", v.get("points_note"), bool(v.get("visual")))
        errs += check_keywords(txt, bank, f"model_answers[{n}]")
    errs += check_skim(d.get("skim_test"))
    errs += check_fallback(d.get("fallback"), fam, dc.get("asked"))
    alts = d.get("other_directives") or []
    if not 3 <= len(alts) <= 4:
        errs.append("other_directives needs 3 or 4 entries")
    for n, a in enumerate(alts, start=1):
        if not isinstance(a, dict) or any(not a.get(k) for k in ("directive", "question", "shape", "what_changes", "model_answer")):
            errs.append(f"other_directives[{n}] needs directive, question, shape, what_changes, model_answer"); continue
        if dc.get("asked") and a["directive"].strip().lower() == str(dc["asked"]).strip().lower():
            errs.append(f'other_directives repeats the asked directive "{a["directive"]}"')
        words = word_count(a["model_answer"])
        if limit and words > 1.1 * limit:
            errs.append(f'other_directives "{a["directive"]}": model answer is {words} words, over the {limit}-word limit')
        errs += check_flow(a.get("flow"), f'other_directives "{a["directive"]}".flow')
        afam = family(a["directive"], m)
        errs += check_shape(afam, a.get("flow"), f'other_directives "{a["directive"]}".flow')
        errs += check_points(a["model_answer"], afam, limit, f'other_directives "{a["directive"]}"', a.get("points_note"))
        errs += check_keywords(a["model_answer"], d.get("keyword_bank") or [], f'other_directives "{a["directive"]}"')
    return errs

def word_count(text):
    return len(re.findall(r"[^\s|•*:-]+", str(text)))

ROLES = {  # role → (fill colour, legend label)
    "intro": ("#dbe7f5", "Intro"), "body": ("#e6f2ec", "Main body"), "other_side": ("#fbe9d0", "Other side / limits"),
    "verdict": ("#f6d6d6", "Verdict / judgement"), "table": ("#ece4f6", "Comparison table"),
    "conclusion": ("#e2e5ea", "Conclusion / way forward"),
}

def check_flow(flow, label):
    if not isinstance(flow, list) or len(flow) < 3:
        return [f"{label} needs at least 3 parts"]
    for p in flow:
        if not isinstance(p, dict) or not p.get("part") or p.get("role") not in ROLES or not isinstance(p.get("words"), (int, float)) or p["words"] <= 0:
            return [f"{label}: each part needs part, role (one of {list(ROLES)}) and words > 0"]
    return []

# ---------- examiner-ready model answers: directive families, point budget, skim stats ----------
# family → (directive words that select it, two-sided?, one-line shape). Order matters: first match wins.
FAMILIES = [
    ("judge", ("critically", "evaluate", "assess", "appraise", "review"), True,
     "Both sides, tilted to the stronger one (more points there), then a verdict"),
    ("measure", ("to what extent", "how far", "do you agree", "justify"), True,
     "Stance up front, points for it, fewer points on its limits, stance restated"),
    ("comment", ("comment",), True, "Stance first, reasons, a short counterpoint, conclusion"),
    ("compare", ("compare", "contrast", "distinguish", "differentiate", "bring out the relationship", "difference"), False,
     "A comparison table (or matched points), then common ground or significance"),
    ("examine", ("examine",), False, "Evidence grouped by aspect (causes, effects, implications), ending in a one-line judgement"),
    ("discuss", ("discuss", "analyse", "analyze", "account for"), False,
     "Several dimensions, each a heading with its points; no for-and-against split needed"),
    ("explain", ("explain", "elucidate", "describe", "enumerate", "highlight", "outline", "what are", "what is", "list",
                 "identify", "trace", "illustrate", "suggest", "state"), False,
     "A clean list of points under headings; no limits section, no verdict"),
]
TWO_SIDED = {f for f, _, two, _ in FAMILIES if two}
# Body points (not counting intro and conclusion lines) a topper fits into the word limit: (minimum, maximum).
POINT_BUDGET = {150: (8, 11), 200: (10, 13), 250: (11, 15)}  # body points + way-forward points
# Families whose answers end in a "Way forward" heading with real reform points (not one closing line).
WAY_FORWARD = {"judge", "measure", "comment", "discuss", "examine"}
WF_RE = re.compile(r"way forward|way ahead", re.I)
# A point counts as anchored when it names something checkable: a number or year, an Article or section,
# a case, an Act, committee, report, index or scheme, or an institution's acronym.
ANCHOR_RE = re.compile(r"\d|\bArt(icle|\.)|\bs\.\s?\d|\bv\.\s|\b(Act|Committee|Commission|Report|Court|Council|Index|"
                       r"Survey|Scheme|Programme|Mission|Policy|Bill|Rules|Constitution|Schedule|Budget|Code|Summit|Bench)\b|\b[A-Z]{2,}s?\b")

def family(directive, meta=None):
    """Directive text → family name, or None where the point budget does not apply (essay, ethics case study)."""
    meta = meta or {}
    if str(meta.get("paper", "")).startswith("Essay") or "case study" in str(directive).lower():
        return None
    if str(meta.get("paper", "")).startswith("GS Paper IV") and meta.get("max_marks") == 20:
        return None
    t = " " + str(directive or "").lower() + " "
    for name, words, _, _ in FAMILIES:
        if any(w in t for w in words):
            return name
    return "judge"  # no directive at all is treated as critically examine (section 1)

def budget(limit):
    if not isinstance(limit, (int, float)) or limit > 400:
        return None
    return POINT_BUDGET[min(POINT_BUDGET, key=lambda k: abs(k - limit))]

POINT_RE = re.compile(r"^\s*(?:[•▪◦*-]|\(?\d{1,2}[.)])\s+")
HEAD_RE = re.compile(r"^\*\*[^*]+\*\*:?$")

def skim_stats(text):
    """What a 10-second skim picks up in an answer: headings, body points (bullets or table rows) and how many
    points open with a **bold keyword**. A table's header row is not a point."""
    sections, heads, cur, prev_row, keywords = [], 0, None, False, []
    for line in str(text).split("\n"):
        s = line.strip()
        if not s:
            prev_row = False; continue
        if re.fullmatch(r"\|?[\s:|-]+\|?", s):
            continue  # markdown separator row
        if HEAD_RE.match(s):
            heads += 1; cur = [s.strip("*: "), 0, 0, 0, 0]; sections.append(cur); prev_row = False; continue
        is_row = s.startswith("|")
        if is_row and not prev_row:
            prev_row = True; continue  # header row
        prev_row = is_row
        if POINT_RE.match(s) or is_row:
            if cur is None:
                cur = ["Table" if is_row else "Points", 0, 0, 0, 0]; sections.append(cur)
            cur[1] += 1
            body = POINT_RE.sub("", s, count=1)
            if is_row or body.startswith("**"):
                cur[2] += 1
            if not is_row:
                lead = re.match(r"^\*\*([^*]+)\*\*", body)
                if lead:
                    keywords.append(lead.group(1).strip(" :"))
                cur[4] += 1  # anchors are counted on bullet points; table rows are compared features
                if ANCHOR_RE.search(re.sub(r"^\*\*[^*]*\*\*", "", body)):
                    cur[3] += 1
    return {"headings": heads, "points": sum(x[1] for x in sections), "bold_led": sum(x[2] for x in sections),
            "anchored": sum(x[3] for x in sections), "bullets": sum(x[4] for x in sections),
            "way_forward": sum(x[1] for x in sections if WF_RE.search(x[0])),
            "split": [(x[0], x[1]) for x in sections if x[1]], "keywords": keywords}

# ---------- diagrammatic model answers ----------
DIAGRAM_MARK = "[[diagram]]"
VISUAL_TYPES = ("split", "hub", "flow")

def visual_items(vis):
    if not isinstance(vis, dict):
        return []
    if vis.get("type") == "split":
        return list((vis.get("left") or {}).get("items") or []) + list((vis.get("right") or {}).get("items") or [])
    return list(vis.get("items") or [])

def full_text(v, key="answer"):
    """The answer with its diagram expanded into one point per box, for word, point, anchor and keyword checks."""
    text = str(v.get(key, ""))
    vis = v.get("visual")
    if vis and DIAGRAM_MARK in text:
        lines = ["**Diagram**"] + [f'• **{i.get("k", "")}:** {i.get("t", "")}' for i in visual_items(vis)]
        for extra in (vis.get("center"), vis.get("bottom"), (vis.get("left") or {}).get("title"), (vis.get("right") or {}).get("title")):
            if extra:
                lines.append(str(extra))
        text = text.replace(DIAGRAM_MARK, "\n".join(lines))
    return text

def check_visual(v, label):
    vis = v.get("visual")
    if not vis:
        return []
    if vis.get("type") not in VISUAL_TYPES:
        return [f"{label}: visual.type must be one of {VISUAL_TYPES}"]
    if DIAGRAM_MARK not in str(v.get("answer", v.get("model_answer", ""))):
        return [f"{label}: put {DIAGRAM_MARK} on its own line where the diagram goes"]
    items = visual_items(vis)
    if not 3 <= len(items) <= 8 or any(not isinstance(i, dict) or not i.get("k") or not i.get("t") for i in items):
        return [f"{label}: a diagram needs 3-8 boxes, each with k (keyword) and t (anchor, a few words)"]
    if vis["type"] == "split" and not ((vis.get("left") or {}).get("title") and (vis.get("right") or {}).get("title")):
        return [f"{label}: a split diagram needs left.title and right.title"]
    if vis["type"] == "hub" and not vis.get("center"):
        return [f"{label}: a hub diagram needs a center"]
    return []

def check_keywords(text, bank, label):
    """Bold keywords should be UPSC terms from the topic's keyword bank, not fact labels."""
    kws = skim_stats(text)["keywords"]
    if not kws or not bank:
        return []
    norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()
    b = [norm(x) for x in bank]
    hit = [k for k in kws if any(norm(k) and (norm(k) in x or x in norm(k)) for x in b)]
    if len(hit) < (2 / 3) * len(kws):
        miss = [k for k in kws if k not in hit][:6]
        return [f"{label}: only {len(hit)} of {len(kws)} bold keywords are in keyword_bank (e.g. not: {', '.join(miss)}); "
                f"lead with UPSC terms, or add the term to the bank if it is one"]
    return []

def check_points(text, fam, limit, label, note=None, visual=False):
    """A model answer must carry the point count a topper fits into the word limit, each point led by a bold keyword."""
    b = budget(limit)
    if fam is None or b is None:
        return []
    if fam == "compare":
        b = (b[0] - 1, b[1])  # a table row carries more than a bullet
    st, errs = skim_stats(text), []
    if st["points"] < b[0] and not note:
        errs.append(f"{label}: {st['points']} body points; a {limit}-word answer needs {b[0]}-{b[1]} short, distinct points "
                    f"(or set points_note to say why this question has fewer)")
    floor = 0.5 if visual else 0.55 if fam == "compare" else 0.7  # tables and diagrams hold fewer words than the space they take
    if isinstance(limit, (int, float)) and word_count(text) < floor * limit:
        errs.append(f"{label}: {word_count(text)} words is too far under the {limit}-word limit; deepen the points")
    if st["points"] > b[1] + 2:
        errs.append(f"{label}: {st['points']} points is more than {b[1]} + 2; merge points that say the same thing")
    if st["bullets"] and st["anchored"] < (2 / 3) * st["bullets"]:
        errs.append(f"{label}: only {st['anchored']} of {st['bullets']} points carry a checkable anchor (Article, section, case, "
                    f"Act, committee, report, scheme, data); aim for two in three, verified facts only")
    if fam in WAY_FORWARD and st["way_forward"] < 2:
        errs.append(f'{label}: a {fam} answer needs a "Way forward" heading with at least 2 concrete reform points')
    if st["points"] and st["bold_led"] < 0.75 * st["points"]:
        errs.append(f"{label}: only {st['bold_led']} of {st['points']} points start with a **bold keyword**")
    return errs

def check_shape(fam, flow, label):
    """The answer shape must follow the directive's family, so every question does not get the same template."""
    if fam is None or not isinstance(flow, list) or not all(isinstance(p, dict) for p in flow):
        return []
    words = {}
    for p in flow:
        words[p.get("role")] = words.get(p.get("role"), 0) + (p.get("words") or 0)
    if fam in TWO_SIDED:
        if not words.get("other_side"):
            return [f"{label}: a {fam} directive needs an other_side part (the weaker side still gets points)"]
        if words["other_side"] >= words.get("body", 0):
            return [f"{label}: tilt the answer: the stronger side (body) needs more words than other_side"]
    if fam == "explain" and (words.get("other_side") or words.get("verdict")):
        return [f"{label}: an explain/enumerate answer is a clean list: no other_side or verdict part"]
    if fam == "compare" and not words.get("table"):
        return [f"{label}: a compare/distinguish answer needs a table part"]
    return []

READING_KEYS = ("statement_type", "lean", "key_terms", "core_demand", "intro_tone")

def check_reading(r):
    if not isinstance(r, dict) or any(not r.get(k) for k in READING_KEYS):
        return [f"question_reading needs {', '.join(READING_KEYS)} (section 1b)"]
    if r["lean"] not in ("positive", "negative", "neutral", "mixed"):
        return ["question_reading.lean must be positive, negative, neutral or mixed"]
    return []

SKIM_CHECKS = ["Directive shape at a glance", "Point density", "Keywords up front", "Visible anchors", "Opening and closing lines"]

def check_skim(sk):
    if not isinstance(sk, dict):
        return ["skim_test is missing (section 5b)"]
    errs, rows = [], {c.get("check"): c for c in sk.get("checks") or [] if isinstance(c, dict)}
    for name in SKIM_CHECKS:
        c = rows.get(name)
        if not c or not isinstance(c.get("score"), (int, float)) or not 0 <= c["score"] <= 2 or not c.get("note"):
            errs.append(f'skim_test check "{name}" needs score 0..2 and a note')
    if not errs and abs(sum(rows[n]["score"] for n in SKIM_CHECKS) - (sk.get("score") or -1)) > 1e-9:
        errs.append("skim_test.score must be the sum of the five checks")
    if not sk.get("examiner_sees") or not sk.get("fix"):
        errs.append("skim_test needs examiner_sees and fix")
    return errs

def check_fallback(fb, fam, asked):
    if fam in TWO_SIDED:
        if not isinstance(fb, dict) or not fb.get("stronger_side") or len(fb.get("extend_with") or []) < 2 \
                or not 1 <= len(fb.get("safe_points") or []) <= 2:
            return [f'"{asked}" is two-sided: fallback needs stronger_side, 2-3 extend_with and 1-2 safe_points (section 5c)']
    elif fb:
        return [f'fallback is only for two-sided directives; leave it out for "{asked}"']
    return []

TRACKER_SCHEMA = "upsc-mains-tracker/v2"
META_KEYS = ("paper", "topic", "topic_id", "date", "question", "max_marks", "word_limit", "words_written", "directive")

def tracker_json(d):
    """Only the fields the tracker's Mains import reads (mains.parse_evaluation)."""
    m, sc = d["meta"], d["score"]
    out = {"schema": TRACKER_SCHEMA,
           "meta": {k: m[k] for k in META_KEYS if m.get(k) not in (None, "", "(optional)")},
           "score": {k: sc[k] for k in ("awarded", "band", "verdict") if sc.get(k) not in (None, "")},
           "rubric": [{"parameter": r["parameter"], "score": r["score"], "out_of": r["out_of"]} for r in d["rubric"]],
           "strengths": list(d.get("strengths") or [])[:4],
           "gaps": [{"issue": g["issue"], "fix": g["fix"]} for g in (d.get("gaps") or [])][:5],
           "directive_check": {k: d["directive_check"][k] for k in ("asked", "answer_reads_like")}}
    url = d.get("reportUrl") or m.get("report_url")
    if url and re.match(r"^(https?://|/view/)", str(url)):
        out["reportUrl"] = url
    return out

def check_tracker(t):
    """The same limits the tracker's import applies, so a file that passes here imports cleanly."""
    errs, m = [], t["meta"]
    if not 0 < m["max_marks"] <= 250:
        errs.append("meta.max_marks must be between 1 and 250")
    if len(str(m.get("question", ""))) > 2000:
        errs.append("meta.question is over 2000 characters")
    if len(str(t["score"].get("verdict", ""))) > 1000:
        errs.append("score.verdict is over 1000 characters (the tracker keeps the first 1000)")
    if len(str(m.get("directive", ""))) > 300:
        errs.append("meta.directive is over 300 characters")
    for v in [m["max_marks"], t["score"]["awarded"]] + [r["score"] for r in t["rubric"]]:
        if abs(v * 2 - round(v * 2)) > 1e-9:
            errs.append("marks and rubric scores must be in half-mark steps"); break
    return errs

def tracker_path(full_path):
    base = re.sub(r"(-full|-evaluation)?\.json$", "", full_path)
    return base + "-tracker.json"

def nice_date(v):
    try:
        return datetime.date.fromisoformat(str(v)).strftime("%d %b %Y")
    except ValueError:
        return str(v)

def P(t, st="body"):
    return Paragraph(fmt(t), S[st])

def fmt(t):
    """Escape text, then allow **bold** markup."""
    t = escape(str(t))
    parts = t.split("**")
    return "".join(f"<b>{p}</b>" if i % 2 else p for i, p in enumerate(parts)).replace("\n", "<br/>")

def answer_flow(text, st="model", visual=None):
    """Model-answer text → flowables. A paragraph made of | a | b | lines becomes a real table; [[diagram]] draws the visual."""
    out = []
    for para in str(text).split("\n\n"):
        if para.strip() == DIAGRAM_MARK and visual:
            out += [Spacer(1, 2), draw_visual(visual), Spacer(1, 4)]
            continue
        lines = [l.strip() for l in para.strip().split("\n") if l.strip()]
        if len(lines) >= 2 and all(l.startswith("|") for l in lines):
            rows = [[c.strip() for c in l.strip("|").split("|")] for l in lines if not re.fullmatch(r"\|?[\s:|-]+\|?", l)]
            ncol = max(2, max(len(r) for r in rows))
            rows = [r + [""] * (ncol - len(r)) for r in rows]
            data = [[P(f"**{c}**" if i == 0 else c, "small") for c in r] for i, r in enumerate(rows)]
            first = 30 * mm if ncol > 2 else 40 * mm
            t = Table(data, colWidths=[first] + [(166 * mm - first) / (ncol - 1)] * (ncol - 1), repeatRows=1)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, GRID), ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
            out += [t, Spacer(1, 4)]
        else:
            out.append(Paragraph(fmt(para), S[st]))
    return out

def bullets(items, st="bullet", mark="•"):
    return [Paragraph(fmt(i), S[st], bulletText=mark) for i in items]

def colour_for(pct):
    return TEAL if pct >= 0.6 else AMBER if pct >= 0.4 else RED

def boxed(flow, bg=LIGHT):
    t = Table([[flow]], colWidths=[174 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.5, GRID),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t

def story(d):
    st = []
    m = d["meta"]; sc = d["score"]
    st.append(Paragraph("UPSC Mains Answer Evaluation", S["title"]))
    st.append(Paragraph(fmt(f'{m.get("paper","")} · {m.get("topic","")}{" · Answer by " + m["candidate"] if m.get("candidate") else ""} · Evaluated {nice_date(m.get("date",""))}'), S["sub"]))
    st.append(Spacer(1, 8))

    # Question block
    q = [P("**Question**"), P(m["question"]),
         P(f'**Max marks:** {m["max_marks"]}   **Word limit:** {m["word_limit"]}   '
           f'**Words written:** {m.get("words_written","-")}   **Directive:** {m.get("directive","-")}', "small")]
    st.append(boxed(q)); st.append(Spacer(1, 6))
    if d.get("question_reading"):
        r = d["question_reading"]
        body = [P("**How to read this question**"),
                P(f'**Type:** {r["statement_type"]}   **Lean:** {r["lean"]}', "small"),
                P("**Key terms to echo in headings:** " + ", ".join(r["key_terms"]), "small"),
                P(f'**What it really asks:** {r["core_demand"]}', "small"),
                P(f'**Tone of the introduction:** {r["intro_tone"]}', "small")]
        if r.get("trap"):
            body.append(P(f'**Trap:** {r["trap"]}', "small"))
        st.append(boxed(body, colors.HexColor("#eef6fb"))); st.append(Spacer(1, 6))

    # Directive check: what was asked vs what the answer read like
    dc = d["directive_check"]
    hit = str(dc["answer_reads_like"]).strip().lower() == str(dc["asked"]).strip().lower()
    st.append(boxed([Paragraph(f'{fmt("**Directive check:** Asked **" + dc["asked"] + "**  →  your answer reads like ")}'
                               f'<font color="{(TEAL if hit else RED).hexval()}"><b>{escape(str(dc["answer_reads_like"]))}</b></font>', S["body"]),
                     P(f'**{dc["asked"]} demands:** {dc["demands"]}', "small"), P(dc["note"], "small")],
                    colors.HexColor("#f0f7f3") if hit else colors.HexColor("#fbf1f1")))
    st.append(Spacer(1, 8))

    # Score card
    pct = sc["awarded"] / float(m["max_marks"])
    score = Paragraph(f'<font color="{colour_for(pct).hexval()}">{sc["awarded"]:g}</font>'
                      f'<font size="13" color="#666666"> / {m["max_marks"]}</font>', S["big"])
    band = [P(f'**Band:** {sc["band"]}'), P(f'**Likely UPSC range:** {sc.get("upsc_range","-")}'),
            P(f'**Topper benchmark:** {sc.get("topper_benchmark","-")}'), P(sc.get("verdict", ""), "small")]
    card = Table([[score, band]], colWidths=[50 * mm, 124 * mm])
    card.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BOX", (0, 0), (-1, -1), 0.8, NAVY),
                              ("LINEAFTER", (0, 0), (0, 0), 0.5, GRID), ("BACKGROUND", (0, 0), (0, 0), LIGHT),
                              ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    st.append(card)
    st.append(Spacer(1, 6))
    st += skim_box(d)

    # Rubric table
    st.append(Paragraph("Rubric breakdown", S["h1"]))
    rows = [[P("**Parameter**", "smallb"), P("**Score**", "smallb"), P("**What the examiner saw**", "smallb")]]
    styles = [("GRID", (0, 0), (-1, -1), 0.4, GRID), ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
              ("VALIGN", (0, 0), (-1, -1), "TOP")]
    for i, rr in enumerate(d["rubric"], start=1):
        p = rr["score"] / float(rr["out_of"])
        rows.append([P(f'**{rr["parameter"]}**', "small"),
                     Paragraph(f'<font color="{colour_for(p).hexval()}"><b>{rr["score"]:g} / {rr["out_of"]:g}</b></font>', S["small"]),
                     P(rr["comment"], "small")])
    t = Table(rows, colWidths=[42 * mm, 20 * mm, 112 * mm], repeatRows=1)
    t.setStyle(TableStyle(styles)); st.append(t)
    if d.get("marks_logic"):
        st.append(Spacer(1, 3)); st.append(P(f'**How the marks were set:** {d["marks_logic"]}', "small"))

    # Strengths / gaps
    st.append(Paragraph("What worked", S["h1"])); st += bullets(d.get("strengths", []), mark="✓")
    st.append(Paragraph("What is missing (fix in this order)", S["h1"]))
    for i, g in enumerate(d.get("gaps", []), start=1):
        st.append(KeepTogether([P(f'**{i}. {g["issue"]}**'), P(f'Why it costs marks: {g["why"]}', "small"),
                                P(f'**Fix:** {g["fix"]}', "small"), Spacer(1, 4)]))

    if d.get("line_feedback"):
        st.append(Paragraph("Line-by-line notes", S["h2"]))
        rows = [[P("**You wrote**", "smallb"), P("**Better**", "smallb")]]
        for lf in d["line_feedback"]:
            rows.append([P(f'“{lf["original"]}”', "small"), P(lf["better"], "small")])
        t = Table(rows, colWidths=[80 * mm, 94 * mm])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, GRID), ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        st.append(t)

    # Action plan
    st.append(Paragraph("Your action plan for the next answer", S["h1"]))
    st += bullets(d.get("action_plan", []), mark="→")
    if d.get("value_add"):
        st.append(Paragraph("Value-add bank for this topic", S["h2"]))
        st += bullets(d["value_add"])
    if d.get("keyword_bank"):
        st.append(Paragraph("UPSC keyword bank for this topic", S["h2"]))
        st.append(P("Open points with these terms; the examiner's eye is trained on them. " + " · ".join(f"**{k}**" for k in d["keyword_bank"]), "small"))

    # Model answers
    for i, v in enumerate(d.get("model_answers", []), start=1):
        st.append(PageBreak())
        st.append(Paragraph(fmt(f'Model answer {i}: {v["approach"]}'), S["h1"]))
        st.append(P(f'~{word_count(full_text(v))} words · {points_line(full_text(v))} · Target score: {v.get("target_score","")}', "small"))
        st.append(Spacer(1, 4))
        st.append(boxed(answer_flow(v["answer"], visual=v.get("visual")), colors.white))
        st.append(Paragraph("Why this approach works", S["h2"])); st += bullets(v.get("why_it_works", []))
        if v.get("use_when"):
            st.append(P(f'**Use this variant when:** {v["use_when"]}', "small"))
        if v.get("diagram"):
            st.append(P(f'**Diagram / flowchart to draw:** {v["diagram"]}', "small"))
    if d.get("fallback"):
        st += fallback_box(d["fallback"], dc["asked"])

    # Same question, other directives
    st.append(PageBreak())
    st.append(Paragraph("Same question, other directives", S["h1"]))
    st.append(P(f'The knowledge stays the same; the shape changes. You were asked to **{dc["asked"]}**. Below, the same topic is '
                f'framed the way UPSC could ask it with other directive words, each with a model answer. First, the shapes side by side '
                f'(box width = share of words):', "small"))
    if d.get("pyq_pattern"):
        st.append(Spacer(1, 3))
        st.append(P(f'**How UPSC has asked this topic before:** {d["pyq_pattern"]}', "small"))
    st.append(Spacer(1, 4))
    st.append(shape_diagram([(f'{dc["asked"]} (asked)', dc["flow"])] + [(a["directive"], a["flow"]) for a in d["other_directives"]]))
    st.append(Spacer(1, 4))
    st.append(legend())
    for n, a in enumerate(d["other_directives"], start=1):
        st.append(PageBreak())
        head = [Paragraph(fmt(f'Version {n}: {a["directive"]}'), S["h2"]),
                boxed([P(f'**Q.** {a["question"]}')] + ([P(f'**UPSC has asked it this way:** {a["pyq"]}', "small")] if a.get("pyq") else []) +
                      [P(f'**Shape:** {a["shape"]}', "small"),
                       P(f'**What changes from your version:** {a["what_changes"]}', "small")]),
                Spacer(1, 4), shape_diagram([(a["directive"], a["flow"])]), Spacer(1, 4)]
        words = word_count(a["model_answer"])
        paras = [P(f'**Model answer** (~{words} words · {points_line(a["model_answer"])})', "small")] + answer_flow(a["model_answer"])
        st.append(KeepTogether(head + paras[:2]))
        st += paras[2:]
    return st

def points_line(text):
    s = skim_stats(text)
    split = " · ".join(f"{h} {n}" for h, n in s["split"]) if len(s["split"]) > 1 else ""
    return (f'**{s["points"]} points**' + (f' ({split})' if split else "") +
            f' · {s["bold_led"]}/{s["points"]} open with a bold keyword · {s["anchored"]}/{s["bullets"]} bullets anchored')

def skim_box(d):
    """The 10-second skim test: what an examiner picks up before reading a single sentence in full."""
    sk = d["skim_test"]
    head = Paragraph(f'<font color="{colour_for(sk["score"] / 10.0).hexval()}"><b>{sk["score"]:g}</b></font>'
                     f'<font size="10" color="#666666"> / 10</font>', S["big"])
    rows = [[P("**10-second skim test**", "smallb"), P("**Score**", "smallb"), P("**What the examiner's eye catches**", "smallb")]]
    for c in sorted(sk["checks"], key=lambda c: SKIM_CHECKS.index(c["check"]) if c["check"] in SKIM_CHECKS else 9):
        rows.append([P(c["check"], "small"),
                     Paragraph(f'<font color="{colour_for(c["score"] / 2.0).hexval()}"><b>{c["score"]:g} / 2</b></font>', S["small"]),
                     P(c["note"], "small")])
    t = Table(rows, colWidths=[38 * mm, 17 * mm, 89 * mm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, GRID), ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    outer = Table([[head, t]], colWidths=[28 * mm, 146 * mm])
    outer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    sees = "; ".join(sk["examiner_sees"]) if isinstance(sk["examiner_sees"], list) else sk["examiner_sees"]
    mine = skim_stats(d.get("answer_text", ""))
    model = skim_stats(full_text(d["model_answers"][0])) if d.get("model_answers") else None
    comp = (f'**Side by side:** this answer shows {mine["headings"]} headings, {mine["points"]} points, {mine["bold_led"]} led by a bold keyword'
            + (f'; model answer 1 shows {model["headings"]} headings, {model["points"]} points ({model["way_forward"]} on the way forward), '
               f'{model["bold_led"]} led by a bold keyword, {model["anchored"]} of {model["bullets"]} bullets anchored.' if model else "."))
    body = [outer, Spacer(1, 3), P(f'**In 10 seconds the examiner sees:** {sees}', "small")]
    if mine["points"] or mine["headings"]:
        body.append(P(comp, "small"))
    body.append(P(f'**Skim fix:** {sk["fix"]}', "small"))
    return [KeepTogether(boxed(body, colors.HexColor("#f7f5ee")))]

def fallback_box(fb, asked):
    body = [Paragraph(fmt(f"If one side is weak in the exam (fallback for {asked})"), S["h2"]),
            P(f'Lean on the side you know: **{fb["stronger_side"]}**. Add these to it:', "small")]
    body += bullets(fb["extend_with"], "sbullet", "+")
    body.append(P("Then keep the other side alive with 1 or 2 safe points that hold for almost any version of this question:", "small"))
    body += bullets(fb["safe_points"], "sbullet", "•")
    body.append(P(fb.get("note") or "Never drop a side: two one-line points on the weaker side keep the marks for the directive.", "small"))
    return [Spacer(1, 6), KeepTogether(boxed(body, colors.HexColor("#fdf6ea")))]

def _wrap(text, font, size, width):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if stringWidth(trial, font, size) <= width or not cur:
            cur = trial
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines

def _arrow(dr, x1, y1, x2, y2, col="#55657a"):
    import math
    dr.add(Line(x1, y1, x2, y2, strokeColor=colors.HexColor(col), strokeWidth=0.9))
    a = math.atan2(y2 - y1, x2 - x1); L = 5
    dr.add(Polygon([x2, y2, x2 - L * math.cos(a - 0.4), y2 - L * math.sin(a - 0.4), x2 - L * math.cos(a + 0.4), y2 - L * math.sin(a + 0.4)],
                   fillColor=colors.HexColor(col), strokeColor=colors.HexColor(col)))

TONE = {"good": ("#e3f3ea", "#2a7f62"), "bad": ("#fdf0dc", "#b7791f"), "neutral": ("#eef2f7", "#55657a")}

def _text_block(k, t, width, ks=7.6, ts=6.8):
    lines = [(l, BOLD, ks) for l in _wrap(k, BOLD, ks, width)] + [(l, BASE, ts) for l in _wrap(t, BASE, ts, width)] if t else \
            [(l, BOLD, ks) for l in _wrap(k, BOLD, ks, width)]
    return lines, sum(s + 1.8 for _, _, s in lines)

def _draw_lines(dr, cx, top, lines, col="#1b2a3a"):
    y = top
    for line, f, s in lines:
        y -= s
        dr.add(String(cx, y, line, fontName=f, fontSize=s, textAnchor="middle", fillColor=colors.HexColor(col)))
        y -= 1.8
    return y

def _oval(dr, cx, cy, rx, ry, k, t, fill, edge, width=0.9):
    """A circled enclosure, as toppers draw by hand: keyword in bold, anchor below it."""
    dr.add(Ellipse(cx, cy, rx, ry, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor(edge), strokeWidth=width))
    lines, h = _text_block(k, t, rx * 1.45)
    _draw_lines(dr, cx, cy + h / 2 + 1, lines)

def _oval_size(k, t, rx):
    _, h = _text_block(k, t, rx * 1.45)
    return max(17, h / 2 + 8)

def _edge_point(cx, cy, rx, ry, tx, ty):
    """Where the line from an ellipse's centre towards (tx, ty) leaves the ellipse."""
    import math
    a = math.atan2((ty - cy) / ry, (tx - cx) / rx)
    return cx + rx * math.cos(a), cy + ry * math.sin(a)

def draw_visual(vis):
    """Draw a topper-style diagram with circled enclosures: split (two circles into a verdict oval),
    hub (a centre circle ringed by keyword ovals) or flow (ovals joined by arrows)."""
    import math
    W = 160 * mm
    kind = vis["type"]
    if kind == "split":
        L, R = vis["left"], vis["right"]
        def need(side, r):
            h = 0
            for i in side["items"]:
                h += _text_block(i["k"], i["t"], r * 1.25)[1] + 4
            return h + 14
        r = 70
        while r < 112 and max(need(L, r), need(R, r)) > r * 1.62:
            r += 3
        bottom_ry = 15 if vis.get("bottom") else 0
        H = 2 * r + 14 + (2 * bottom_ry + 26 if bottom_ry else 0)
        dr = Drawing(W, H)
        cy = H - r - 4
        centres = ((W / 2 - r - 8, L, "#e3f3ea", "#2a7f62"), (W / 2 + r + 8, R, "#fdf0dc", "#b7791f"))
        for cx, side, fill, edge in centres:
            dr.add(Circle(cx, cy, r, fillColor=colors.HexColor(fill), strokeColor=colors.HexColor(edge), strokeWidth=1.2))
            body = need(side, r)
            top = cy + body / 2
            tl, _ = _text_block(side["title"], "", r * 1.2, ks=8.4)
            y = _draw_lines(dr, cx, top + 2, tl, edge) - 3
            for i in side["items"]:
                lines, h = _text_block(i["k"], i["t"], r * 1.25)
                y = _draw_lines(dr, cx, y, lines) - 4
        if bottom_ry:
            vrx = W * 0.3; vcx = W / 2; vcy = bottom_ry + 3
            for cx, _, _, _ in centres:
                sx, sy = _edge_point(cx, cy, r, r, vcx, vcy)
                ex, ey = _edge_point(vcx, vcy, vrx, bottom_ry, cx, cy)
                _arrow(dr, sx, sy, ex, ey)
            _oval(dr, vcx, vcy, vrx, bottom_ry, vis["bottom"], "", "#dbe7f5", "#1f3a5f", 1.2)
        return dr
    if kind == "hub":
        items = vis["items"]; n = len(items)
        orx = 62
        ory = max(_oval_size(i["k"], i["t"], orx) for i in items)
        crx = 50
        cry = max(30, _oval_size(vis["center"], vis.get("center_note", ""), crx))
        Rx, Ry = W / 2 - orx - 3, max(cry + ory + 30, 96)
        H = 2 * Ry + 2 * ory + 8
        dr = Drawing(W, H)
        cx, cy = W / 2, H / 2
        pos = []
        for j, i in enumerate(items):
            a = math.pi / 2 - 2 * math.pi * j / n
            pos.append((cx + Rx * math.cos(a), cy + Ry * math.sin(a)))
        for (x, y) in pos:
            sx, sy = _edge_point(cx, cy, crx, cry, x, y)
            ex, ey = _edge_point(x, y, orx, ory, cx, cy)
            dr.add(Line(sx, sy, ex, ey, strokeColor=colors.HexColor("#55657a"), strokeWidth=0.9))
        for (x, y), i in zip(pos, items):
            _oval(dr, x, y, orx, ory, i["k"], i["t"], *TONE.get(i.get("tone"), ("#e6f2ec", "#2a7f62")))
        _oval(dr, cx, cy, crx, cry, vis["center"], vis.get("center_note", ""), "#dbe7f5", "#1f3a5f", 1.4)
        return dr
    # flow: ovals in rows of up to 4, joined by arrows
    items = vis["items"]; per = 4 if len(items) > 4 else len(items)
    gap = 14; rx = (W - gap * (per - 1)) / per / 2
    rows = [items[i:i + per] for i in range(0, len(items), per)]
    rys = [max(_oval_size(i["k"], i["t"], rx) for i in r) for r in rows]
    bottom_ry = 13 if vis.get("bottom") else 0
    H = sum(2 * ry + 18 for ry in rys) + (2 * bottom_ry + 6 if bottom_ry else 0)
    dr = Drawing(W, H)
    y = H; prev = None
    for r, (row, ry) in enumerate(zip(rows, rys)):
        y -= ry + 2
        for c, i in enumerate(row):
            x = rx + c * (2 * rx + gap)
            if prev:
                px, py, pry = prev
                sx, sy = _edge_point(px, py, rx, pry, x, y)
                ex, ey = _edge_point(x, y, rx, ry, px, py)
                _arrow(dr, sx, sy, ex, ey)
            prev = (x, y, ry)
        y -= ry + 16
    y = H
    for r, (row, ry) in enumerate(zip(rows, rys)):
        y -= ry + 2
        for c, i in enumerate(row):
            x = rx + c * (2 * rx + gap)
            _oval(dr, x, y, rx, ry, i["k"], i["t"], *TONE.get(i.get("tone"), ("#e6f2ec", "#2a7f62") if r % 2 == 0 else ("#ece4f6", "#6b4fa0")))
        y -= ry + 16
    if bottom_ry:
        _oval(dr, W / 2, bottom_ry + 3, W * 0.36, bottom_ry, vis["bottom"], "", "#dbe7f5", "#1f3a5f", 1.2)
    return dr

def shape_diagram(rows):
    """Each row: a directive and its answer flow as coloured boxes, width proportional to words."""
    label_w, bar_w, min_w = 32 * mm, 142 * mm, 13 * mm
    out = []
    for label, flow in rows:
        total = float(sum(p["words"] for p in flow))
        widths = [max(min_w, bar_w * p["words"] / total) for p in flow]
        scale = bar_w / sum(widths)
        widths = [w * scale for w in widths]
        cells = [Paragraph(f'{escape(str(p["part"]))}<br/><font size="6" color="#555555">{p["words"]:g} w</font>', S["box"]) for p in flow]
        inner = Table([cells], colWidths=widths, rowHeights=None)
        style = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEAFTER", (0, 0), (-2, 0), 1.5, colors.white),
                 ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                 ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]
        style += [("BACKGROUND", (k, 0), (k, 0), colors.HexColor(ROLES[p["role"]][0])) for k, p in enumerate(flow)]
        inner.setStyle(TableStyle(style))
        out.append([P(f"**{label}**", "small"), inner])
    t = Table(out, colWidths=[label_w, bar_w])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t

def legend():
    cells = [Paragraph(f'<font size="6.5">{label}</font>', S["box"]) for _, label in ROLES.values()]
    t = Table([cells], colWidths=[174 * mm / len(ROLES)] * len(ROLES))
    t.setStyle(TableStyle([("BACKGROUND", (k, 0), (k, 0), colors.HexColor(c)) for k, (c, _) in enumerate(ROLES.values())] +
                          [("LINEAFTER", (0, 0), (-2, 0), 1.5, colors.white), ("TOPPADDING", (0, 0), (-1, -1), 2),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t

# ---------- fixed directive cheat-sheet (one page, once per PDF) ----------
DIRECTIVES = [
    ("1. Explain or describe (mostly facts, little opinion)", [
        ("Explain", "Make clear how or why something happens", "Cause → process → effect, with examples"),
        ("Elucidate", "Explain in more depth, making it clearer with examples", "Define it, break it into parts, give an example for each part"),
        ("Describe", "Give the features of something", "Features or stages, little analysis needed"),
        ("Enumerate", "List the points", "Numbered points, short and crisp"),
        ("Highlight", "Bring out the main features or issues", "The key points, each with a one-line reason"),
        ("Outline", "The main points only, no deep detail", "Heading-wise skeleton")]),
    ("2. Look at more than one side", [
        ("Discuss", "Look at the issue from several angles", "Background → different dimensions → balanced conclusion"),
        ("Examine", "Probe the topic in detail and find the facts behind it", "Go deeper: causes, evidence, implications"),
        ("Analyse", "Break it into parts and show how they connect", "Parts → links between them (cause-effect, trade-offs)"),
        ("Comment", "Give your view, backed by evidence", "Brief context → your stance with reasons → conclusion")]),
    ("3. Judge something (you must give a verdict)", [
        ("Critically examine / critically analyse", "Both sides plus your judgement", "Positives → negatives → reasoned verdict. Leaving out either side costs a lot of marks"),
        ("Evaluate / assess", "Weigh how good or effective something is", "Criteria → achievements vs shortcomings → overall judgement"),
        ("To what extent / how far", "Measure how true the statement is", "\"Agree to this extent\" + \"Limits\" + \"Hence largely / partly true\""),
        ("Justify", "Defend the statement", "Arguments for it. A brief counterpoint is fine, but the conclusion supports the statement"),
        ("Do you agree?", "Take a clear position", "Your stand → reasons → acknowledge the other view → reaffirm")]),
    ("4. Compare", [
        ("Compare / contrast / distinguish", "Similarities and/or differences", "A table or point-by-point comparison works best"),
        ("Bring out the relationship", "How two things affect each other", "Links in both directions, with examples")]),
]

def cheat_sheet():
    st = [PageBreak(), Paragraph("Directive cheat-sheet", S["h1"]),
          P("UPSC uses 12 to 15 directive words again and again. Each one tells you what shape the answer should take.", "small"),
          Spacer(1, 3)]
    for group, rows in DIRECTIVES:
        data = [[P(f"**{group}**", "smallb"), "", ""]]
        data += [[P(f"**{a}**", "small"), P(b, "small"), P(c, "small")] for a, b, c in rows]
        t = Table(data, colWidths=[40 * mm, 58 * mm, 76 * mm])
        t.setStyle(TableStyle([("SPAN", (0, 0), (-1, 0)), ("GRID", (0, 0), (-1, -1), 0.4, GRID),
                               ("BACKGROUND", (0, 0), (-1, 0), LIGHT), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        st += [t, Spacer(1, 5)]
    st.append(Paragraph("Point budget: how many points a topper fits in", S["h2"]))
    st.append(P("An examiner skims for headings, bold keywords and anchors. Count **body points** (not the intro or conclusion). "
                "Each point is one line, opens with a bold keyword and says something no other point says. More points means "
                "shorter points, never more words.", "small"))
    data = [[P("**Directive family**", "smallb"), P("**Shape**", "smallb"), P("**150 words**", "smallb"), P("**250 words**", "smallb")]]
    names = {"judge": "Critically examine / analyse, evaluate, assess", "measure": "To what extent, how far, do you agree, justify",
             "comment": "Comment", "compare": "Compare, contrast, distinguish", "examine": "Examine",
             "discuss": "Discuss, analyse", "explain": "Explain, elucidate, describe, enumerate, highlight, what are"}
    def cell(f, two, limit):
        lo, hi = POINT_BUDGET[limit]
        if two:
            return f"{lo}-{hi}: " + ("5-6 stronger side + 2-3 other + 2 way forward" if limit == 150 else "6-8 stronger side + 3-4 other + 2-3 way forward")
        if f == "compare":
            return "5-6 table rows + 1-2 points" if limit == 150 else "7-8 table rows + 2-3 points"
        return f"{lo}-{hi}" + (" incl. 2-3 way forward" if f in WAY_FORWARD else "")
    for f, _, two, shape in FAMILIES:
        data.append([P(f"**{names[f]}**", "small"), P(shape, "small"), P(cell(f, two, 150), "small"), P(cell(f, two, 250), "small")])
    t = Table(data, colWidths=[42 * mm, 62 * mm, 35 * mm, 35 * mm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, GRID), ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 2),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    st += [t, Spacer(1, 3)]
    st.append(P("**Safe limits bank** (two-sided directives only, when you do not know the other side well): implementation and "
                "capacity gaps; funding and fiscal stress; Centre-State coordination; data and monitoring gaps; exclusion or "
                "inclusion errors; delays in courts or approvals; unintended consequences; long-term sustainability. "
                "Tie each one to the topic in a few words.", "small"))
    st.append(Paragraph("Quick habit in the exam", S["h2"]))
    st.append(P("Circle the directive and the subject before you write. Then ask: does the question want me to "
                "**describe, analyse, judge or compare?**", "small"))
    st += bullets(["Describe → mostly facts.", "Analyse → add causes and links.", "Judge → you must give a verdict.",
                   "Compare → use a table or matched points."], "sbullet")
    st.append(Paragraph("Two traps", S["h2"]))
    st += bullets(["**No directive at all** (a bare statement with nothing after it): treat it like \"Critically examine\" "
                   "and give both sides plus a verdict.",
                   "**Two directives in one question** (\"Explain X and suggest measures\"): give each part its own heading "
                   "and roughly equal words, or the 40% cap for a missing part applies."], "sbullet")
    return st

def render(evals, out):
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title="UPSC Mains Answer Evaluation", author="Mains Evaluator")
    st = []
    for i, d in enumerate(evals):
        if i:
            st.append(PageBreak())
        st += story(d)
    st += cheat_sheet()

    def footer(c, _doc):
        c.saveState(); c.setFont(BASE, 7.5); c.setFillColor(colors.grey)
        c.drawString(18 * mm, 9 * mm, "UPSC Mains Evaluator · scores are an estimate on UPSC's conservative scale")
        c.drawRightString(192 * mm, 9 * mm, f"Page {_doc.page}"); c.restoreState()
    doc.build(st, onFirstPage=footer, onLaterPages=footer)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--link"]:
        for path in sys.argv[3:]:
            data = json.load(open(path, encoding="utf-8")); data["reportUrl"] = sys.argv[2]
            json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            json.dump(tracker_json(data), open(tracker_path(path), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            print("linked", tracker_path(path))
        sys.exit(0)
    nt = "--no-tracker" in sys.argv  # friend mode: PDF only
    if nt: sys.argv.remove("--no-tracker")
    if len(sys.argv) < 3 or not sys.argv[-1].lower().endswith(".pdf"):
        sys.exit("Usage: python3 render_report.py <name>-full.json [<more>-full.json ...] <report>.pdf")
    evals, failed = [], False
    for path in sys.argv[1:-1]:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        problems = validate(data)
        if not problems:
            lean = tracker_json(data)
            problems = check_tracker(lean)
        if problems:
            failed = True
            print(f"{path} needs fixing:\n- " + "\n- ".join(problems), file=sys.stderr)
            continue
        if not nt:
            with open(tracker_path(path), "w", encoding="utf-8") as f:
                json.dump(lean, f, ensure_ascii=False, indent=2)
            print("wrote", tracker_path(path), "(upload this one to the tracker)")
        evals.append(data)
    if failed:
        sys.exit("Fix the JSON above and run again; no PDF was written.")
    render(evals, sys.argv[-1])
    print("wrote", sys.argv[-1])
