"""Prelims answer sheets: mark your answers against a review paper's key, then see strengths and weaknesses.

The question framer's renderer writes a compact answer key next to the PDFs (answer-key.json): for every MCQ
its number, the tracker topic ids it was written for, its format, difficulty, current-affairs flag, the
correct letter and the trap it tested. The scheduled run commits it to the data branch as
reviews/keys/<date>.json. You tap the letter you marked for each question; `score_sheet` checks it against
the key and the tracker keeps the sheet under data["prelimsSheets"].

Every question is already tagged to its topic by the paper itself (topicIds), so nothing has to be matched by
hand. A question with one topic counts for that topic's Prelims result (it feeds the revision and the grip,
like the per-topic results on the Reviews page). A cross-topic question (two or more topics) counts towards
each of its topics' strengths and weaknesses, but not towards a single topic's revision score.

`overview` turns all sheets into the Prelims page: by format, difficulty, current affairs and topic, recency
weighted. `strengthen_plan` picks the weakest topic × format spots for extra questions in the next paper.
"""

import re

import engine

LETTERS = ("a", "b", "c", "d")
FORMAT_LABELS = {
    "direct": "Single answer", "two-statement": "Two statements", "statement-select": "Pick the statements",
    "how-many-statements": "How many statements", "how-many-items": "How many of the above",
    "statement-I-II": "Statement-I / II", "statement-I-II-III": "Statement-I / II / III", "pair-matching": "Pair matching",
    "match-list": "List-I / List-II", "assertion-reason": "Assertion-Reason", "ordering": "Ordering",
    "cross-topic": "Cross-topic",
}
DIFFICULTIES = ("easy", "moderate", "hard")
MAX_QUESTIONS = 300
MIN_SPOT = 2             # questions needed before a topic × format result counts as a strength or weakness
STRONG_NET = 70          # net % (UPSC marking) at or above this is a strength
WEAK_NET = 50            # below this is a weakness
STRENGTHEN_COUNT = {"weekly": 10, "biweekly": 12, "monthly": 10, "quarterly": 10, "drill": 20}
STRENGTHEN_PER_SPOT = {"min": 2, "max": 5}
_NEGATIVE = re.compile(r"\b(NOT|not correct|incorrect|not true|false)\b")


def _text(value, limit):
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def _ids(value):
    if isinstance(value, str):
        value = [value]
    return [str(t)[:60] for t in dict.fromkeys(value or []) if t][:6]


def clean_key(raw):
    """A review paper's answer key, from answer-key.json or the framer's whole paper.json. Raises ValueError."""
    if not isinstance(raw, dict):
        raise ValueError("That isn't an answer key: paste answer-key.json or the paper.json")
    rows = raw.get("questions") if isinstance(raw.get("questions"), list) else raw.get("prelims")
    if not isinstance(rows, list) or not rows:
        raise ValueError("No Prelims questions in that key")
    questions, seen = [], set()
    for row in rows[:MAX_QUESTIONS]:
        if not isinstance(row, dict):
            raise ValueError("Each question must be an object")
        try:
            n = int(row.get("n"))
        except (TypeError, ValueError):
            raise ValueError("Every question needs its number (n)") from None
        answer = str(row.get("answer") or "").strip().lower().strip("()")
        if answer not in LETTERS:
            raise ValueError(f"Question {n}: the answer must be a, b, c or d")
        if n in seen:
            raise ValueError(f"Question {n} appears twice")
        seen.add(n)
        topic_ids = _ids(row.get("topicIds"))
        fmt = str(row.get("format") or "direct")[:30]
        stem = " ".join(str(row.get(k) or "") for k in ("stem", "question"))
        negative = bool(row["negative"]) if "negative" in row else bool(_NEGATIVE.search(stem))
        questions.append({
            "n": n, "topicIds": topic_ids, "topic": _text(row.get("topic"), 120), "subject": _text(row.get("subject"), 80),
            "format": fmt if fmt in FORMAT_LABELS else "direct",
            "difficulty": row.get("difficulty") if row.get("difficulty") in DIFFICULTIES else None,
            "ca": bool(row.get("ca")), "negative": negative,
            "crossTopic": bool(row.get("crossTopic")) or len(topic_ids) > 1,
            "strengthen": bool(row.get("strengthen")),
            "answer": answer, "trap": _text(row.get("trap"), 300),
        })
    questions.sort(key=lambda q: q["n"])
    day = str(raw.get("date") or "")[:10]
    return {"date": day if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) else None, "cycle": _text(raw.get("cycle"), 20) or None,
            "title": _text(raw.get("title"), 80) or "Review paper", "questions": questions}


def score_sheet(key, marked):
    """Check your marks ({n: letter or ''}) against the key. Returns the questions with marked and result."""
    if not isinstance(marked, dict):
        raise ValueError("Send your answers as {question number: letter}")
    picks = {}
    for n, letter in marked.items():
        letter = str(letter or "").strip().lower()
        if letter and letter not in LETTERS:
            raise ValueError(f"Question {n}: mark a, b, c, d or leave it blank")
        picks[str(n)] = letter
    if not any(picks.values()):
        raise ValueError("Mark at least one answer")
    out = []
    for q in key["questions"]:
        letter = picks.get(str(q["n"]), "")
        result = "skipped" if not letter else "correct" if letter == q["answer"] else "wrong"
        out.append({**q, "marked": letter, "result": result})
    return out


def topic_results(questions):
    """Per-topic Prelims result for the revision and grip: single-topic questions only."""
    rows = {}
    for q in questions:
        if len(q["topicIds"]) != 1 or q["crossTopic"]:
            continue
        row = rows.setdefault(q["topicIds"][0], {"attempted": 0, "correct": 0, "wrong": 0})
        row["attempted"] += 1
        if q["result"] in ("correct", "wrong"):
            row[q["result"]] += 1
    return rows


def sheet_marks(questions):
    """UPSC marks for a sheet: +2 right, -2/3 wrong."""
    right = sum(1 for q in questions if q["result"] == "correct")
    wrong = sum(1 for q in questions if q["result"] == "wrong")
    return round(2 * right - (2 / 3) * wrong, 2), 2 * len(questions)


# ── Analysis ────────────────────────────────────────────────────────────────

def _stat(items, today):
    """Counts, net % and a recency-weighted net % for a list of (question, sheet date)."""
    total = len(items)
    correct = sum(1 for q, _ in items if q["result"] == "correct")
    wrong = sum(1 for q, _ in items if q["result"] == "wrong")
    answered = correct + wrong
    weight = sum(engine._weight(day, today) for _, day in items)
    score = sum(engine._weight(day, today) * (2 if q["result"] == "correct" else -2 / 3 if q["result"] == "wrong" else 0)
                for q, day in items)
    weighted = round(100 * score / (2 * weight), 1) if weight else 0.0
    return {"questions": total, "correct": correct, "wrong": wrong, "skipped": total - answered,
            "accuracy": round(100 * correct / answered, 1) if answered else None,
            "net": engine.prelims_net(total, correct, wrong), "weighted": weighted,
            "band": engine.band_of(max(weighted, 0), engine.PRELIMS_BANDS)}


def _rows(data):
    """Every marked question as (question, sheet date, sheet), oldest sheet first."""
    out = []
    for sheet in sorted(data.get("prelimsSheets", []), key=lambda s: (s.get("date", ""), s.get("id", ""))):
        for q in sheet.get("questions", []):
            out.append((q, sheet["date"], sheet))
    return out


def _dimension(items, today, key, labels=None):
    groups = {}
    for q, day, _ in items:
        value = key(q)
        if value is not None:
            groups.setdefault(value, []).append((q, day))
    rows = [{"key": value, "label": (labels or {}).get(value, str(value)), **_stat(group, today)} for value, group in groups.items()]
    return sorted(rows, key=lambda r: (r["weighted"], -r["questions"]))


def _habit(stat):
    """One line on answering behaviour, or None."""
    answered = stat["correct"] + stat["wrong"]
    if answered >= 4 and stat["wrong"] / answered > 0.4:
        return "Many wrong answers: you are guessing past what you know. Leave a question blank unless you can cut two options."
    if stat["questions"] >= 6 and stat["skipped"] / stat["questions"] > 0.35:
        return "Many left blank: practise 50-50 elimination. A reasoned attempt with two options cut pays on average."
    return None


def _spots(items, today):
    """Topic × format results with enough questions to call a strength or a weakness."""
    groups = {}
    for q, day, _ in items:
        for tid in q["topicIds"]:
            groups.setdefault((tid, q["format"]), []).append((q, day))
    out = []
    for (tid, fmt), group in groups.items():
        stat = _stat(group, today)
        if stat["questions"] >= MIN_SPOT:
            out.append({"topicId": tid, "format": fmt, "formatLabel": FORMAT_LABELS.get(fmt, fmt), **stat})
    return out


def _names(data):
    names = {}
    for subject, topic in engine.all_topics(data):
        names[topic["id"]] = (topic["name"], subject["id"], subject["name"], topic)
    return names


def _why(spot):
    return f"{spot['wrong']} wrong, {spot['skipped']} blank of {spot['questions']}"


def overview(data, today=None):
    """Everything the Prelims page shows."""
    today = today or engine.today_ist()
    rows = _rows(data)
    names = _names(data)
    sheets = sorted(data.get("prelimsSheets", []), key=lambda s: (s.get("date", ""), s.get("id", "")), reverse=True)
    papers = []
    for sheet in sheets:
        stat = _stat([(q, sheet["date"]) for q in sheet.get("questions", [])], today)
        marks, out_of = sheet_marks(sheet.get("questions", []))
        papers.append({"id": sheet["id"], "date": sheet["date"], "title": sheet.get("title"), "cycle": sheet.get("cycle"),
                       "keyId": sheet.get("keyId"), "marks": marks, "outOf": out_of, **stat})
    if not rows:
        return {"today": today, "papers": papers, "overall": None, "formats": [], "difficulty": [], "ca": [], "negative": [],
                "subjects": [], "topics": [], "weakSpots": [], "strongSpots": [], "misses": [], "habit": None,
                "formatLabels": FORMAT_LABELS, "strengthen": strengthen_plan(data, today, cycle="weekly")}
    overall = _stat([(q, day) for q, day, _ in rows], today)
    spots = [s for s in _spots(rows, today) if s["topicId"] in names]
    for spot in spots:
        name, sid, sname, _ = names[spot["topicId"]]
        spot.update(topicName=name, subjectId=sid, subjectName=sname)
    weak = sorted([s for s in spots if s["weighted"] < WEAK_NET], key=lambda s: (s["weighted"], -s["questions"]))
    strong = sorted([s for s in spots if s["weighted"] >= STRONG_NET], key=lambda s: (-s["weighted"], -s["questions"]))
    for spot in weak:
        spot["why"] = _why(spot)

    by_topic = {}
    for q, day, sheet in rows:
        for tid in q["topicIds"]:
            if tid in names:
                by_topic.setdefault(tid, []).append((q, day, sheet))
    topics = []
    for tid, items in by_topic.items():
        name, sid, sname, _ = names[tid]
        stat = _stat([(q, day) for q, day, _ in items], today)
        formats = _dimension(items, today, lambda q: q["format"], FORMAT_LABELS)
        mine = [s for s in spots if s["topicId"] == tid]
        last = max(day for _, day, _ in items)
        topics.append({"topicId": tid, "name": name, "subjectId": sid, "subjectName": sname, **stat, "lastDate": last,
                       "formats": formats,
                       "difficulty": _dimension(items, today, lambda q: q.get("difficulty")),
                       "ca": _dimension(items, today, lambda q: "current affairs" if q.get("ca") else "static"),
                       "strengths": [s["formatLabel"] for s in sorted(mine, key=lambda s: -s["weighted"]) if s["weighted"] >= STRONG_NET],
                       "weaknesses": [s["formatLabel"] for s in sorted(mine, key=lambda s: s["weighted"]) if s["weighted"] < WEAK_NET],
                       "habit": _habit(stat),
                       "traps": [q["trap"] for q, _, _ in sorted(items, key=lambda x: x[1], reverse=True)
                                 if q["result"] == "wrong" and q.get("trap")][:3]})
    topics.sort(key=lambda t: (t["weighted"], -t["questions"], t["name"]))
    subjects = {}
    for q, day, _ in rows:
        for sid in {names[t][1] for t in q["topicIds"] if t in names}:
            subjects.setdefault(sid, []).append((q, day))
    subject_names = {sid: sname for _, sid, sname, _ in names.values()}
    subject_rows = sorted([{"subjectId": sid, "subjectName": subject_names[sid], **_stat(items, today)}
                           for sid, items in subjects.items()], key=lambda r: (r["weighted"], r["subjectName"]))
    misses = []
    for q, day, sheet in reversed(rows):
        if q["result"] == "wrong" and len(misses) < 12:
            misses.append({"date": day, "title": sheet.get("title"), "n": q["n"], "marked": q["marked"], "answer": q["answer"],
                           "format": q["format"], "formatLabel": FORMAT_LABELS.get(q["format"], q["format"]),
                           "topicNames": [names[t][0] for t in q["topicIds"] if t in names], "trap": q.get("trap")})
    return {
        "today": today, "papers": papers, "overall": overall, "habit": _habit(overall),
        "formats": _dimension(rows, today, lambda q: q["format"], FORMAT_LABELS),
        "difficulty": _dimension(rows, today, lambda q: q.get("difficulty")),
        "ca": _dimension(rows, today, lambda q: "current affairs" if q.get("ca") else "static"),
        "negative": _dimension(rows, today, lambda q: "NOT / incorrect stem" if q.get("negative") else "plain stem"),
        "subjects": subject_rows, "topics": topics, "weakSpots": weak[:15], "strongSpots": strong[:10], "misses": misses,
        "formatLabels": FORMAT_LABELS, "strengthen": strengthen_plan(data, today, cycle="weekly"),
    }


def topic_profile(data, topic_id, today):
    """A topic's Prelims strengths and weaknesses for the question framer, or None when it has no marked questions."""
    items = [(q, day, sheet) for q, day, sheet in _rows(data) if topic_id in q["topicIds"]]
    if not items:
        return None
    stat = _stat([(q, day) for q, day, _ in items], today)
    spots = [s for s in _spots(items, today) if s["topicId"] == topic_id]
    hard = _dimension(items, today, lambda q: q.get("difficulty"))
    return {"questions": stat["questions"], "net": stat["weighted"], "band": stat["band"],
            "weakFormats": [s["format"] for s in sorted(spots, key=lambda s: s["weighted"]) if s["weighted"] < WEAK_NET],
            "strongFormats": [s["format"] for s in sorted(spots, key=lambda s: -s["weighted"]) if s["weighted"] >= STRONG_NET],
            "weakDifficulty": [r["key"] for r in hard if r["questions"] >= MIN_SPOT and r["weighted"] < WEAK_NET],
            "habit": _habit(stat),
            "recentTraps": [q["trap"] for q, _, _ in sorted(items, key=lambda x: x[1], reverse=True)
                            if q["result"] == "wrong" and q.get("trap")][:5]}


def strengthen_plan(data, today, total=None, cycle="drill", exclude_mains_only=True):
    """Extra MCQs aimed at your weakest topic × format spots (learned, Prelims-tested topics only).

    Each spot gets 2-5 questions, more for a lower net score, until `total` is used. Returns
    {"count", "items": [{topicId, topicName, subjectName, format, count, why, traps}]}.
    """
    total = STRENGTHEN_COUNT.get(cycle, 10) if total is None else total
    rows = _rows(data)
    if not rows or total <= 0:
        return {"count": 0, "items": []}
    names = _names(data)
    spots = []
    for spot in _spots(rows, today):
        info = names.get(spot["topicId"])
        if not info or spot["weighted"] >= WEAK_NET:
            continue
        name, sid, sname, topic = info
        if not engine.is_learned(topic) or (exclude_mains_only and topic.get("examType") == "mains"):
            continue
        spots.append({**spot, "topicName": name, "subjectId": sid, "subjectName": sname})
    spots.sort(key=lambda s: (s["weighted"], -s["questions"]))
    items, left = [], total
    for spot in spots:
        if left < STRENGTHEN_PER_SPOT["min"]:
            break
        want = STRENGTHEN_PER_SPOT["min"] + int((WEAK_NET - spot["weighted"]) // 25)
        count = max(STRENGTHEN_PER_SPOT["min"], min(STRENGTHEN_PER_SPOT["max"], want, left))
        traps = [q["trap"] for q, day, _ in sorted(rows, key=lambda x: x[1], reverse=True)
                 if spot["topicId"] in q["topicIds"] and q["format"] == spot["format"] and q["result"] == "wrong" and q.get("trap")][:3]
        items.append({"topicId": spot["topicId"], "topicName": spot["topicName"], "subjectName": spot["subjectName"],
                      "format": spot["format"], "formatLabel": spot["formatLabel"], "count": count,
                      "why": _why(spot), "net": spot["weighted"], "traps": traps})
        left -= count
    return {"count": sum(i["count"] for i in items), "items": items}
