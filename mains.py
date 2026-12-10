"""Mains answer score cards: the evaluator's report, tagged to a topic, plus the streak and trends.

A score card is an ordinary Mains practice entry on a topic (question, marks, maxMarks, comment) with an
optional "card": the seven-part rubric the Mains evaluator skill scores (20 points), the band, the
directive (and, from the report's directive check, the directive the answer actually followed), words written, the top gaps, and a link to the PDF report. Because it is a practice entry it
also feeds the topic's Mains grip, the revision gap and the per-paper answer count.

The evaluator writes evaluation.json (meta, score, rubric, gaps, ...); `parse_evaluation` turns that into
a practice entry, and `suggest_topics` proposes which tracker topic it belongs to.
"""

import re

import engine

# (key, label, points): the Mains evaluator skill's rubric, in its order.
RUBRIC = (
    ("demand", "Demand of the question", 4),
    ("structure", "Structure", 2),
    ("content", "Content coverage", 5),
    ("examples", "Examples and data", 3),
    ("analysis", "Analysis", 3),
    ("conclusion", "Conclusion", 2),
    ("presentation", "Presentation and word limit", 1),
)
RUBRIC_KEYS = tuple(key for key, _, _ in RUBRIC)
RUBRIC_LABEL = {key: label for key, label, _ in RUBRIC}
RUBRIC_POINTS = {key: points for key, _, points in RUBRIC}
_ALIASES = {
    "demand": ("demand", "directive", "question"), "structure": ("structure",),
    "content": ("content", "coverage", "dimension"), "examples": ("example", "data", "evidence"),
    "analysis": ("analysis", "analytical"), "conclusion": ("conclusion", "way forward"),
    "presentation": ("presentation", "word limit", "legib"),
}
PAPER_CODES = {
    "GS1": ("gs1", "gs i", "gs paper i", "gs-i", "general studies i", "general studies paper i", "gs paper 1", "gs 1"),
    "GS2": ("gs2", "gs ii", "gs paper ii", "gs-ii", "general studies ii", "general studies paper ii", "gs paper 2", "gs 2"),
    "GS3": ("gs3", "gs iii", "gs paper iii", "gs-iii", "general studies iii", "general studies paper iii", "gs paper 3", "gs 3"),
    "GS4": ("gs4", "gs iv", "gs paper iv", "gs-iv", "general studies iv", "ethics", "gs paper 4", "gs 4"),
    "OPT1": ("opt1", "sociology paper i", "sociology paper 1", "sociology i", "sociology-1", "sociology 1"),
    "OPT2": ("opt2", "sociology paper ii", "sociology paper 2", "sociology ii", "sociology-2", "sociology 2"),
    "ESSAY": ("essay",),
}
PAPER_NAME = {"GS1": "GS1", "GS2": "GS2", "GS3": "GS3", "GS4": "GS4", "OPT1": "Sociology I",
              "OPT2": "Sociology II", "ESSAY": "Essay"}
MAX_GAPS = 5


def paper_code(text):
    """'GS Paper II' / 'Sociology Paper I' / 'GS2' → 'GS2' / 'OPT1'. Unknown → None."""
    value = re.sub(r"[^a-z0-9 \-]", " ", str(text or "").lower())
    value = re.sub(r"\s+", " ", value).strip()
    if not value:
        return None
    for code, names in sorted(PAPER_CODES.items(), key=lambda item: -max(len(n) for n in item[1])):
        if value.upper() == code:
            return code
    best = None
    for code, names in PAPER_CODES.items():
        for name in names:
            if re.search(rf"(^| ){re.escape(name)}($| )", value) and (best is None or len(name) > best[1]):
                best = (code, len(name))
    return best[0] if best else None


def _rubric_key(name):
    text = str(name or "").lower()
    if text in RUBRIC_KEYS:
        return text
    for key, words in _ALIASES.items():
        if any(word in text for word in words):
            return key
    return None


def _number(value, label):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a number") from None
    if number != number or number < 0:
        raise ValueError(f"{label} must be 0 or more")
    return round(number * 2) / 2


def normalize_rubric(rows):
    """[{parameter, score, out_of}] or {key: score} → {key: {"score", "outOf"}} for the seven parameters."""
    result = {}
    if isinstance(rows, dict):
        rows = [{"parameter": key, **(value if isinstance(value, dict) else {"score": value})} for key, value in rows.items()]
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        key = _rubric_key(row.get("parameter") or row.get("key") or row.get("name"))
        if not key or key in result or row.get("score") in (None, ""):
            continue
        out_of = _number(row.get("out_of", row.get("outOf", RUBRIC_POINTS[key])) or RUBRIC_POINTS[key], RUBRIC_LABEL[key])
        score = _number(row["score"], RUBRIC_LABEL[key])
        if not out_of or score > out_of:
            raise ValueError(f"{RUBRIC_LABEL[key]}: score must be between 0 and {out_of:g}")
        result[key] = {"score": score, "outOf": out_of}
    return result


def _text(value, limit):
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _url(value):
    value = str(value or "").strip()
    return value[:500] if re.match(r"^(https?://|/view/)", value) else ""


CA_CURRENCY = ("current", "dated", "none")


def _ca_overlay(block):
    """The advanced (CA) evaluator's overlay: a score out of 5, how current the examples were, and a verdict."""
    if not isinstance(block, dict) or block.get("score") in (None, ""):
        return None
    out_of = _number(block.get("out_of") or block.get("outOf") or 5, "CA out of")
    score = _number(block.get("score"), "CA score")
    if not 0 < out_of <= 20 or not 0 <= score <= out_of:
        raise ValueError("The CA score must be between 0 and its maximum")
    ca = {"score": score, "outOf": out_of}
    if block.get("currency") in CA_CURRENCY:
        ca["currency"] = block["currency"]
    for key, limit in (("verdict", 400),):
        if _text(block.get(key), limit):
            ca[key] = _text(block.get(key), limit)
    try:
        ca["outdated"] = max(0, min(50, int(block.get("outdated") or 0)))
    except (TypeError, ValueError):
        raise ValueError("ca_overlay.outdated must be a whole number") from None
    return ca


def validate_card(block):
    """Check the optional score-card part of a Mains entry. Returns a clean dict or None."""
    if not isinstance(block, dict):
        return None
    card = {}
    rubric = normalize_rubric(block.get("rubric"))
    if rubric:
        card["rubric"] = rubric
    for key, limit in (("band", 80), ("directive", 300), ("verdict", 1000), ("weakest", 60),
                       ("directiveAsked", 40), ("directiveWritten", 40)):
        if _text(block.get(key), limit):
            card[key] = _text(block.get(key), limit)
    gaps = [_text(g.get("issue") if isinstance(g, dict) else g, 300) for g in (block.get("gaps") or [])]
    gaps = [g for g in gaps if g][:MAX_GAPS]
    if gaps:
        card["gaps"] = gaps
    fixes = [_text(g.get("fix"), 400) for g in (block.get("gaps") or []) if isinstance(g, dict)]
    fixes = [f for f in fixes if f][:MAX_GAPS]
    if fixes:
        card["fixes"] = fixes
    strengths = [_text(s, 300) for s in (block.get("strengths") or [])]
    strengths = [s for s in strengths if s][:4]
    if strengths:
        card["strengths"] = strengths
    for key in ("wordLimit", "wordsWritten"):
        if block.get(key) not in (None, ""):
            try:
                card[key] = max(0, min(5000, int(float(block[key]))))
            except (TypeError, ValueError):
                raise ValueError("Word counts must be whole numbers") from None
    paper = paper_code(block.get("paper"))
    if paper:
        card["paper"] = paper
    if _url(block.get("reportUrl")):
        card["reportUrl"] = _url(block.get("reportUrl"))
    if block.get("source") in ("evaluator", "manual"):
        card["source"] = block["source"]
    ca = _ca_overlay(block.get("ca"))
    if ca:
        card["ca"] = ca
    if rubric and "weakest" not in card:
        card["weakest"] = weakest_key(rubric)
    return card or None


def _same_directive(a, b):
    return re.sub(r"[^a-z]", "", str(a).lower()) == re.sub(r"[^a-z]", "", str(b).lower())


def directive_slips(rows, last=10):
    """Of the latest answers whose report has a directive check: how many followed the directive, and the usual slips."""
    checked = [r for r in rows if (r.get("card") or {}).get("directiveAsked") and r["card"].get("directiveWritten")][-last:]
    slips = {}
    for row in checked:
        asked, wrote = row["card"]["directiveAsked"], row["card"]["directiveWritten"]
        if not _same_directive(asked, wrote):
            slips[(asked, wrote)] = slips.get((asked, wrote), 0) + 1
    return {"checked": len(checked), "followed": len(checked) - sum(slips.values()),
            "slips": [{"asked": a, "wrote": w, "answers": n}
                      for (a, w), n in sorted(slips.items(), key=lambda item: (-item[1], item[0]))]}


def weakest_key(rubric):
    """The rubric line furthest from full marks (ties → the earlier, more costly line)."""
    if not rubric:
        return None
    return min(RUBRIC_KEYS, key=lambda k: (rubric[k]["score"] / rubric[k]["outOf"]) if k in rubric else 2)


def rubric_percent(rubric):
    if not rubric:
        return None
    got = sum(row["score"] for row in rubric.values())
    total = sum(row["outOf"] for row in rubric.values())
    return round(100 * got / total, 1) if total else None


def parse_evaluation(evaluation):
    """The evaluator's evaluation.json → ({"question", "marks", "maxMarks", "comment", "card"}, hints)."""
    if not isinstance(evaluation, dict):
        raise ValueError("Paste the …-tracker.json the evaluator made (it starts with { and has \"meta\" and \"score\")")
    meta = evaluation.get("meta") or {}
    score = evaluation.get("score") or {}
    check = evaluation.get("directive_check") if isinstance(evaluation.get("directive_check"), dict) else {}
    if not isinstance(meta, dict) or not isinstance(score, dict) or score.get("awarded") in (None, ""):
        raise ValueError("This JSON has no score.awarded: is it the evaluator's …-tracker.json?")
    marks = _number(score.get("awarded"), "Marks")
    max_marks = _number(meta.get("max_marks") or meta.get("maxMarks") or 10, "Max marks")
    if not 0 < max_marks <= 250 or marks > max_marks:
        raise ValueError("Marks must be between 0 and the maximum")
    card = validate_card({
        "rubric": evaluation.get("rubric"), "band": score.get("band"), "directive": meta.get("directive"),
        "verdict": score.get("verdict"), "gaps": evaluation.get("gaps"), "strengths": evaluation.get("strengths"),
        "wordLimit": meta.get("word_limit"), "wordsWritten": meta.get("words_written"), "paper": meta.get("paper"),
        "reportUrl": evaluation.get("reportUrl") or meta.get("report_url"), "source": "evaluator",
        "directiveAsked": check.get("asked"), "directiveWritten": check.get("answer_reads_like"),
        "ca": evaluation.get("ca_overlay"),
    }) or {}
    entry = {"question": _text(meta.get("question"), 2000), "marks": marks, "maxMarks": max_marks,
             "comment": _text(score.get("verdict"), 2000), "card": card}
    hints = {"topic": _text(meta.get("topic"), 200), "paper": card.get("paper"), "date": _text(meta.get("date"), 40),
             "topicId": _text(meta.get("topic_id") or meta.get("topicId"), 120)}
    return entry, hints


_STOP = set("the a an of and in on to for is are with by as at from its it this that be or vs india indian role".split())


def _words(text):
    return {w for w in re.findall(r"[a-z0-9]+", str(text or "").lower()) if len(w) > 2 and w not in _STOP}


def suggest_topics(data, hint="", paper=None, question="", limit=5):
    """Best-matching Mains topics for an evaluation: name words first, then question words, then the paper."""
    hint_words, question_words = _words(hint), _words(question)
    scored = []
    for subject, topic in engine.all_topics(data):
        if not engine.mains_relevant(topic):
            continue
        name_words = _words(topic.get("name")) | _words(subject.get("name"))
        score = 3 * len(hint_words & _words(topic.get("name"))) + len(hint_words & name_words)
        score += 0.5 * len(question_words & _words(topic.get("name")))
        if hint and str(hint).strip().lower() == str(topic.get("name", "")).strip().lower():
            score += 10
        if paper and subject.get("paper") == paper:
            score += 1.5
        if score > 0:
            scored.append((score, subject, topic))
    scored.sort(key=lambda item: (-item[0], item[1].get("order", 0), item[2].get("name", "")))
    return [{"topicId": topic["id"], "name": topic["name"], "subjectId": subject["id"], "subjectName": subject["name"],
             "paper": subject.get("paper")} for _, subject, topic in scored[:limit]]


# ── Overview: streak, trend, rubric, topics ──────────────────────────────────

def _entries(data):
    rows = []
    for subject, topic in engine.all_topics(data):
        for entry in topic.get("practice", []):
            if entry.get("kind") == "mains" and entry.get("maxMarks"):
                card = entry.get("card") or {}
                rows.append({**entry, "percent": round(100 * entry["marks"] / entry["maxMarks"], 1),
                             "topicId": topic["id"], "topicName": topic["name"], "subjectId": subject["id"],
                             "subjectName": subject["name"], "paper": card.get("paper") or subject.get("paper") or "Other"})
    rows.sort(key=lambda e: (e.get("date", ""), e.get("id", "")))
    return rows


def streak(days, today, off_days=frozenset()):
    """Days in a row with at least one answer. Off days neither break nor add; today may still be pending."""
    days = set(days)
    current, cursor = 0, engine.d(today)
    if engine.iso(cursor) not in days:
        cursor = engine.d(engine.add_days(today, -1))
    while True:
        day = engine.iso(cursor)
        if day in days:
            current += 1
        elif day not in off_days:
            break
        cursor = engine.d(engine.add_days(day, -1))
        if current == 0 and (engine.d(today) - cursor).days > 60:
            break
    best = run = 0
    previous = None
    for day in sorted(days | {d for d in off_days if d <= today}):
        if previous and engine.add_days(previous, 1) != day:
            run = 0
        if day in days:
            run += 1
            best = max(best, run)
        previous = day
    return {"current": current, "best": max(best, current), "today": today in days}


def _week_start(day):
    return engine.add_days(day, -engine.d(day).weekday())


def week_view(rows, week):
    """One week's answers (Monday to Sunday): count, averages by paper, directive slips, weakest lines, every card."""
    end = engine.add_days(week, 6)
    items = [row for row in rows if week <= row["date"] <= end]
    papers = {}
    for row in items:
        papers.setdefault(row["paper"], []).append(row["percent"])
    weakest = {}
    for row in items:
        card = row.get("card") or {}
        key = card.get("weakest") or (weakest_key(card["rubric"]) if card.get("rubric") else None)
        if key:
            weakest[key] = weakest.get(key, 0) + 1
    return {"start": week, "end": end, "answers": len(items),
            "average": round(sum(r["percent"] for r in items) / len(items), 1) if items else None,
            "papers": [{"paper": paper, "name": PAPER_NAME.get(paper, paper), "answers": len(v), "average": round(sum(v) / len(v), 1)}
                       for paper, v in sorted(papers.items())],
            "directives": directive_slips(items, last=len(items) or 1),
            "weakest": [{"key": k, "label": RUBRIC_LABEL[k], "answers": n}
                        for k, n in sorted(weakest.items(), key=lambda item: (-item[1], RUBRIC_KEYS.index(item[0])))],
            "cards": [_card_view(row) for row in reversed(items)]}


def overview(data, today=None, weeks=16, week=None):
    today = today or engine.today_ist()
    picked = _week_start(week) if week else None
    rows = _entries(data)
    off_days = frozenset(data.get("offDays", []))
    counts = {}
    for row in rows:
        counts[row["date"]] = counts.get(row["date"], 0) + 1
    week0 = _week_start(today)
    this_week = sum(n for day, n in counts.items() if week0 <= day <= today)
    calendar_start = engine.add_days(week0, -7 * (weeks - 1))
    calendar = [{"date": engine.add_days(calendar_start, i), "answers": counts.get(engine.add_days(calendar_start, i), 0),
                 "off": engine.add_days(calendar_start, i) in off_days}
                for i in range((engine.d(today) - engine.d(calendar_start)).days + 1)]

    # Weekly average % per paper (the trend chart).
    trend = {}
    for row in rows:
        week = _week_start(row["date"])
        if week >= calendar_start:
            trend.setdefault(row["paper"], {}).setdefault(week, []).append(row["percent"])
    series = [{"paper": paper, "name": PAPER_NAME.get(paper, paper),
               "points": [{"week": week, "percent": round(sum(v) / len(v), 1), "answers": len(v)}
                          for week, v in sorted(by_week.items())]}
              for paper, by_week in sorted(trend.items(), key=lambda item: -len(item[1]))]

    # Rubric by month (only answers with a score card).
    carded = [row for row in rows if (row.get("card") or {}).get("rubric")]
    months = sorted({row["date"][:7] for row in carded})[-4:]
    rubric = []
    for key, label, points in RUBRIC:
        cells = []
        for month in months:
            values = [row["card"]["rubric"][key] for row in carded if row["date"][:7] == month and key in row["card"]["rubric"]]
            pct = round(100 * sum(v["score"] for v in values) / sum(v["outOf"] for v in values), 1) if values else None
            cells.append({"month": month, "percent": pct,
                          "average": round(sum(v["score"] for v in values) / len(values), 1) if values else None})
        rubric.append({"key": key, "label": label, "points": points, "months": cells})
    weakest_counts = {}
    for row in carded[-10:]:
        key = row["card"].get("weakest") or weakest_key(row["card"]["rubric"])
        weakest_counts[key] = weakest_counts.get(key, 0) + 1

    # Topics, weakest first.
    by_topic = {}
    for row in rows:
        by_topic.setdefault(row["topicId"], []).append(row)
    topics = []
    for topic_id, items in by_topic.items():
        gaps = {}
        for row in items:
            key = (row.get("card") or {}).get("weakest")
            if key:
                gaps[key] = gaps.get(key, 0) + 1
        usual = max(gaps, key=lambda k: (gaps[k], -RUBRIC_KEYS.index(k))) if gaps else None
        first, last = items[0], items[-1]
        topics.append({"topicId": topic_id, "name": last["topicName"], "subjectId": last["subjectId"], "subjectName": last["subjectName"],
                       "paper": last["paper"], "answers": len(items),
                       "average": round(sum(r["percent"] for r in items) / len(items), 1),
                       "latest": last["percent"], "latestDate": last["date"],
                       "change": round(last["percent"] - first["percent"], 1) if len(items) > 1 else None,
                       "usualGap": usual, "usualGapLabel": RUBRIC_LABEL.get(usual),
                       "cards": [_card_view(row) for row in reversed(items)]})
    topics.sort(key=lambda t: (t["average"], -t["answers"], t["name"]))
    # The same topics grouped by subject, weakest subject first.
    subjects = {}
    for topic in topics:
        group = subjects.setdefault(topic["subjectId"], {"subjectId": topic["subjectId"], "subjectName": topic["subjectName"],
                                                         "paper": topic["paper"], "topics": []})
        group["topics"].append(topic)
    for group in subjects.values():
        answers = sum(t["answers"] for t in group["topics"])
        group["answers"] = answers
        group["average"] = round(sum(t["average"] * t["answers"] for t in group["topics"]) / answers, 1)
    subjects = sorted(subjects.values(), key=lambda g: (g["average"], g["subjectName"]))
    week_starts = sorted({_week_start(row["date"]) for row in rows}, reverse=True)
    week_counts = {}
    for row in rows:
        week_counts[_week_start(row["date"])] = week_counts.get(_week_start(row["date"]), 0) + 1

    percents = [row["percent"] for row in rows]
    span = min(10, len(percents) // 2)
    return {
        "today": today,
        "total": len(rows), "carded": len(carded),
        "streak": streak(counts, today, off_days), "thisWeek": this_week,
        "last30": sum(n for day, n in counts.items() if day > engine.add_days(today, -30)),
        "average": round(sum(percents) / len(percents), 1) if percents else None,
        "early": round(sum(percents[:span]) / span, 1) if span else None,
        "recent": round(sum(percents[-span:]) / span, 1) if span else None,
        "span": span,
        "calendar": calendar, "series": series, "months": months, "rubric": rubric,
        "weakest": [{"key": k, "label": RUBRIC_LABEL[k], "answers": n}
                    for k, n in sorted(weakest_counts.items(), key=lambda item: (-item[1], RUBRIC_KEYS.index(item[0])))],
        "latest": [_card_view(row) for row in reversed(rows[-6:])],
        "directives": directive_slips(rows),
        "topics": topics,
        "subjects": subjects,
        "weeks": [{"start": w, "end": engine.add_days(w, 6), "answers": week_counts[w]} for w in week_starts],
        "week": week_view(rows, picked) if picked else None,
        "rubricKeys": [{"key": k, "label": l, "points": p} for k, l, p in RUBRIC],
        "bands": [{"floor": floor, "name": name} for floor, name in engine.MAINS_BANDS],
    }


def _card_view(row):
    card = row.get("card") or {}
    return {"id": row["id"], "date": row["date"], "topicId": row["topicId"], "topicName": row["topicName"],
            "subjectName": row["subjectName"], "paper": row["paper"], "paperName": PAPER_NAME.get(row["paper"], row["paper"]),
            "question": row.get("question", ""), "marks": row["marks"], "maxMarks": row["maxMarks"],
            "percent": row["percent"], "comment": row.get("comment", ""), "card": card,
            "weakestLabel": RUBRIC_LABEL.get(card.get("weakest"))}
