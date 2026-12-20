"""Review cycles: weekly, bi-weekly, monthly and quarterly progress snapshots + question plans.

Pure functions over the tracker data (no Flask). The app shows the snapshot on the Reviews page;
the scheduled question-framer run (tools/review_snapshot.py + the upsc-question-framer skill)
turns the same snapshot into a question paper and an answer key.

Calendar (all dates IST):
- Monthly weekend = the month's last Saturday and the Sunday after it. In Mar, Jun, Sep and Dec it is
  the quarterly weekend instead. Saturday is the Prelims paper, Sunday the Mains paper.
- Every other Sunday alternates weekly / bi-weekly (counted from the first Sunday on or after the start).
- Reviews run from the start date until the Hard Lock; after that full mocks and note sweeps take over.
"""

from datetime import timedelta

import engine
import prelims as prelims_sheets
import pyq
from engine import add_days, d, iso

CYCLES = ("weekly", "biweekly", "monthly", "quarterly")
CYCLE_LABELS = {"weekly": "Weekly review", "biweekly": "Bi-weekly review", "monthly": "Monthly review",
                "quarterly": "Quarterly review"}
QUARTER_MONTHS = (3, 6, 9, 12)

# Prelims MCQs: per topic in the window, clamped to (min, max). Monthly/quarterly mirror the real 100-question paper.
PRELIMS_RULES = {
    "weekly": {"perTopic": 5, "min": 15, "max": 40},
    "biweekly": {"perTopic": 4, "min": 30, "max": 50},
    "monthly": {"perTopic": 10, "min": 30, "max": 100},
    "quarterly": {"perTopic": 8, "min": 50, "max": 100},
}
MAINS_MAX = {"weekly": 4, "biweekly": 5, "monthly": 10, "quarterly": 20}
# Weekly and bi-weekly papers test each topic in depth: at least 30 MCQs and 2 Mains questions per topic.
# Weak and often-asked topics get 45 (a 1.5x boost, not stacked, so a week stays sittable); a topic still being learned gets half. Cross-topic
# questions come on top. Monthly and quarterly papers keep the totals in PRELIMS_RULES and MAINS_MAX.
PER_TOPIC_CYCLES = ("weekly", "biweekly")
PER_TOPIC_PRELIMS = {"min": 30, "max": 45}
PER_TOPIC_MAINS = 2
PER_TOPIC_MAINS_MAX = 12                  # safety cap for an unusually busy week
CROSS_SHARE = {"weekly": 0.10, "biweekly": 0.15, "monthly": 0.20, "quarterly": 0.30}
OLDER_SHARE = {"monthly": 0.20}          # share of the monthly paper drawn from topics finished before the month
FIX_NOTES_MINUTES = {"weekly": 45, "biweekly": 60, "monthly": 120, "quarterly": 150}
MCQ_SIT_MINUTES = 1.2                     # 100 questions in 2 hours
MCQ_ANALYSE_MINUTES = 0.6                 # go through each question, log the wrong ones
MAINS_SIT_MINUTES = {10: 7, 15: 11}       # 150 / 250 words
MAINS_ANALYSE_MINUTES = 5

# Stage tiers decide which Prelims formats a topic may get. Every format UPSC has used in GS-I
# since 2023 is here (checked against data/pyq/pyq.json): Statement-I/II/III arrived in 2024-25,
# List-I/List-II matching came back in 2026, "how many of the above" items and pairs since 2023.
TIER_FORMATS = {
    "new": ["direct", "two-statement", "statement-select", "how-many-items"],
    "consolidating": ["how-many-statements", "two-statement", "statement-select", "pair-matching", "statement-I-II",
                      "how-many-items", "direct"],
    "mature": ["how-many-statements", "statement-I-II", "statement-I-II-III", "pair-matching", "match-list",
               "how-many-items", "statement-select", "assertion-reason", "ordering", "two-statement", "direct"],
}
PRELIMS_FORMATS = {
    "direct": "Single correct answer (definition, fact, provision, location); may use a NOT / incorrect stem",
    "two-statement": "Two statements: 1 only / 2 only / both / neither",
    "statement-select": "Three statements, pick the code: 1 and 2 only / 2 and 3 only / 1 and 3 only / 1, 2 and 3",
    "how-many-statements": "Three or four statements: how many are correct (only one / only two / all three / none)",
    "how-many-items": "A list of items (bodies, places, species, schemes): how many of the above fit the description",
    "statement-I-II": "Statement-I and Statement-II: both correct and II explains I / both correct, II does not explain I / I correct II wrong / I wrong II correct",
    "statement-I-II-III": "Statement-I with Statements II and III: both explain I / only one explains I / only one is correct / neither is correct",
    "pair-matching": "Three or four pairs (or rows): how many are correctly matched",
    "match-list": "List-I with List-II, choose the A-B-C-D code",
    "assertion-reason": "Assertion (A) and Reason (R)",
    "ordering": "Arrange in chronological / north-to-south / sequence order",
    "cross-topic": "Statements or pairs that combine facts from two linked topics",
}
# Rough share of each format in UPSC GS-I 2023-2026. The plan sets a format for every MCQ so the
# paper mirrors this mix, every allowed format shows up when the paper is long enough, and the rare
# ones rotate in from week to week on short papers.
FORMAT_SHARE = {
    "how-many-statements": 24, "direct": 14, "two-statement": 11, "statement-I-II": 11, "statement-select": 8,
    "how-many-items": 8, "pair-matching": 8, "statement-I-II-III": 6, "match-list": 4, "ordering": 3,
    "assertion-reason": 3,
}
CROSS_FORMATS = ["how-many-statements", "pair-matching", "statement-select", "statement-I-II", "match-list"]
NEGATIVE_STEM_SHARE = 0.08                # about 1 in 12 MCQs asks "which is NOT correct" (common in 2025-26)

# Mains directive words, in four answer shapes. Each Mains item in the plan gets one, rotated so
# every shape appears across a paper and every word across the weeks.
DIRECTIVE_GROUPS = {
    "describe": {"shape": "Facts: what it is, its features, no verdict",
                 "words": ["Explain", "Elucidate", "Describe", "Enumerate", "Highlight", "Outline", "What do you understand by"]},
    "analyse": {"shape": "Parts and links: more than one side, causes and effects, light verdict",
                "words": ["Discuss", "Examine", "Analyse", "Comment"]},
    "judge": {"shape": "Both sides with evidence, then a clear verdict",
              "words": ["Critically examine", "Critically analyse", "Evaluate", "Assess", "To what extent",
                        "Justify", "Do you agree"]},
    "compare": {"shape": "Side by side: similarities, differences or the relationship, ideally a table",
                "words": ["Compare and contrast", "Distinguish between", "Bring out the relationship between"]},
}
TIER_DIRECTIVE_GROUPS = {
    "new": ["describe", "analyse", "compare"],
    "consolidating": ["analyse", "judge", "compare", "describe"],
    "mature": ["judge", "analyse", "compare", "describe"],
}
# How the question is framed, beyond the directive word.
MAINS_FRAMES = {
    "plain": "One issue, one directive",
    "two-part": "Two directives (e.g. 'Discuss X and suggest measures'): equal words for each part, under separate headings",
    "current-hook": "Anchored on a recent development, report or judgment",
    "no-directive": "A statement or quote with no directive word: answer it as 'Critically examine'",
    "data-based": "Built on a figure, index rank or survey finding the answer must interpret",
}
TIER_FRAMES = {
    "new": ["plain", "two-part"],
    "consolidating": ["plain", "two-part", "current-hook", "data-based"],
    "mature": ["current-hook", "two-part", "no-directive", "data-based", "plain"],
}
# The lead dimension each question should be built around, rotated so a paper is not all "economic".
MAINS_LENSES = ["constitutional-legal", "governance-administrative", "economic", "social", "political",
                "environmental", "ethical", "international", "science-technology", "historical", "security"]


def _rotate(items, seed):
    items = list(items)
    if not items:
        return items
    k = seed % len(items)
    return items[k:] + items[:k]


def _format_targets(total, available, seed):
    """Integer count per format for `total` MCQs: at least one of each when it fits, the rest by FORMAT_SHARE."""
    available = [f for f in FORMAT_SHARE if f in available]
    if not total or not available:
        return {}
    if total < len(available):
        # Not room for every format: keep the big ones, rotate the rest in by week.
        core = [f for f in available if FORMAT_SHARE[f] >= 10][:total]
        rest = _rotate([f for f in available if f not in core], seed)
        return {f: 1 for f in (core + rest)[:total]}
    targets = {f: 1 for f in available}
    left = total - len(available)
    weight = sum(FORMAT_SHARE[f] for f in available)
    raw = {f: left * FORMAT_SHARE[f] / weight for f in available}
    for f in available:
        targets[f] += int(raw[f])
    order = sorted(available, key=lambda f: (-(raw[f] - int(raw[f])), -FORMAT_SHARE[f]))
    for f in order[:total - sum(targets.values())]:
        targets[f] += 1
    return targets


def assign_formats(slots, seed=0):
    """Give every MCQ slot a format. slots: list of (key, count, allowed formats).

    Returns ({key: [format, ...]}, {format: count}). The paper follows the UPSC mix within what
    each topic's stage allows, and a topic with several questions gets different formats.
    """
    total = sum(count for _, count, _ in slots)
    available = {f for _, count, allowed in slots if count for f in allowed}
    targets = _format_targets(total, available, seed)
    used = {f: 0 for f in FORMAT_SHARE}
    out = {key: [] for key, _, _ in slots}
    # Topics with the fewest allowed formats choose first, one question at a time (round robin).
    queue = sorted([s for s in slots if s[1]], key=lambda s: (len(s[2]), str(s[0])))
    remaining = {key: count for key, count, _ in queue}
    tie = {f: i for i, f in enumerate(_rotate(list(FORMAT_SHARE), seed))}
    while any(remaining.values()):
        for key, _, allowed in queue:
            if not remaining[key]:
                continue
            mine = out[key]
            pick = max(allowed, key=lambda f: (targets.get(f, 0) - used.get(f, 0) > 0, f not in mine,
                                               targets.get(f, 0) - used.get(f, 0), -tie.get(f, 99)))
            mine.append(pick)
            used[pick] = used.get(pick, 0) + 1
            remaining[key] -= 1
    return out, {f: n for f, n in used.items() if n}


def assign_directives(items, seed=0):
    """Set directive, directiveGroup, frame and lens on each Mains plan item, rotating all three.

    Every directive shape the items' stages allow appears before any repeats; the word inside a
    shape and the frame and lens rotate with `seed`, so consecutive papers ask differently.
    """
    group_used = {g: 0 for g in DIRECTIVE_GROUPS}
    frame_used = {f: 0 for f in MAINS_FRAMES}
    group_tie = {g: i for i, g in enumerate(_rotate(list(DIRECTIVE_GROUPS), seed))}
    frame_tie = {f: i for i, f in enumerate(_rotate(list(MAINS_FRAMES), seed))}
    word_turn = {g: seed for g in DIRECTIVE_GROUPS}
    lenses = _rotate(MAINS_LENSES, seed * 3)
    order = sorted(range(len(items)), key=lambda i: (len(TIER_DIRECTIVE_GROUPS[items[i]["tier"]]), i))
    for n, index in enumerate(order):
        item = items[index]
        tier = item["tier"]
        allowed = TIER_DIRECTIVE_GROUPS[tier]
        if item.get("crossTopic") and "compare" in allowed:
            allowed = ["compare", "judge", "analyse"]
        group = min(allowed, key=lambda g: (group_used[g], group_tie[g]))
        group_used[group] += 1
        words = DIRECTIVE_GROUPS[group]["words"]
        word = words[word_turn[group] % len(words)]
        word_turn[group] += 1
        # A question with no directive word is answered as "Critically examine", so only judge items get it.
        frames = [f for f in TIER_FRAMES[tier] if (f != "no-directive" or group == "judge")
                  and (f != "data-based" or item.get("paper") != "GS4")]
        frame = min(frames, key=lambda f: (frame_used[f], frame_tie[f]))
        frame_used[frame] += 1
        item.update({"directive": word if frame != "no-directive" else None, "directiveGroup": group,
                     "answerShape": DIRECTIVE_GROUPS[group]["shape"], "frame": frame, "lens": lenses[n % len(lenses)]})
    return items


def _tier(stage):
    if stage in (None, "L0", "R1", "R3"):
        return "new"
    if stage in ("R7", "R15", "RC1", "RC2"):
        return "consolidating"
    return "mature"  # R30 and maintenance (M1, M2...)


def last_saturday(year, month):
    first_next = d(f"{year + (month == 12):04d}-{month % 12 + 1:02d}-01")
    day = first_next - timedelta(days=1)
    while day.weekday() != 5:
        day -= timedelta(days=1)
    return day


def review_cycle(day, settings):
    """The review that falls on `day`: {"cycle", "part", "saturday"} or None.

    part = "prelims" (monthly/quarterly Saturday), "mains" (their Sunday) or "both" (weekly/bi-weekly Sunday).
    """
    day = d(day)
    kd = engine.key_dates(settings)
    if iso(day) < settings["startDate"] or iso(day) >= kd["lock"] or day.weekday() not in (5, 6):
        return None
    saturday = day if day.weekday() == 5 else day - timedelta(days=1)
    if saturday == last_saturday(saturday.year, saturday.month) and not _too_early(saturday, settings):
        cycle = "quarterly" if saturday.month in QUARTER_MONTHS else "monthly"
        return {"cycle": cycle, "part": "prelims" if day.weekday() == 5 else "mains", "saturday": iso(saturday)}
    if day.weekday() != 6:
        return None
    start = d(settings["startDate"])
    first_sunday = start + timedelta(days=(6 - start.weekday()) % 7)
    weeks = (day - first_sunday).days // 7
    return {"cycle": "biweekly" if weeks % 2 == 1 else "weekly", "part": "both", "saturday": iso(saturday)}


def _too_early(saturday, settings):
    """A monthly / quarterly review needs a few weeks of study behind it; before that it stays a normal weekend."""
    try:
        weeks = float(settings.get("reviewMinWeeks", 6) or 0)
    except (TypeError, ValueError):
        weeks = 6
    return (saturday - d(settings["startDate"])).days < weeks * 7


def next_review(today, settings, horizon=70):
    day = d(today)
    for _ in range(horizon):
        found = review_cycle(day, settings)
        if found:
            return {**found, "date": iso(day)}
        day += timedelta(days=1)
    return None


def review_window(day, cycle_info):
    """(first, last) dates whose activity the review covers. The review day itself is not included."""
    cycle = cycle_info["cycle"]
    saturday = d(cycle_info["saturday"])
    if cycle == "weekly":
        return add_days(day, -7), add_days(day, -1)
    if cycle == "biweekly":
        return add_days(day, -14), add_days(day, -1)
    last = add_days(saturday, -1)
    if cycle == "monthly":
        return iso(saturday.replace(day=1)), last
    quarter_start = saturday.replace(month=saturday.month - 2, day=1)
    return iso(quarter_start), last


def _in(day, window):
    return bool(day) and window[0] <= day <= window[1]


def _topic_activity(data, subject, topic, window, today, off):
    """What happened to one topic inside the window, or None if nothing did."""
    state = engine.lifecycle(topic, off) if engine.is_learned(topic) else None
    history = {h.get("id"): h for h in (state["history"] if state else [])}
    stages = []
    for record in topic.get("retrievals", []):
        if not _in(record.get("date"), window):
            continue
        entry = history.get(record.get("id"), {})
        practice = [p for p in topic.get("practice", []) if p.get("id") in record.get("practiceIds", [])]
        stages.append({"date": record["date"], "stage": entry.get("stage"), "outcome": entry.get("outcome"),
                       "score": record.get("score"), "late": entry.get("late", 0),
                       "prelims": next(({k: p[k] for k in ("attempted", "correct", "wrong")} for p in practice
                                        if p.get("kind") == "prelims"), None),
                       "mains": next(({k: p.get(k) for k in ("question", "marks", "maxMarks")} for p in practice
                                      if p.get("kind") == "mains"), None)})
    loose = [p for p in topic.get("practice", []) if _in(p.get("date"), window) and not p.get("retrievalId")]
    minutes = sum(float(log.get("hours", 0) or 0) * 60 for log in data.get("studyLogs", [])
                  if log.get("topicId") == topic["id"] and _in(log.get("date"), window))
    learned_on = topic.get("completionDate") if _in(topic.get("completionDate"), window) else None
    checks = [c for c in topic.get("mainsChecks", []) if _in(c.get("date"), window)]
    if not (stages or loose or minutes >= 1 or learned_on or checks):
        return None
    return {"stages": sorted(stages, key=lambda s: s["date"]), "extraPractice": len(loose),
            "learningMinutes": int(round(minutes)), "learnedOn": learned_on, "mainsChecks": len(checks)}


def _topic_card(data, subject, topic, today, off, repairs):
    state = engine.lifecycle(topic, off) if engine.is_learned(topic) else None
    stage = state["stage"] if state else ("L0" if topic.get("status") == "learning" else None)
    done_stages = [h["stage"] for h in state["history"]] if state else []
    practice = engine.practice_summary(topic, today)
    prelims_band = (practice.get("prelims") or {}).get("band")
    mains_band = (practice.get("mains") or {}).get("band")
    open_repairs = [r.get("note") or r.get("category") for r in repairs.get(topic["id"], [])]
    recent = state["history"][-3:] if state else []
    struggled = any(h.get("outcome") == "reset" or (h.get("score") is not None and float(h["score"]) < 50) for h in recent)
    weak = prelims_band in ("weak", "shaky") or mains_band in ("weak", "developing") or bool(open_repairs) or struggled
    source = topic.get("source") or {}
    return {
        "id": topic["id"], "name": topic["name"], "subjectId": subject["id"], "subjectName": subject["name"],
        "stream": subject.get("stream"), "paper": subject.get("paper"), "examType": topic.get("examType", "both"),
        "status": topic.get("status"), "learnedOn": topic.get("completionDate"),
        "lastStageDone": done_stages[-1] if done_stages else None, "stagesDone": done_stages,
        "nextStage": stage, "nextDue": state["due"] if state else None, "tier": _tier(done_stages[-1] if done_stages else stage),
        "mainsReady": bool(topic.get("mainsReady")),
        "prelimsGrip": (practice.get("prelims") or {}).get("grip"), "prelimsBand": prelims_band,
        "mainsRecent": (practice.get("mains") or {}).get("recent"), "mainsBand": mains_band,
        "openRepairs": open_repairs, "weak": weak,
        "syllabusNote": topic.get("notes") or "", "sourceCode": source.get("code"), "layer": source.get("layerName"),
        "relatedTopicIds": list(topic.get("relatedTopicIds", [])),
        "caLinks": len(topic.get("links", [])),
        "pyq": pyq.brief_for_plan(topic["id"], subject["id"]),
        "caWeight": pyq.ca_weight(topic["id"]),
        "prelimsProfile": prelims_sheets.topic_profile(data, topic["id"], today),
    }


def _allocate(total, weights):
    """Split `total` across keys in proportion to weights (largest remainder)."""
    if total <= 0 or not weights:
        return {key: 0 for key in weights}
    whole = sum(weights.values())
    raw = {key: total * w / whole for key, w in weights.items()}
    counts = {key: int(v) for key, v in raw.items()}
    for key in sorted(raw, key=lambda k: raw[k] - counts[k], reverse=True)[: total - sum(counts.values())]:
        counts[key] += 1
    return counts


def _cross_pairs(cards, limit):
    """Pairs of linked topics for cross-topic questions.

    Explicit tracker links first, then pairs across subjects, then pairs across chapters of one subject.
    Topics are spread out: no topic appears in a second pair until every topic that can pair has one.
    """
    by_id = {c["id"]: c for c in cards}
    tier_rank = {"mature": 0, "consolidating": 1, "new": 2}

    def chapter(card):
        return card["id"].rsplit("-", 1)[0]

    candidates, seen = [], set()
    for card in cards:
        for other in card["relatedTopicIds"]:
            if other in by_id and other != card["id"]:
                candidates.append((0, card, by_id[other]))
    ranked = sorted(cards, key=lambda c: (tier_rank[c["tier"]], c["id"]))
    for i, a in enumerate(ranked):
        for b in ranked[i + 1:]:
            if a["subjectId"] != b["subjectId"]:
                candidates.append((1, a, b))
            elif chapter(a) != chapter(b):
                candidates.append((2, a, b))
    candidates.sort(key=lambda x: x[0])
    pairs, used = [], {}
    max_use = 1
    while len(pairs) < limit and max_use <= max(1, limit):
        added = False
        for priority, a, b in candidates:
            if len(pairs) >= limit:
                break
            key = tuple(sorted((a["id"], b["id"])))
            if key in seen or used.get(a["id"], 0) >= max_use or used.get(b["id"], 0) >= max_use:
                continue
            seen.add(key)
            used[a["id"]] = used.get(a["id"], 0) + 1
            used[b["id"]] = used.get(b["id"], 0) + 1
            reason = ("linked in the tracker" if priority == 0 else
                      f"{by_id[key[0]]['subjectName']} × {by_id[key[1]]['subjectName']}" if priority == 1 else
                      f"within {by_id[key[0]]['subjectName']}")
            pairs.append({"topics": list(key), "names": [by_id[key[0]]["name"], by_id[key[1]]["name"]], "reason": reason})
            added = True
        if not added or len(pairs) < limit:
            max_use += 1
        if not candidates:
            break
    return pairs[:limit]


def _pyq_factor(card):
    """Topics UPSC asks often (PYQ weight high) get 1.5x the questions; rarely asked ones 0.75x."""
    hint = card.get("pyq") or {}
    return pyq.WEIGHT_FACTOR.get(hint.get("weight"), 1.0)


CA_WEIGHT_FACTOR = {"high": 3.0, "medium": 2.0, "low": 1.0, None: 0.5}
CA_EXAM_YEAR_MAINS = 0.40
CA_SPRINT_MAINS = 0.50


def ca_share(day, data, settings=None):
    """How much of a review paper should carry a current-affairs angle on `day`.

    locked (before daily CA opens): none.  early (CA open to 30 Jun of the year before Prelims):
    Prelims 10%, Mains 15%, mature topics only.  build (Jul-Dec of that year): 20% / 30%.
    exam-year (1 Jan to Prelims): Prelims at the share UPSC actually set in the last three papers,
    Mains 40%.  mains-sprint (after Prelims): Mains 50%.
    """
    settings = settings or engine.settings_of(data)
    kd = engine.key_dates(settings)
    day = iso(day)
    unlock = engine.ca_unlock_date(data, settings)
    year = int(kd["prelims"][:4])
    early_end, build_end = f"{year - 1}-06-30", f"{year - 1}-12-31"
    if day < unlock:
        phase, prelims, mains, mature_only = "locked", 0.0, 0.0, True
        label = f"No CA questions yet: they start when daily current affairs opens ({d(unlock).strftime('%-d %b %Y')})"
    elif day <= early_end:
        phase, prelims, mains, mature_only = "early", 0.10, 0.15, True
        label = "Early CA: a few hooks on mature topics"
    elif day <= build_end:
        phase, prelims, mains, mature_only = "build", 0.20, 0.30, False
        label = "Building CA integration"
    elif day < kd["prelims"]:
        measured = pyq.recent_ca_share("prelims")
        phase, prelims, mains, mature_only = "exam-year", (measured or 25) / 100, CA_EXAM_YEAR_MAINS, False
        label = f"Exam year: Prelims at UPSC's recent CA share ({measured}%)" if measured else "Exam year"
    else:
        phase, prelims, mains, mature_only = "mains-sprint", 0.0, CA_SPRINT_MAINS, False
        label = "Mains sprint: half the questions CA-integrated"
    return {"phase": phase, "label": label, "unlock": unlock, "prelimsShare": round(prelims, 3),
            "mainsShare": round(mains, 3), "matureOnly": mature_only}


def _ca_eligible(tier, ca):
    return tier == "mature" if ca["matureOnly"] else tier != "new"


def _spread_ca(count, entries, capacity, weight):
    """Hand out `count` CA questions one at a time to the entry with the most weight per CA already given."""
    given = {key: 0 for key in entries}
    for _ in range(count):
        open_keys = [k for k in entries if given[k] < capacity[k]]
        if not open_keys:
            break
        best = max(open_keys, key=lambda k: (weight[k] / (1 + given[k]), k))
        given[best] += 1
    return given


def apply_ca_share(plan, cards, ca):
    """Mark which Prelims questions and Mains items carry a CA angle, weighted by each topic's CA weight."""
    by_id = {c["id"]: c for c in cards}
    summary = {**ca, "prelimsCount": 0, "mainsCount": 0}
    pre = plan.get("prelims")
    if pre and ca["prelimsShare"]:
        entries = [x for x in pre["perTopic"] + pre["olderTopics"] if _ca_eligible(x["tier"], ca)]
        keys = list(range(len(entries)))
        want = int(round(pre["total"] * ca["prelimsShare"]))
        given = _spread_ca(want, keys, {k: entries[k]["count"] for k in keys},
                           {k: CA_WEIGHT_FACTOR.get((by_id.get(entries[k]["topicId"]) or {}).get("caWeight"), 0.5) for k in keys})
        for k, n in given.items():
            if n:
                entries[k]["caCount"] = n
        summary["prelimsCount"] = sum(given.values())
    mains = plan.get("mains")
    if mains and ca["mainsShare"]:
        def item_weight(item):
            return max(CA_WEIGHT_FACTOR.get((by_id.get(t) or {}).get("caWeight"), 0.5) for t in item["topicIds"])
        eligible = [i for i in mains["items"] if _ca_eligible(i["tier"], ca)]
        want = min(len(eligible), int(round(mains["total"] * ca["mainsShare"])))
        for item in sorted(eligible, key=item_weight, reverse=True)[:want]:
            item["caIntegrated"] = True
        summary["mainsCount"] = want
    plan["ca"] = summary
    return plan


def question_plan(cycle, part, touched, older, floor=True, seed=0):
    """How many questions of which kind, per topic, plus the time budget for the review.

    `seed` (the review date's week number) rotates formats and directive words between papers.
    """
    prelims_rule = PRELIMS_RULES[cycle]
    pool = touched if cycle != "quarterly" else touched + older
    learned_pool = [c for c in pool if c["learnedOn"]]
    want_prelims = part in ("prelims", "both")
    want_mains = part in ("mains", "both")
    plan = {"prelims": None, "mains": None}

    per_topic_mode = cycle in PER_TOPIC_CYCLES and floor
    # Mains-only topics (Sociology, Ethics, some IR / Society / World History topics) get no Prelims MCQs.
    ppool = [c for c in pool if c["examType"] != "mains"]
    polder = [c for c in older if c["examType"] != "mains"]
    if want_prelims and ppool and per_topic_mode:
        subjects = {c["subjectId"] for c in ppool}
        cross_cards = [c for c in ppool if c["learnedOn"]]
        counts = {}
        for c in ppool:
            weight = (2 if c["weak"] else 1) * _pyq_factor(c)
            count = min(PER_TOPIC_PRELIMS["max"], max(PER_TOPIC_PRELIMS["min"], int(round(PER_TOPIC_PRELIMS["min"] * weight))))
            counts[c["id"]] = count if c["learnedOn"] else count // 2
        main_count = sum(counts.values())
        cross = int(round(main_count * CROSS_SHARE[cycle])) if len(subjects) >= 2 and len(cross_cards) >= 2 else 0
        total, older_count, polder = main_count + cross, 0, []
    if want_prelims and ppool and not per_topic_mode:
        # floor=False (maintenance papers): no minimum, so one old topic doesn't get 30 questions.
        total = max(prelims_rule["min"] if floor else 5, min(prelims_rule["max"], prelims_rule["perTopic"] * len(ppool)))
        if cycle == "monthly" and polder:
            older_count = int(round(total * OLDER_SHARE["monthly"]))
        else:
            older_count = 0
        subjects = {c["subjectId"] for c in ppool + (polder if older_count else [])}
        cross_cards = [c for c in ppool + (polder if cycle in ("monthly", "quarterly") else []) if c["learnedOn"]]
        cross = int(round(total * CROSS_SHARE[cycle])) if len(subjects) >= 2 and len(cross_cards) >= 2 else 0
        main_count = total - older_count - cross
        # Weak topics get double weight; topics still being learned get half.
        weights = {c["id"]: (2 if c["weak"] else 1) * (0.5 if not c["learnedOn"] else 1) * _pyq_factor(c) for c in ppool}
        counts = _allocate(main_count, weights)
    if want_prelims and ppool:
        per_topic = [{"topicId": c["id"], "topicName": c["name"], "subjectName": c["subjectName"],
                      "count": counts[c["id"]], "tier": c["tier"], "formats": TIER_FORMATS[c["tier"]],
                      "note": "still being learned: only basics from the part covered" if not c["learnedOn"] else "",
                      "pyqWeight": (c.get("pyq") or {}).get("weight")}
                     for c in ppool if counts.get(c["id"])]
        older_part = []
        if older_count:
            older_weights = {c["id"]: (2 if c["weak"] else 1) * _pyq_factor(c) for c in polder}
            older_counts = _allocate(older_count, older_weights)
            older_part = [{"topicId": c["id"], "topicName": c["name"], "subjectName": c["subjectName"],
                           "count": older_counts[c["id"]], "tier": c["tier"], "formats": TIER_FORMATS[c["tier"]]}
                          for c in polder if older_counts.get(c["id"])]
        pairs = _cross_pairs(cross_cards, max(1, cross)) if cross else []
        slots = [(("t", x["topicId"]), x["count"], x["formats"]) for x in per_topic]
        slots += [(("o", x["topicId"]), x["count"], x["formats"]) for x in older_part]
        if cross:
            slots.append((("x", ""), cross, CROSS_FORMATS))
        chosen, mix = assign_formats(slots, seed)
        for x in per_topic:
            x["formatSlots"] = chosen[("t", x["topicId"])]
        for x in older_part:
            x["formatSlots"] = chosen[("o", x["topicId"])]
        plan["prelims"] = {"total": total, "perTopic": per_topic, "olderTopics": older_part,
                           "crossTopic": {"count": cross, "pairs": pairs, "formatSlots": chosen.get(("x", ""), [])},
                           "formatMix": mix, "negativeStems": max(1, int(round(total * NEGATIVE_STEM_SHARE)))}

    if want_mains:
        eligible = [c for c in pool if c["learnedOn"] and c["examType"] in ("both", "mains")]
        if cycle in ("monthly", "quarterly"):
            eligible += [c for c in older if c["examType"] in ("both", "mains") and c not in eligible]
        cap = MAINS_MAX[cycle]
        if per_topic_mode:
            total = min(PER_TOPIC_MAINS_MAX, len(eligible) * PER_TOPIC_MAINS)
        else:
            total = min(cap, len(eligible) * (1 if cycle in ("weekly", "biweekly") else 2))
        if total:
            subjects = {c["subjectId"] for c in eligible}
            mature = [c for c in eligible if c["tier"] != "new"]
            cross = int(round(total * CROSS_SHARE[cycle])) if len(subjects) >= 2 and len(mature) >= 2 else 0
            weights = {c["id"]: (2 if c["weak"] else 1) * _pyq_factor(c) for c in eligible}
            if per_topic_mode:
                # Two questions on every topic; cross-topic questions are extra.
                counts = {c["id"]: PER_TOPIC_MAINS for c in eligible}
                while sum(counts.values()) > total:
                    counts[min(counts, key=lambda k: (weights[k], -counts[k]))] -= 1
            else:
                counts = _allocate(total - cross, weights)
            items = []
            for card in eligible:
                for _ in range(counts.get(card["id"], 0)):
                    marks = 10 if card["tier"] == "new" else 15
                    items.append({"topicIds": [card["id"]], "topicNames": [card["name"]], "subjectName": card["subjectName"],
                                  "paper": card["paper"], "marks": marks, "words": 150 if marks == 10 else 250,
                                  "tier": card["tier"]})
            for pair in _cross_pairs(mature, cross):
                items.append({"topicIds": pair["topics"], "topicNames": pair["names"], "subjectName": pair["reason"],
                              "paper": None, "marks": 15, "words": 250, "tier": "mature", "crossTopic": True})
            if cycle == "quarterly" and len(items) == 20:
                # A full paper: 10 ten-markers then 10 fifteen-markers.
                items.sort(key=lambda i: i["marks"])
                for index, item in enumerate(items):
                    item["marks"], item["words"] = (10, 150) if index < 10 else (15, 250)
            assign_directives(items, seed)
            plan["mains"] = {"total": len(items), "items": items, "totalMarks": sum(i["marks"] for i in items),
                             "directiveMix": _count(i["directiveGroup"] for i in items),
                             "frameMix": _count(i["frame"] for i in items)}

    mcqs = plan["prelims"]["total"] if plan["prelims"] else 0
    mains_items = plan["mains"]["items"] if plan["mains"] else []
    sit = mcqs * MCQ_SIT_MINUTES + sum(MAINS_SIT_MINUTES[i["marks"]] for i in mains_items)
    analyse = mcqs * MCQ_ANALYSE_MINUTES + len(mains_items) * MAINS_ANALYSE_MINUTES
    fix = FIX_NOTES_MINUTES[cycle] // (2 if part in ("prelims", "mains") else 1) if (mcqs or mains_items) else 0
    plan["time"] = {"sitMinutes": int(round(sit)), "analyseMinutes": int(round(analyse)), "fixNotesMinutes": fix,
                    "totalMinutes": int(round(sit + analyse + fix))}
    return plan


def _count(values):
    out = {}
    for value in values:
        out[value] = out.get(value, 0) + 1
    return out


def snapshot(data, day, cycle_info=None, today=None):
    """Progress snapshot for the review on `day` (or a preview when no review falls on it)."""
    settings = engine.settings_of(data)
    kd = engine.key_dates(settings)
    day = iso(day)
    today = today or day
    info = cycle_info or review_cycle(day, settings)
    if not info:
        return {"date": day, "cycle": None}
    window = review_window(day, info)
    off = frozenset(data.get("offDays", []))
    repairs = {}
    for repair in data.get("repairs", []):
        if not repair.get("done") and repair.get("topicId"):
            repairs.setdefault(repair["topicId"], []).append(repair)
    touched, older = [], []
    for subject, topic in engine.all_topics(data):
        activity = _topic_activity(data, subject, topic, window, today, off)
        if activity:
            touched.append({**_topic_card(data, subject, topic, today, off, repairs), "activity": activity})
        elif engine.is_learned(topic) and topic["completionDate"] < window[0]:
            older.append(_topic_card(data, subject, topic, today, off, repairs))
    summary = {
        "topicsTouched": len(touched),
        "learned": sum(1 for c in touched if c["activity"]["learnedOn"]),
        "revisions": sum(len(c["activity"]["stages"]) for c in touched),
        "learningHours": round(sum(c["activity"]["learningMinutes"] for c in touched) / 60, 1),
        "weakTopics": [c["name"] for c in touched + older if c["weak"]],
        "stagesReached": {},
        "subjects": sorted({c["subjectName"] for c in touched}),
        "totalLearned": sum(1 for _, t in engine.all_topics(data) if engine.is_learned(t)),
        "tests": [{"date": t.get("date"), "kind": t.get("kind"), "score": t.get("score"), "maxScore": t.get("maxScore")}
                  for t in data.get("tests", []) if _in(t.get("date"), window)],
    }
    for card in touched:
        for stage in card["activity"]["stages"]:
            if stage["stage"]:
                summary["stagesReached"][stage["stage"]] = summary["stagesReached"].get(stage["stage"], 0) + 1
    phase = engine.phase_of(day, kd)
    test_format = engine.sunday_test(day, kd) if d(day).weekday() == 6 else None
    seed = d(day).toordinal() // 7
    plan = question_plan(info["cycle"], info["part"], touched, older, seed=seed)
    plan["mode"] = "progress"
    fallback_cards = []
    if not plan["prelims"] and not plan["mains"]:
        # No progress in the window. Revise earlier topics if there are any; otherwise
        # a PYQ warm-up on the topics coming up next, so the Sunday slot is never empty.
        if older:
            plan = question_plan(info["cycle"], info["part"], older, [], floor=False, seed=seed)
            plan["mode"] = "maintenance"
            fallback_cards = older
        else:
            upcoming = upcoming_cards(data, today, off, repairs)
            plan = warmup_plan(info["cycle"], info["part"], upcoming)
            fallback_cards = upcoming
    if plan.get("mode") != "pyq-warmup":
        apply_ca_share(plan, touched + older, ca_share(day, data, settings))
        add_strengthen(plan, data, info["cycle"], today)
    summary["noProgress"] = not touched
    return {
        "date": day, "cycle": info["cycle"], "label": CYCLE_LABELS[info["cycle"]], "part": info["part"],
        "window": {"from": window[0], "to": window[1]}, "phase": phase,
        "sundayTestFormat": test_format, "afterPrelims": day >= kd["prelims"],
        "summary": summary, "topics": touched, "olderTopics": older if info["cycle"] in ("monthly", "quarterly") else [],
        "questionPlan": plan, "formats": PRELIMS_FORMATS,
        "directives": DIRECTIVE_GROUPS, "frames": MAINS_FRAMES,
        "fallbackTopics": fallback_cards,
        "pyqPatterns": {sid: pyq.patterns(sid) for sid in sorted({c["subjectId"] for c in touched + fallback_cards})
                        if sid in pyq.load().get("subjectsTagged", [])},
    }


def add_strengthen(plan, data, cycle, today):
    """Extra MCQs on your weakest topic × format spots from marked Prelims answer sheets (any learned topic,
    not only this window's). They come after the main Prelims questions as their own section."""
    pre = plan.get("prelims")
    if not pre:
        return plan
    extra = prelims_sheets.strengthen_plan(data, today, cycle=cycle)
    pre["strengthen"] = extra
    if extra["count"]:
        time = plan["time"]
        time["sitMinutes"] += int(round(extra["count"] * MCQ_SIT_MINUTES))
        time["analyseMinutes"] += int(round(extra["count"] * MCQ_ANALYSE_MINUTES))
        time["totalMinutes"] = time["sitMinutes"] + time["analyseMinutes"] + time["fixNotesMinutes"]
    return plan


WARMUP_PER_STREAM = 3      # topics coming up next, per stream
WARMUP_PRELIMS = {"weekly": 15, "biweekly": 20, "monthly": 30, "quarterly": 30}
WARMUP_MAINS = {"weekly": 2, "biweekly": 3, "monthly": 4, "quarterly": 4}


def upcoming_cards(data, today, off, repairs):
    """The next few topics in each stream that are not learned yet (the ones a warm-up should preview)."""
    streams = []
    for stream in ("gs", "s2"):
        picked = []
        for subject in engine.ordered_subjects(data, stream):
            for topic in subject.get("topics", []):
                if len(picked) >= WARMUP_PER_STREAM:
                    break
                if engine.is_learned(topic) or topic.get("status") == "parked":
                    continue
                picked.append(_topic_card(data, subject, topic, today, off, repairs))
        streams.append(picked)
    # Alternate the streams so a short paper still previews both.
    cards = []
    for index in range(WARMUP_PER_STREAM):
        cards += [picked[index] for picked in streams if index < len(picked)]
    return cards


def warmup_plan(cycle, part, cards):
    """Real PYQs on the upcoming topics, picked from the database: a preview of how UPSC asks them.

    Used when nothing was learned or revised in the window and no earlier topic exists. The framer
    reprints these exact questions (they are official), writes the answer key, and adds what to look
    for while learning each topic.
    """
    plan = {"mode": "pyq-warmup", "prelims": None, "mains": None}
    want_prelims = part in ("prelims", "both")
    want_mains = part in ("mains", "both")
    by_topic = {c["id"]: pyq.questions_for(c["id"]) for c in cards}
    if want_prelims:
        pools = {tid: [q for q in qs if q["exam"] == "prelims"] for tid, qs in by_topic.items()}
        chosen = _round_robin(pools, WARMUP_PRELIMS[cycle])
        if chosen:
            names = {c["id"]: c for c in cards}
            plan["prelims"] = {"total": len(chosen), "pyqIds": [q["id"] for q in chosen],
                               "perTopic": [{"topicId": tid, "topicName": names[tid]["name"], "subjectName": names[tid]["subjectName"],
                                             "count": sum(1 for q in chosen if tid in q["topicIds"] and q["id"] in ids),
                                             "tier": "new", "formats": ["pyq"], "note": "official PYQ, not learned yet",
                                             "pyqWeight": (names[tid].get("pyq") or {}).get("weight")}
                                            for tid, ids in _ids_by_topic(chosen, pools).items()],
                               "olderTopics": [], "crossTopic": {"count": 0, "pairs": []}}
    if want_mains:
        pools = {tid: [q for q in qs if q["exam"] == "mains"] for tid, qs in by_topic.items()}
        chosen = _round_robin(pools, WARMUP_MAINS[cycle])
        if chosen:
            names = {c["id"]: c for c in cards}
            items = []
            for q in chosen:
                marks = q.get("marks") or 10
                if marks not in MAINS_SIT_MINUTES:
                    marks = 15 if marks > 10 else 10
                tids = [t for t in q["topicIds"] if t in names]
                items.append({"topicIds": tids, "topicNames": [names[t]["name"] for t in tids],
                              "subjectName": names[tids[0]]["subjectName"] if tids else "", "paper": q.get("paper"),
                              "marks": marks, "words": 150 if marks == 10 else 250, "tier": "new", "pyqId": q["id"]})
            plan["mains"] = {"total": len(items), "items": items, "totalMarks": sum(i["marks"] for i in items)}
    mcqs = plan["prelims"]["total"] if plan["prelims"] else 0
    mains_items = plan["mains"]["items"] if plan["mains"] else []
    sit = mcqs * MCQ_SIT_MINUTES + sum(MAINS_SIT_MINUTES[i["marks"]] for i in mains_items)
    analyse = mcqs * MCQ_ANALYSE_MINUTES + len(mains_items) * MAINS_ANALYSE_MINUTES
    plan["time"] = {"sitMinutes": int(round(sit)), "analyseMinutes": int(round(analyse)), "fixNotesMinutes": 0,
                    "totalMinutes": int(round(sit + analyse))}
    return plan


def _round_robin(pools, limit):
    """Newest-first questions taken one topic at a time, without repeats."""
    chosen, seen = [], set()
    queues = {tid: list(qs) for tid, qs in pools.items()}
    while len(chosen) < limit and any(queues.values()):
        for tid in list(queues):
            while queues[tid] and queues[tid][0]["id"] in seen:
                queues[tid].pop(0)
            if queues[tid] and len(chosen) < limit:
                q = queues[tid].pop(0)
                seen.add(q["id"])
                chosen.append(q)
    return chosen


def _ids_by_topic(chosen, pools):
    result = {}
    for tid, qs in pools.items():
        ids = {q["id"] for q in qs} & {q["id"] for q in chosen}
        if ids:
            result[tid] = ids
    return result


def review_slots(day, settings):
    """Calendar text for a review day: what the test lane and the reserved block hold."""
    info = review_cycle(day, settings)
    if not info:
        return None
    label = CYCLE_LABELS[info["cycle"]]
    if info["part"] == "prelims":
        return {**info, "label": label, "title": f"{label}: Prelims paper",
                "steps": ["Open Reviews → this review's question paper (PDF)",
                          "Sit the Prelims paper under time (about 2 h for 100 questions)",
                          "Check with the answer key; log every wrong answer in Tests & Errors (about 1 h)",
                          "Fix the gaps in your OneNote pages (about 1 h)"]}
    if info["part"] == "mains":
        return {**info, "label": label, "title": f"{label}: Mains paper",
                "steps": ["Open Reviews → this review's Mains questions (PDF)",
                          "Write the answers under time (7 min per 10-marker, 11 min per 15-marker)",
                          "Then, in your reserved block: compare with the answer key, log errors and fix notes"]}
    return {**info, "label": label, "title": f"{label} paper",
            "steps": ["Open Reviews → this week's question paper (PDF)",
                      "Sit it under time: MCQs first, then the Mains answers",
                      "Check with the answer key and log every wrong answer in Tests & Errors"]}
