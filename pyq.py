"""PYQ database: UPSC previous-year questions tagged to tracker topics.

data/pyq/pyq.json holds every Prelims GS-I and Mains (GS I-IV, Essay, Sociology) question from the official
papers (upsc.gov.in), parsed from OCR, with the tracker topics each question tests. Every subject is
tagged (`subjectsTagged`). Essay questions, OCR fragments and off-syllabus items (sports, awards) carry no topics.

Used for: each topic's PYQ weight and years, the trend map page, the PYQ lines in revisions, and the
review question framer (which mirrors real PYQ patterns).
"""

import json
import os
import threading

PYQ_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "pyq", "pyq.json")
_cache = {"mtime": None, "data": None, "index": None, "weights": {}}
_lock = threading.Lock()


def load():
    """The database (cached until the file changes). Missing file → empty database."""
    try:
        mtime = os.path.getmtime(PYQ_FILE)
    except OSError:
        return {"years": [], "subjectsTagged": [], "questions": [], "sources": []}
    with _lock:
        if _cache["mtime"] != mtime:
            with open(PYQ_FILE, encoding="utf-8") as handle:
                data = json.load(handle)
            index = {}
            for question in data.get("questions", []):
                for topic_id in question.get("topicIds", []):
                    index.setdefault(topic_id, []).append(question)
            _cache.update(mtime=mtime, data=data, index=index, weights={})
        return _cache["data"]


def questions_for(topic_id):
    load()
    return sorted(_cache["index"].get(topic_id, []), key=lambda q: (-q["year"], q["exam"], q.get("paper", ""), q.get("n", 0)))


def subject_of(topic_id):
    """Topic ids look like '<subject>-<n>-<n>' (sociology-1-1-1 → sociology-1)."""
    parts = topic_id.split("-")
    while parts and parts[-1].isdigit():
        parts.pop()
    if topic_id.startswith("sociology-"):
        return "-".join(topic_id.split("-")[:2])
    return "-".join(parts)


def _counts(questions):
    prelims, mains = {}, {}
    for q in questions:
        bucket = prelims if q["exam"] == "prelims" else mains
        bucket[str(q["year"])] = bucket.get(str(q["year"]), 0) + 1
    return prelims, mains


def weights(subject_id):
    """{topic_id: "high" | "medium" | "low"} for a tagged subject, else {}.

    Score = Prelims questions + 1.5 × Mains questions (a Mains question is worth more marks), with
    recent years (last 5) counting double. High = top quarter of the subject's topics by score.
    """
    data = load()
    if subject_id not in data.get("subjectsTagged", []):
        return {}
    if subject_id in _cache["weights"]:
        return _cache["weights"][subject_id]
    _cache["weights"][subject_id] = result = _weights(data, subject_id)
    return result


def _weights(data, subject_id):
    latest = max(data.get("years") or [0])
    scores = {}
    for topic_id, questions in _cache["index"].items():
        if subject_of(topic_id) != subject_id:
            continue
        scores[topic_id] = sum((1.5 if q["exam"] == "mains" else 1) * (2 if q["year"] > latest - 5 else 1) for q in questions)
    positive = sorted(v for v in scores.values() if v > 0)
    if not positive:
        return {}
    # Ties at the cut can push "high" past a quarter; that is fine (they were asked as often).
    cut = positive[int(len(positive) * 0.75)] if len(positive) >= 4 else positive[-1]
    return {topic_id: "high" if score >= cut else "medium" if score > 0 else "low" for topic_id, score in scores.items()}


def topic_summary(topic_id, subject_id=None, limit=3):
    """Weight, years asked and the latest questions for one topic. None when the subject is not tagged yet."""
    data = load()
    subject_id = subject_id or subject_of(topic_id)
    if subject_id not in data.get("subjectsTagged", []):
        return None
    questions = questions_for(topic_id)
    prelims, mains = _counts(questions)
    return {
        "weight": weights(subject_id).get(topic_id, "low"),
        "total": len(questions), "prelims": prelims, "mains": mains,
        "years": sorted({q["year"] for q in questions}, reverse=True),
        "themes": sorted({t for q in questions for t in q.get("themes", [])})[:12],
        "latestPrelims": [_brief(q) for q in questions if q["exam"] == "prelims"][:limit],
        "latestMains": [_brief(q) for q in questions if q["exam"] == "mains"][:limit],
    }


def _brief(q):
    return {"id": q["id"], "year": q["year"], "exam": q["exam"], "paper": q.get("paper"), "n": q.get("n"),
            "text": q.get("text", ""), "options": q.get("options"), "format": q.get("format"),
            "marks": q.get("marks"), "words": q.get("words"), "themes": q.get("themes", [])}


def trend_map(subjects):
    """Topic × year grid for each tagged subject: [{subjectId, name, years, rows: [{topicId, name, weight, prelims, mains, total}]}]."""
    data = load()
    years = data.get("years", [])
    result = []
    for subject in subjects:
        if subject["id"] not in data.get("subjectsTagged", []):
            result.append({"subjectId": subject["id"], "name": subject["name"], "tagged": False, "years": years, "rows": []})
            continue
        subject_weights = weights(subject["id"])
        rows = []
        for topic in subject.get("topics", []):
            prelims, mains = _counts(questions_for(topic["id"]))
            rows.append({"topicId": topic["id"], "name": topic["name"], "weight": subject_weights.get(topic["id"], "low"),
                         "prelims": prelims, "mains": mains, "total": sum(prelims.values()) + sum(mains.values())})
        result.append({"subjectId": subject["id"], "name": subject["name"], "tagged": True, "years": years, "rows": rows,
                       "untaggedCount": sum(1 for q in data["questions"] if q.get("subjectId") == subject["id"] and not q.get("topicIds"))})
    return result


def stats():
    data = load()
    questions = data.get("questions", [])
    return {"years": data.get("years", []), "subjectsTagged": data.get("subjectsTagged", []),
            "questions": len(questions), "tagged": sum(1 for q in questions if q.get("topicIds")),
            "prelims": sum(1 for q in questions if q["exam"] == "prelims"),
            "mains": sum(1 for q in questions if q["exam"] == "mains")}


WEIGHT_FACTOR = {"high": 1.5, "medium": 1.0, "low": 0.75}


def weight_of(topic_id, subject_id=None):
    """'high' | 'medium' | 'low', or None when the subject is not tagged yet."""
    subject_id = subject_id or subject_of(topic_id)
    if subject_id not in load().get("subjectsTagged", []):
        return None
    return weights(subject_id).get(topic_id, "low")


def brief_for_plan(topic_id, subject_id=None):
    """Small PYQ hint for a plan item: weight, count, last years asked and the latest question."""
    weight = weight_of(topic_id, subject_id)
    if weight is None:
        return None
    questions = questions_for(topic_id)
    latest = questions[0] if questions else None
    return {"weight": weight, "total": len(questions),
            "years": sorted({q["year"] for q in questions}, reverse=True)[:4],
            "latest": {"id": latest["id"], "year": latest["year"], "exam": latest["exam"], "paper": latest.get("paper"),
                       "text": latest["text"][:220]} if latest else None}


def search(query="", subject_id=None, exam=None, year=None, topic_id=None, limit=60):
    """Questions matching every word of `query` (case-insensitive), newest first."""
    words = [w for w in (query or "").lower().split() if w]
    found = []
    for q in load().get("questions", []):
        if exam and q["exam"] != exam:
            continue
        if year and q["year"] != int(year):
            continue
        if subject_id and q.get("subjectId") != subject_id and not any(subject_of(t) == subject_id for t in q.get("topicIds", [])):
            continue
        if topic_id and topic_id not in q.get("topicIds", []):
            continue
        if words:
            hay = (q["text"] + " " + " ".join(q.get("options") or [])).lower()
            if not all(w in hay for w in words):
                continue
        found.append(q)
    found.sort(key=lambda q: (-q["year"], q["exam"], q.get("paper") or "", q.get("n") or 0))
    return {"total": len(found), "questions": [_brief(q) | {"topicIds": q.get("topicIds", []), "subjectId": q.get("subjectId")}
                                               for q in found[:limit]]}


def patterns(subject_id, recent_years=5):
    """How UPSC asked a subject recently: prelims format mix and mains directives/marks, for the question framer."""
    data = load()
    latest = max(data.get("years") or [0])
    rel = [q for q in data.get("questions", [])
           if q["year"] > latest - recent_years and any(subject_of(t) == subject_id for t in q.get("topicIds", []))]
    formats, directives, marks = {}, {}, {}
    for q in rel:
        if q["exam"] == "prelims":
            formats[q.get("format", "single")] = formats.get(q.get("format", "single"), 0) + 1
        else:
            if q.get("directive"):
                directives[q["directive"]] = directives.get(q["directive"], 0) + 1
            if q.get("marks"):
                marks[str(q["marks"])] = marks.get(str(q["marks"]), 0) + 1
    return {"years": [latest - recent_years + 1, latest], "prelimsFormats": formats,
            "mainsDirectives": dict(sorted(directives.items(), key=lambda kv: -kv[1])[:8]), "mainsMarks": marks}
