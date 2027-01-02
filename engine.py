"""UPSC CSE planning engine.

Implements docs/STRATEGY_2028.md as pure functions over the tracker data dict:
calendar & phases, walled day lanes, the GS Core / Stream 2 learning streams,
the integrated topic lifecycle (L0 -> R1 -> R3 -> R7 -> R15 -> R30 -> M1, M2 ...),
score-driven gaps, overdue triage, the backlog guard, repairs, subject budgets,
pace-based projection and phase gates.

Nothing here touches Flask or the filesystem, so every rule is unit-testable.
"""

import copy
import json
import zlib
import os
import math
import re
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))

# ── Defaults ────────────────────────────────────────────────────────────────

DEFAULT_SETTINGS = {
    "weekdayHours": 4,
    "weekendHours": 8,
    "sundayReservedHours": 1.5,  # set aside every Sunday for the user's own plan; no tracker work goes here
    "saturdayReservedHours": 0,  # set aside every Saturday (e.g. for review-paper work); taken from learning first
    "monthlyReviewHours": 3,    # taken from the month's last Saturday for the monthly review's Prelims paper
    "quarterlyReviewHours": 4,  # the same Saturday in Mar, Jun, Sep and Dec (quarterly review)
    "reviewMinWeeks": 6,        # no monthly / quarterly review until this many weeks after the start date
    "reviewsFolderUrl": "",     # Google Drive folder with the review papers (shown on the Reviews page)
    # Extra GS Core hours on Wednesday and Friday, on top of weekdayHours, from extraGsFrom until the learning cutoff.
    # The day's own Stream 2 plan is untouched. 0 or no date = off.
    "extraGsHours": 0,
    "extraGsFrom": "",
    # A daily slot (one Mains answer + a few MCQs) on top of every day's hours, from dailyPracticeFrom until the
    # Hard Lock. 0 or no date = off.
    "dailyPracticeMinutes": 0,
    "dailyPracticeFrom": "",
    # One-subject period: until focusUntil (inclusive) every new topic comes from this subject and the other stream
    # waits. Ends early when the subject is finished. No subject or no date = off.
    "focusSubject": "",
    "focusUntil": "",
    "startDate": "2026-12-07",
    "examDates": {"prelims": "2028-05-28", "mains": "2028-08-25"},
    "examDatesProvisional": True,
    "lockDays": 31,          # Hard Lock = Prelims - 31 days (one free month)
    "cutoffDays": 30,        # Learning cutoff = Hard Lock - 30 days
    "phase1End": "2027-06-30",
    "mainsGateDate": "2027-12-31",
    "splitSwitchDate": "2027-09-01",   # Saturday alternates streams from here (50:50)
    "resetEvery": 10,        # every Nth week is a lighter reset week (0 = off)
    "guardDays": 7,          # backlog guard: any R-stage overdue more than this
    "paperALanguage": "",
    # Current affairs (blueprint §3.4, revised): no CA time until the gate subjects are learned
    # or the cap date, whichever comes first; their time goes to learning. Then daily CA opens and
    # the skipped months are covered from monthly magazines.
    "caGateSubjects": ["polity", "economy"],
    "caCapDate": "2027-07-01",
    "caMagazineHours": 3,
    # Optional 10-minute Indian Express quizzes on Today for subjects you have started:
    # Wednesday = Tuesday evening's Polity quiz, Friday = Thursday evening's Economy quiz.
    "ieQuizzes": True,
    # UPSC Essentials inbox: articles that came with suggested topics become CA links on their own.
    "caAutoAdd": True,
    "ntfy": {"enabled": False, "topic": "", "server": "https://ntfy.sh"},
}

# Blueprint §3.2–3.3 defaults for subjects already in the tracker.
SUBJECT_DEFAULTS = {
    "polity": {"stream": "gs", "order": 1, "budgetHours": 120, "paper": "GS2", "targetDate": "2027-02-20", "mainsGate": True},
    "economy": {"stream": "gs", "order": 2, "budgetHours": 110, "paper": "GS3", "targetDate": "2027-05-06", "mainsGate": True},
    "geography": {"stream": "gs", "order": 3, "budgetHours": 110, "paper": "GS1", "targetDate": "2027-07-18", "mainsGate": True},
    "environment": {"stream": "gs", "order": 4, "budgetHours": 60, "paper": "GS3", "targetDate": "2027-08-29", "mainsGate": True},
    "modern-history": {"stream": "gs", "order": 5, "budgetHours": 65, "paper": "GS1", "targetDate": "2027-10-25", "mainsGate": True},
    "sociology-1": {"stream": "s2", "order": 1, "budgetHours": 150, "paper": "OPT1", "targetDate": "2027-05-16", "mainsGate": True},
    "sociology-2": {"stream": "s2", "order": 2, "budgetHours": 120, "paper": "OPT2", "targetDate": "2027-09-22", "mainsGate": True},
}
STREAMS = ("gs", "s2")
STREAM_LABELS = {"gs": "GS Core", "s2": "Stream 2"}
PAPERS = ("GS1", "GS2", "GS3", "GS4", "OPT1", "OPT2", "ESSAY", "PRELIMS", "CSAT", "LANG")
DEFAULT_GUIDE_HOURS = 3.0

# ── Lifecycle constants (blueprint §4.2, §5) ────────────────────────────────

LADDER = ("R1", "R3", "R7", "R15", "R30")
BASE_GAP = {"L0": 1, "R1": 2, "R3": 4, "R7": 8, "R15": 15, "R30": 30, "M1": 60}
MAINTENANCE_GAP = 90
MAINTENANCE_CAP = 120
# Long gaps (R30 -> M1 and every M gap) are nudged per topic by up to this share, so a subject whose
# topics were learned in the same few weeks does not come back as one big wave every 90 days.
SPREAD_SHARE = 0.15
# (share of actual learning time, min minutes, max minutes)
STAGE_TIME = {
    "R1": (0.12, 20, 45), "R3": (0.05, 10, 20), "R7": (0.10, 20, 35),
    "R15": (0.05, 10, 20), "R30": (0.08, 15, 35), "M": (0.05, 10, 20),
    "RC1": (0.05, 10, 20), "RC2": (0.05, 10, 20),
}
REPAIR_MINUTES = 15
PRIORITY = {"R1": 0, "R3": 1, "RC1": 1, "RC2": 1, "R7": 2, "REPAIR": 3, "R15": 4, "R30": 5}
RATING_SCORES = {"hard": 55, "okay": 75, "easy": 88}
# Rubric /10 -> score, aligned with blueprint §5.1: >=8 extend, 6-7 keep, 4-5 shorten, <=3 reset.
RUBRIC_SCORES = {10: 100, 9: 94, 8: 87, 7: 80, 6: 72, 5: 64, 4: 55, 3: 45, 2: 30, 1: 15, 0: 0}
ERROR_CATEGORIES = ("concept", "memory", "misreading", "structure")

MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
LANE_LABELS = {
    "rev": "Revision", "learn": "Learning", "ca": "Current affairs", "test": "Test",
    "errlog": "Error log", "buffer": "Spillover buffer", "sweep": "Note sweep",
    "mock": "Mock exam", "csat": "CSAT", "review": "Post-mortem", "answers": "Answer writing",
    "essay": "Essay", "ethics": "Ethics case studies", "interview": "Interview prep",
    "reserved": "Reserved block", "extra": "Extra GS Core block", "practice": "Daily practice",
}
# Sunday lanes given up to the reserved block, first to last. The test or mock is kept longest.
SATURDAY_DROP_ORDER = ("learn", "sweep", "ca", "rev")
RESERVE_DROP_ORDER = ("buffer", "learn", "sweep", "errlog", "csat", "ca", "ethics", "review", "answers", "rev",
                      "essay", "test", "mock", "interview")


# ── Small helpers ───────────────────────────────────────────────────────────

def d(value):
    return date.fromisoformat(value) if isinstance(value, str) else value


def iso(value):
    return value.isoformat() if isinstance(value, date) else value


def add_days(value, days):
    return iso(d(value) + timedelta(days=days))


def today_ist():
    return datetime.now(IST).date().isoformat()


def settings_of(data):
    merged = copy.deepcopy(DEFAULT_SETTINGS)
    supplied = data.get("settings", {}) if isinstance(data, dict) else {}
    for key, value in supplied.items():
        if key == "examDates" and isinstance(value, dict):
            merged["examDates"].update({k: v for k, v in value.items() if v})
        elif key == "ntfy" and isinstance(value, dict):
            merged["ntfy"].update(value)
        else:
            merged[key] = value
    return merged


def key_dates(settings):
    prelims = settings["examDates"]["prelims"]
    lock = add_days(prelims, -int(settings["lockDays"]))
    return {
        "start": settings["startDate"],
        "phase1End": settings["phase1End"],
        "mainsGate": settings["mainsGateDate"],
        "cutoff": add_days(lock, -int(settings["cutoffDays"])),
        "lock": lock,
        "prelims": prelims,
        "mains": settings["examDates"]["mains"],
        "splitSwitch": settings["splitSwitchDate"],
    }


def phase_of(day, kd):
    day = iso(day)
    if day < kd["start"]:
        return {"id": "P0", "name": "Setup"}
    if day <= kd["phase1End"]:
        return {"id": "P1", "name": "Foundation"}
    if day <= kd["mainsGate"]:
        return {"id": "P2", "name": "Mains build"}
    if day < kd["cutoff"]:
        return {"id": "P3", "name": "Prelims conversion"}
    if day < kd["lock"]:
        return {"id": "P3", "name": "Static sweep"}
    if day <= kd["prelims"]:
        return {"id": "P4", "name": "Lock month"}
    if day <= kd["mains"]:
        return {"id": "P5", "name": "Mains sprint"}
    return {"id": "P6", "name": "Interview"}


def mains_relevant(topic):
    return topic.get("examType", "both") in ("both", "mains")


def prelims_relevant(topic):
    return topic.get("examType", "both") in ("both", "prelims")


def is_learned(topic):
    return topic.get("status") == "learned" and bool(topic.get("completionDate"))


def all_topics(data):
    for subject in data.get("subjects", []):
        for topic in subject.get("topics", []):
            yield subject, topic


def find_topic(data, topic_id):
    for subject, topic in all_topics(data):
        if topic["id"] == topic_id:
            return subject, topic
    return None, None


def ordered_subjects(data, stream=None):
    subjects = [s for s in data.get("subjects", []) if stream is None or s.get("stream", "gs") == stream]
    return sorted(subjects, key=lambda s: (STREAMS.index(s.get("stream", "gs")) if s.get("stream", "gs") in STREAMS else 9,
                                           s.get("order", 999), s.get("name", "")))


def timer_seconds(topic, now=None):
    started = topic.get("timerStartedAt")
    if not started:
        return 0.0
    try:
        stamp = datetime.fromisoformat(started.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        current = now if now is not None else datetime.now(timezone.utc).timestamp()
        return max(0.0, current - stamp.timestamp())
    except (TypeError, ValueError, OverflowError):
        return 0.0


def hours_index(data):
    """Logged learning hours per topic (timers excluded)."""
    index = {}
    for log in data.get("studyLogs", []):
        if log.get("kind", "learning") == "learning":
            index[log.get("topicId")] = index.get(log.get("topicId"), 0.0) + float(log.get("hours", 0) or 0)
    return index


def learning_hours(data, topic_id, include_timer=True, index=None):
    if index is not None:
        hours = index.get(topic_id, 0.0)
    else:
        hours = sum(float(log.get("hours", 0) or 0) for log in data.get("studyLogs", [])
                    if log.get("topicId") == topic_id and log.get("kind", "learning") == "learning")
    if include_timer:
        _, topic = find_topic(data, topic_id)
        if topic:
            hours += timer_seconds(topic) / 3600
    return hours


def guide_hours(subject):
    topics = len(subject.get("topics", [])) or 1
    budget = subject.get("budgetHours")
    try:
        budget = float(budget)
    except (TypeError, ValueError):
        budget = None
    return budget / topics if budget and budget > 0 else DEFAULT_GUIDE_HOURS


def subject_pace(data, subject, index=None):
    """Hours per topic: rolling average of actual learning once >= 3 topics are learned."""
    index = hours_index(data) if index is None else index
    learned = sorted((t for t in subject.get("topics", []) if is_learned(t)), key=lambda t: t["completionDate"])
    actual = [index.get(t["id"], 0.0) for t in learned]
    actual = [h for h in actual if h > 0.05][-10:]
    if len(actual) >= 3:
        return sum(actual) / len(actual), "actual"
    return guide_hours(subject), "budget"


def stage_minutes(stage, learn_hours):
    share, low, high = STAGE_TIME["M" if stage.startswith("M") else stage]
    return int(round(min(high, max(low, share * learn_hours * 60))))


def following(stage):
    if stage == "L0":
        return "R1"
    if stage in LADDER:
        index = LADDER.index(stage)
        return LADDER[index + 1] if index + 1 < len(LADDER) else "M1"
    if stage.startswith("M"):
        return f"M{int(stage[1:]) + 1}"
    raise ValueError(stage)


def base_gap(stage):
    if stage in BASE_GAP:
        return BASE_GAP[stage]
    return MAINTENANCE_GAP if stage.startswith("M") else 1


def spread_days(topic_id, stage, gap):
    """A fixed per-topic nudge (-15% .. +15%) on the long gaps that follow R30 and the M stages."""
    if not topic_id or not (stage == "R30" or str(stage).startswith("M")):
        return 0
    fraction = (zlib.crc32(str(topic_id).encode("utf-8")) % 31 - 15) / 15 * SPREAD_SHARE
    return int(round(gap * fraction))


def score_multiplier(score):
    if score >= 85:
        return 1.5
    if score >= 70:
        return 1.0
    return 0.6


def late_days(due, done, off_days):
    """Days a retrieval was late, not counting declared off days."""
    due, done = d(due), d(done)
    if done <= due:
        return 0
    return sum(1 for offset in range(1, (done - due).days + 1)
               if iso(due + timedelta(days=offset)) not in off_days)


def normalize_score(body):
    """Accept recall/MCQ percent, rubric 0-10 or a self-rating. Returns (score 0-100, scoreType)."""
    if body.get("percent") not in (None, ""):
        value = float(body["percent"])
        if not 0 <= value <= 100 or not math.isfinite(value):
            raise ValueError("Percent must be between 0 and 100")
        return round(value, 1), body.get("scoreType") or "recall"
    if body.get("correct") not in (None, "") and body.get("total") not in (None, ""):
        correct, total = float(body["correct"]), float(body["total"])
        if total <= 0 or not 0 <= correct <= total:
            raise ValueError("Correct must be between 0 and total")
        return round(100 * correct / total, 1), body.get("scoreType") or "recall"
    if body.get("rubric") not in (None, ""):
        value = float(body["rubric"])
        if not 0 <= value <= 10:
            raise ValueError("Rubric must be between 0 and 10")
        return RUBRIC_SCORES[int(round(value))], "rubric"
    rating = str(body.get("rating", "")).lower()
    if rating in RATING_SCORES:
        return RATING_SCORES[rating], "self"
    raise ValueError("Record a score: percent, correct/total, rubric or rating")


# ── Lifecycle replay ────────────────────────────────────────────────────────

def lifecycle(topic, off_days=frozenset()):
    """Replay a learned topic's retrievals into its current ladder state.

    Returns {"stage", "due", "resume", "mIndex", "history"} where history lists each
    retrieval with the stage it satisfied, lateness and the gap it produced.
    """
    if not is_learned(topic):
        return None
    state = {"stage": "R1", "due": add_days(topic["completionDate"], 1), "resume": None}
    history = []
    for record in sorted(topic.get("retrievals", []), key=lambda r: (r["date"], r.get("seq", 0))):
        stage, due = state["stage"], state["due"]
        score = float(record.get("score", 75) if record.get("score") is not None else 75)
        late = late_days(due, record["date"], off_days)
        entry = {**record, "stage": stage, "due": due, "late": late}
        if stage in ("RC1", "RC2"):
            if score < 50:
                state = {"stage": "RC1", "due": add_days(record["date"], 3), "resume": state["resume"]}
            elif stage == "RC1":
                state = {"stage": "RC2", "due": add_days(record["date"], 7), "resume": state["resume"]}
            else:
                state = {"stage": state["resume"] or "R7", "due": add_days(record["date"], 7), "resume": None}
            entry["outcome"] = "recovery"
        elif score < 50 or (late > 14 and score < 70):
            state = {"stage": "RC1", "due": add_days(record["date"], 3), "resume": stage}
            entry["outcome"] = "reset"
        else:
            multiplier = score_multiplier(score)
            if late > 3:
                multiplier = min(multiplier, 1.0)
            gap = max(1, int(round(base_gap(stage) * multiplier)))
            gap = max(1, gap + spread_days(topic.get("id"), stage, gap))
            if stage.startswith("M"):
                gap = min(gap, MAINTENANCE_CAP)
            state = {"stage": following(stage), "due": add_days(record["date"], gap), "resume": None}
            entry["outcome"] = "extended" if multiplier > 1 else "shortened" if multiplier < 1 else "normal"
            entry["gap"] = gap
        entry["nextStage"], entry["nextDue"] = state["stage"], state["due"]
        history.append(entry)
    state["history"] = history
    state["mIndex"] = int(state["stage"][1:]) if state["stage"].startswith("M") else 0
    return state


RECALL_STEP = "Collapse your OneNote page to its headings (Alt+Shift+1); recall the points under each heading, then expand and check"

# Mains check (asked on answer stages until every item is confirmed): "have you made sure?"
MAINS_CHECK = (
    ("pyqs", "I analysed this topic's Mains PYQs: what each one asks and its directive"),
    ("angles", "My notes cover the angles those PYQs need (constitutional, social, economic, ethical, governance…)"),
    ("evidence", "My notes have 2–3 examples, data points, judgments or reports to quote"),
    ("wayforward", "My notes have a way-forward / conclusion line"),
    ("structure", "I can frame an intro → body → conclusion answer from my notes without the book"),
    ("updated", "I added to my notes everything my answer needed and didn't have"),
)
MAINS_CHECK_KEYS = tuple(key for key, _ in MAINS_CHECK)
MAINS_REPAIR_PREFIX = "Complete the Mains part of your notes"


def is_mains_repair(note):
    return str(note or "").startswith(MAINS_REPAIR_PREFIX)


def mains_ticked(topic):
    """The Mains-check items ticked the last time the check was done (from a revision or on its own)."""
    events = [(r.get("date", ""), 0, r["mainsCheck"]) for r in topic.get("retrievals", []) if isinstance(r.get("mainsCheck"), list)]
    events += [(c.get("date", ""), 1, c.get("ticked", [])) for c in topic.get("mainsChecks", [])]
    if not events:
        return None
    date, _, ticked = max(events, key=lambda e: (e[0], e[1]))
    return {"date": date, "ticked": [key for key in MAINS_CHECK_KEYS if key in ticked]}

# Learning session (L0) — the same for every topic.
LEARN_STEPS = (
    "Read this topic's PYQs first (2–3 min) so you know what UPSC asks",
    "Read the topic in your spine book, questioning yourself as you go: why? how? so what?",
    "Close the book and blurt everything you remember for 10 min",
    "Open the book, see what you missed, then write your OneNote page in your own words, under clear headings",
)
KICKOFF_STEPS = (
    "First topic of this subject — kick-off: read the last 10 years of its PYQs (60–90 min, no solving; notice how questions are built)",
    "Skim the NCERT (foundation) chapters quickly for the skeleton — no notes yet",
)
KICKOFF_EXTRA = {
    "polity": "Start your classification matrices: constitutional vs statutory bodies; appointment and removal",
    "sociology-1": "Build the thinker matrix: Marx, Weber, Durkheim, Parsons, Merton, Mead — concepts · method · critique · one Indian application",
    "sociology-2": "Keep the thinker matrix open: every Indian topic gets at least one thinker lens",
    "environment": "Start matrices: protected areas × state × species; conventions × year × body",
    "geography": "Keep the atlas open: every place you meet goes on the map with its neighbours",
    "economy": "For each topic, name the official source behind it (Economic Survey, Budget, RBI, NPCI)",
}


def learning_steps(subject, first_topic):
    steps = list(LEARN_STEPS)
    if first_topic:
        extra = [KICKOFF_EXTRA[subject["id"]]] if subject.get("id") in KICKOFF_EXTRA else []
        steps = list(KICKOFF_STEPS) + extra + steps
    return steps


CA_STEP = "Add one current-affairs example to your notes (see the topic's news links)"
CA_BACKFILL_STEP = "CA back-fill: your R15 came before current affairs opened, so add one current-affairs example to your notes now"


def stage_task(topic, subject, stage, ca_open=True, ca_backfill=False):
    """What to do for a stage, how to score it, and what extra checks it asks for.

    ca_open: the current-affairs lane is open on the day (R15 asks for a CA example only then).
    ca_backfill: an M stage that should make up the CA example its R15 skipped.
    """
    mains, prelims = mains_relevant(topic), prelims_relevant(topic)
    sociology2 = subject.get("strategy", {}).get("profile") == "sociology2" or subject.get("id") == "sociology-2"
    mains_check = mains and not topic.get("mainsReady")
    if stage == "R1":
        steps = [RECALL_STEP]
        if prelims:
            steps.append("Solve 5–10 Prelims PYQs on this topic")
        if mains:
            steps.append("Read the topic's Mains PYQs: note what each asks and its directive (discuss / critically examine / analyse)")
        steps.append("Anything a PYQ asked that your notes don't have — add it from the book")
        return {"label": "R1 · first recall + PYQs", "steps": steps, "scoreType": "practice", "answer": False,
                "practice": "prelims" if prelims else "mains"}
    if stage == "R3":
        return {"label": "R3 · missed points", "steps": ["Recall only the points you missed or hesitated on in R1"],
                "scoreType": "recall", "answer": False}
    if stage == "R7":
        if mains:
            steps = ["Write one timed answer to a Mains PYQ without looking (150 words / 7 min or 250 words / 11 min)",
                     "Mark it out of 10 (or 15) and note what was missing"]
            if mains_check:
                steps.append("Mains check: go through the checklist and make sure your notes have everything")
            return {"label": "R7 · timed answer + Mains check" if mains_check else "R7 · timed answer", "steps": steps,
                    "scoreType": "practice", "answer": True, "mainsCheck": mains_check, "practice": "mains"}
        return {"label": "R7 · mixed MCQs", "steps": ["Solve 15 mixed MCQs including an older subject"],
                "scoreType": "practice", "answer": False, "practice": "prelims"}
    if stage == "R15":
        steps = ["Explain the topic aloud in 2 minutes (Feynman) — where you stumble is the gap"]
        if ca_open:
            steps.append(CA_STEP)
        if sociology2:
            steps.append("Link this Paper II topic to a Paper I thinker")
        return {"label": "R15 · explain + update", "steps": steps, "scoreType": "self", "answer": False}
    if stage == "R30":
        steps = [f"Cold recall: {RECALL_STEP[0].lower()}{RECALL_STEP[1:]}"]
        if mains:
            steps.append("Write a second timed answer on a different PYQ")
            if mains_check:
                steps.append("Mains check: make sure your notes have everything")
        if prelims:
            steps.append("Solve 10 PYQs/MCQs on the topic")
        return {"label": "R30 · cold recall", "steps": steps, "scoreType": "practice", "answer": mains,
                "mainsCheck": mains_check, "practice": "both" if mains and prelims else "mains" if mains else "prelims"}
    if stage in ("RC1", "RC2"):
        return {"label": f"Recovery {stage[-1]}", "steps": [RECALL_STEP, "Fix every gap in your notes"],
                "scoreType": "recall", "answer": False}
    index = int(stage[1:])
    backfill = [CA_BACKFILL_STEP] if ca_backfill else []
    if mains and index % 2 == 0:
        steps = ["Write one timed answer from memory; mark it and note what was missing"]
        if mains_check:
            steps.append("Mains check: make sure your notes have everything")
        return {"label": f"M{index} · timed answer", "steps": steps + backfill, "scoreType": "practice", "answer": True,
                "mainsCheck": mains_check, "practice": "mains"}
    if not prelims:
        # Mains-only topics (Sociology, Ethics theory...) have no MCQs to solve: outline an answer instead.
        return {"label": f"M{index} · maintenance recall",
                "steps": [RECALL_STEP, "Outline one Mains PYQ in 5 minutes: the directive, 3–4 headings, one example each"] + backfill,
                "scoreType": "practice", "answer": False, "practice": "mains"}
    return {"label": f"M{index} · maintenance recall", "steps": [RECALL_STEP, "Solve 10 PYQs/MCQs on the topic"] + backfill,
            "scoreType": "practice", "answer": False, "practice": "prelims"}


def task_for(data, subject, topic, stage, day=None, settings=None):
    """stage_task with the current-affairs state of `day` filled in (for the app's views and logging)."""
    settings = settings or settings_of(data)
    day = day or today_ist()
    unlock = ca_unlock_date(data, settings)
    ca_open = day >= unlock
    backfill = ca_open and str(stage).startswith("M") and needs_ca_backfill(topic, unlock, frozenset(data.get("offDays", [])))
    return stage_task(topic, subject, stage, ca_open=ca_open, ca_backfill=backfill)


def needs_ca_backfill(topic, unlock, off_days=frozenset()):
    """True when the topic's R15 happened before current affairs opened and no M stage has been done since."""
    if not unlock or not is_learned(topic):
        return False
    history = lifecycle(topic, off_days)["history"]
    early_r15 = any(h["stage"] == "R15" and h["date"] < unlock for h in history)
    caught_up = any(str(h["stage"]).startswith("M") and h["date"] >= unlock for h in history)
    return early_r15 and not caught_up


# ── Layer reviews and subject tests (consolidation) ─────────────────────────

CONSOLIDATION_DELAY = 7          # days after the last topic of the layer / subject is learned
CONSOLIDATION_MINUTES = {"layer": 45, "subject": 120}


def layer_of(topic):
    """The micro-partition layer a topic belongs to (its source layer, else its chapter id)."""
    source = topic.get("source") or {}
    return source.get("layerName") or topic["id"].rsplit("-", 1)[0]


def consolidation_steps(kind, subject, layer, prelims, mains):
    if kind == "layer":
        steps = [f"Without notes, draw a one-page map of {layer.title()}: every topic's headings and how they link"]
        if prelims:
            steps.append("Solve 15 mixed MCQs / PYQs across the layer's topics")
        if mains:
            steps.append("Write one cross-topic answer joining two of its topics (250 words / 11 min)")
        if not prelims and not mains:
            steps.append("Recall the main points of every topic in the layer")
        steps.append("Fix your notes for anything you missed; record the result here")
        return steps
    steps = [f"Subject test on all of {subject['name']}:"]
    if prelims:
        steps.append("50 MCQs from the subject's PYQs and practice sets (60 min)")
    if mains:
        steps.append("5 timed answers from different layers (about 55 min)")
    steps += ["Make a one-page subject map: layers, topics and the links between them",
              "Every wrong answer becomes a repair; weak layers go first at their next M stage"]
    return steps


def consolidations_due(data):
    """Layer reviews and subject tests that are due and not yet done.

    A layer review comes a week after the last topic of a layer (2+ topics) is learned; a subject test a
    week after the whole subject is learned. The subject's last layer gets no separate layer review,
    because the subject test covers it.
    """
    done = {c.get("key") for c in data.get("consolidations", [])}
    due = []
    for subject in ordered_subjects(data):
        topics = subject.get("topics", [])
        if not topics:
            continue
        sid = subject["id"]
        finished = all(is_learned(t) for t in topics)
        finish = max(t["completionDate"] for t in topics) if finished else None
        layers = {}
        for topic in topics:
            layers.setdefault(layer_of(topic), []).append(topic)
        for layer, members in layers.items():
            if len(members) < 2 or len(layers) < 2 or not all(is_learned(t) for t in members):
                continue
            last = max(t["completionDate"] for t in members)
            key = f"layer:{sid}:{layer}"
            if key in done or last == finish:
                continue
            prelims = any(prelims_relevant(t) for t in members)
            mains = any(mains_relevant(t) for t in members)
            due.append({"kind": "layer", "key": key, "subjectId": sid, "layer": layer, "due": add_days(last, CONSOLIDATION_DELAY),
                        "minutes": CONSOLIDATION_MINUTES["layer"], "title": f"Layer review: {layer.title()}",
                        "topics": [t["id"] for t in members],
                        "steps": consolidation_steps("layer", subject, layer, prelims, mains)})
        key = f"subject:{sid}"
        if finished and key not in done:
            prelims = any(prelims_relevant(t) for t in topics)
            mains = any(mains_relevant(t) for t in topics)
            due.append({"kind": "subject", "key": key, "subjectId": sid, "layer": None, "due": add_days(finish, CONSOLIDATION_DELAY),
                        "minutes": CONSOLIDATION_MINUTES["subject"], "title": f"Subject test: {subject['name']}",
                        "topics": [t["id"] for t in topics],
                        "steps": consolidation_steps("subject", subject, None, prelims, mains)})
    return due


def topic_health(topic, today, off_days, open_repairs=0):
    if not is_learned(topic):
        return "none"
    state = lifecycle(topic, off_days)
    scores = [r.get("score") for r in topic.get("retrievals", []) if r.get("score") is not None]
    last = scores[-1] if scores else topic.get("blurtPct")
    overdue = late_days(state["due"], today, off_days) if state["due"] < today else 0
    if (last is not None and last < 50) or overdue > 14 or open_repairs >= 3:
        return "red"
    if (last is not None and last < 75) or overdue > 0:
        return "amber"
    return "green"


def last_retrieval_date(topic):
    dates = [r["date"] for r in topic.get("retrievals", [])]
    return max(dates) if dates else topic.get("completionDate")


# ── Current affairs gate ────────────────────────────────────────────────────

def month_of(day):
    return iso(day)[:7]


def months_between(first, last):
    """Inclusive list of YYYY-MM from the month of `first` to the month of `last`."""
    year, month = int(first[:4]), int(first[5:7])
    end = (int(last[:4]), int(last[5:7]))
    result = []
    while (year, month) <= end:
        result.append(f"{year:04d}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return result


def ca_gate_ids(data, settings):
    present = {s["id"] for s in data.get("subjects", []) if s.get("topics")}
    return [sid for sid in settings.get("caGateSubjects", []) if sid in present]


def ca_unlock_date(data, settings, finish=None):
    """Day daily CA opens: the day after the gate subjects are all learned, or the cap date."""
    cap = settings.get("caCapDate") or settings["startDate"]
    ids = ca_gate_ids(data, settings)
    if not ids:
        return settings["startDate"]
    dates = []
    for sid in ids:
        done = (finish or {}).get(sid)
        if not done:
            subject = next(s for s in data["subjects"] if s["id"] == sid)
            topics = subject.get("topics", [])
            if topics and all(is_learned(t) for t in topics):
                done = max(t["completionDate"] for t in topics)
        if not done:
            return cap
        dates.append(done)
    return min(cap, add_days(max(dates), 1))


def ca_backlog(data, settings, unlock):
    """Monthly magazines to catch up: every month from the start until the CA unlock month."""
    done = set(data.get("caMonthsDone", []))
    start = settings["startDate"]
    return [m for m in months_between(start, unlock) if m not in done] if unlock > start else []


def ca_status(data, today=None, settings=None):
    settings = settings or settings_of(data)
    today = today or today_ist()
    unlock = ca_unlock_date(data, settings)
    backlog = ca_backlog(data, settings, unlock)
    state = "locked" if today < unlock else "catchup" if backlog else "open"
    by_id = {s["id"]: s["name"] for s in data.get("subjects", [])}
    names = [by_id[sid] for sid in ca_gate_ids(data, settings)]
    return {"state": state, "unlockDate": unlock, "capDate": settings.get("caCapDate"), "gateSubjects": names,
            "backlog": backlog, "allMonths": months_between(settings["startDate"], unlock) if unlock > settings["startDate"] else [],
            "doneMonths": sorted(data.get("caMonthsDone", [])), "magazineHours": settings.get("caMagazineHours", 3)}


# ── Day lanes ───────────────────────────────────────────────────────────────

def is_reset_week(day, settings):
    every = int(settings.get("resetEvery") or 0)
    start = d(settings["startDate"])
    day = d(day)
    if not every or day < start:
        return False
    start_monday = start - timedelta(days=start.weekday())
    return ((day - start_monday).days // 7 + 1) % every == 0


def learning_stream(day, settings):
    day = d(day)
    weekday = day.weekday()
    if weekday == 5:
        if iso(day) >= settings["splitSwitchDate"] and day.isocalendar()[1] % 2 == 0:
            return "s2"
        return "gs"
    return "gs" if weekday in (0, 1, 3) else "s2"


def _split(total, shares, fill=True):
    lanes = {lane: int(round(total * share)) for lane, share in shares.items()}
    drift = total - sum(lanes.values())
    if fill and lanes and drift:
        biggest = max(lanes, key=lanes.get)
        lanes[biggest] += drift
    return lanes


def focus_subject(data, day, settings=None):
    """The unfinished subject that takes every learning slot on `day`, or None outside a one-subject period."""
    settings = settings or settings_of(data)
    until = settings.get("focusUntil")
    if not settings.get("focusSubject") or not until or iso(day) > until:
        return None
    subject = next((s for s in data.get("subjects", []) if s.get("id") == settings["focusSubject"]), None)
    return subject if subject and not all(is_learned(t) for t in subject.get("topics", [])) else None


EXTRA_GS_WEEKDAYS = (2, 4)       # Wednesday and Friday, the Stream 2 weekdays


def _extra_minutes(settings, key, start_key, day, scale):
    """Minutes of an optional extra block on `day` (0 before its start date or when it is off)."""
    start = settings.get(start_key)
    try:
        amount = float(settings.get(key, 0) or 0)
    except (TypeError, ValueError):
        amount = 0
    return max(0, int(round(amount * scale))) if start and iso(day) >= start else 0


def day_lanes(data, day, settings=None, kd=None, ca_state=None):
    """The day's lanes, plus the optional extra blocks on top of its normal hours."""
    settings = settings or settings_of(data)
    kd = kd or key_dates(settings)
    day = iso(day)
    result = _planned_lanes(data, day, settings, kd, ca_state)
    focus = focus_subject(data, day, settings) if result["stream"] else None
    if focus:
        result = {**result, "stream": focus["stream"] if focus.get("stream") in STREAMS else "gs"}
    extras = {}
    if result["mode"] == "normal" and d(day).weekday() in EXTRA_GS_WEEKDAYS:
        extras["extra"] = _extra_minutes(settings, "extraGsHours", "extraGsFrom", day, 60)
    if result["mode"] in ("normal", "reset", "sweep"):
        extras["practice"] = _extra_minutes(settings, "dailyPracticeMinutes", "dailyPracticeFrom", day, 1)
    extras = {lane: minutes for lane, minutes in extras.items() if minutes}
    if not extras:
        return result
    return {**result, "budget": result["budget"] + sum(extras.values()), "lanes": {**result["lanes"], **extras}}


def _planned_lanes(data, day, settings=None, kd=None, ca_state=None):
    settings = settings or settings_of(data)
    kd = kd or key_dates(settings)
    day = iso(day)
    if ca_state is None:
        ca_state = "locked" if day < ca_unlock_date(data, settings) else "open"
    weekday = d(day).weekday()
    weekend = weekday >= 5
    phase = phase_of(day, kd)
    base = {"date": day, "weekday": weekday, "phase": phase, "mode": "normal", "stream": None}
    if day in set(data.get("offDays", [])):
        return {**base, "mode": "off", "budget": 0, "lanes": {}}
    budget = int(round(float(settings["weekendHours" if weekend else "weekdayHours"]) * 60))
    if weekday == 6:
        reserved = sunday_reserved_minutes(settings, budget)
        if reserved:
            result = _day_lanes(data, day, settings, kd, ca_state, base, weekday, weekend, phase, budget)
            return _reserve(result, reserved, budget)
    if weekday == 5:
        review_minutes = review_saturday_minutes(day, settings, budget)
        reserved = max(review_minutes, saturday_reserved_minutes(settings, budget))
        if reserved:
            result = _day_lanes(data, day, settings, kd, ca_state, base, weekday, weekend, phase, budget)
            result = _reserve(result, reserved, budget, SATURDAY_DROP_ORDER)
            return {**result, "review": True} if review_minutes else result
    return _day_lanes(data, day, settings, kd, ca_state, base, weekday, weekend, phase, budget)


def sunday_reserved_minutes(settings, budget):
    """Minutes of a Sunday set aside for the user's own plan (never more than the day has)."""
    try:
        hours = float(settings.get("sundayReservedHours", 0) or 0)
    except (TypeError, ValueError):
        hours = 0
    return max(0, min(budget, int(round(hours * 60))))


def saturday_reserved_minutes(settings, budget):
    """Minutes of every Saturday set aside (0 by default). A monthly / quarterly review Saturday uses the larger of
    this and its review hours, not both."""
    try:
        hours = float(settings.get("saturdayReservedHours", 0) or 0)
    except (TypeError, ValueError):
        hours = 0
    return max(0, min(budget, int(round(hours * 60))))


def review_saturday_minutes(day, settings, budget):
    """Minutes the monthly / quarterly review takes from the month's last Saturday (0 on other days)."""
    import review  # local import: review builds on this module
    info = review.review_cycle(day, settings)
    if not info or info["part"] != "prelims":
        return 0
    key = "quarterlyReviewHours" if info["cycle"] == "quarterly" else "monthlyReviewHours"
    try:
        hours = float(settings.get(key, 0) or 0)
    except (TypeError, ValueError):
        hours = 0
    return max(0, min(budget, int(round(hours * 60))))


def _reserve(result, reserved, budget, order=RESERVE_DROP_ORDER):
    """Take `reserved` minutes out of a Sunday's lanes, dropping the least important lanes first."""
    lanes = dict(result["lanes"])
    # Time the day leaves unplanned (e.g. the short interview-phase days) is reserved first.
    need = max(0, reserved - max(0, budget - sum(lanes.values())))
    for lane in tuple(order) + tuple(k for k in lanes if k not in order):
        if need <= 0:
            break
        take = min(lanes.get(lane, 0), need)
        if take:
            lanes[lane] -= take
            need -= take
    lanes = {k: v for k, v in lanes.items() if v > 0}
    return {**result, "budget": sum(lanes.values()), "lanes": lanes, "reservedMinutes": reserved}


def _day_lanes(data, day, settings, kd, ca_state, base, weekday, weekend, phase, budget):
    if phase["id"] == "P6":
        return {**base, "mode": "interview", "budget": min(budget, 120),
                "lanes": {"ca": 30, "interview": min(budget, 120) - 30}}
    if phase["id"] == "P5":
        if weekday == 5:
            lanes = _split(budget, {"mock": 0.75, "review": 0.25})
        elif weekday == 6:
            lanes = _split(budget, {"essay": 0.375, "ethics": 0.1875, "sweep": 0.3125, "ca": 0.125})
        else:
            lanes = _split(budget, {"answers": 0.5, "sweep": 0.25, "rev": 0.125, "ca": 0.125})
        return {**base, "mode": "mains", "budget": budget, "lanes": lanes}
    if phase["id"] == "P4":
        if weekend:
            lanes = _split(budget, {"mock": 0.25, "csat": 0.25, "review": 0.1875, "sweep": 0.3125})
        elif weekday in (1, 3):
            lanes = _split(budget, {"sweep": 0.5, "csat": 0.25, "rev": 0.125, "ca": 0.125})
        else:
            lanes = _split(budget, {"sweep": 0.75, "rev": 0.125, "ca": 0.125})
        return {**base, "mode": "lock", "budget": budget, "lanes": lanes}
    sweep = day >= kd["cutoff"]
    learn_lane = "sweep" if sweep else "learn"
    locked = ca_state == "locked"
    base["ca"] = ca_state
    if weekday == 5:
        if locked:
            shares = {learn_lane: 0.625, "rev": 0.375}
        elif ca_state == "catchup":
            shares = {learn_lane: 0.375, "rev": 0.375, "ca": 0.25}
        else:
            shares = {learn_lane: 0.5, "rev": 0.375, "ca": 0.125}
    elif weekday == 6:
        shares = {learn_lane: 0.25, "test": 0.375, "errlog": 0.125, "buffer": 0.25}
    elif is_reset_week(day, settings):
        lanes = _split(budget, {"rev": 0.3125} if locked else {"rev": 0.125, "ca": 0.1875}, fill=False)
        return {**base, "mode": "reset", "budget": sum(lanes.values()), "lanes": lanes}
    else:
        shares = {"rev": 0.125, learn_lane: 0.875} if locked else {"rev": 0.125, learn_lane: 0.6875, "ca": 0.1875}
    lanes = _split(budget, shares)
    return {**base, "mode": "sweep" if sweep else "normal", "budget": budget, "lanes": lanes,
            "stream": None if sweep else learning_stream(day, settings)}


def sunday_test(day, kd):
    """Blueprint §4.3 Sunday rotation."""
    day = iso(day)
    phase = phase_of(day, kd)["id"]
    if phase in ("P0", "P1"):
        return {"title": "Weekly test", "parts": [
            "90 min Prelims MCQs: current subjects + the maintenance topics listed below",
            "90 min Mains: 3–4 timed answers on this week's topics"]}
    if phase == "P2":
        start = d(kd["phase1End"]) + timedelta(days=1)
        week = (d(day) - start).days // 7
        cycle = week // 4
        slot = week % 4
        if slot == 0:
            return {"title": "Prelims sectional + answers", "parts": ["120 min Prelims sectional test", "60 min timed answers"]}
        if slot == 1:
            paper = ("GS1", "GS2", "GS3", "GS4")[cycle % 4]
            return {"title": f"Full Mains paper · {paper}", "parts": [f"180 min full {paper} paper (20 questions)"], "paper": paper}
        if slot == 2:
            return {"title": "Essay + Sociology answers", "parts": ["90 min one essay", "90 min Sociology answers"]}
        if cycle % 2 == 0:
            paper = "OPT1" if cycle % 4 == 0 else "OPT2"
            return {"title": f"Full Sociology paper · {'Paper I' if paper == 'OPT1' else 'Paper II'}",
                    "parts": ["180 min full Sociology paper"], "paper": paper}
        return {"title": "GS Mains sectional", "parts": ["180 min GS sectional (10–12 questions)"]}
    if phase == "P3":
        month = d(day).month
        first_sunday = d(day).day <= 7
        fortnight = (d(day).isocalendar()[1] % 2) == 0
        mock = (month == 1 and first_sunday) or (month in (2, 3) and fortnight) or month == 4
        if mock:
            return {"title": "Full Prelims mock", "parts": ["120 min full GS mock (9:30 timing)", "60 min post-mortem into the error log"]}
        tail = "60 min timed answers" if day < iso(d(day).replace(month=3, day=1)) else "60 min CSAT practice"
        return {"title": "Prelims sectional", "parts": ["120 min Prelims sectional test", tail]}
    return {"title": "Test", "parts": []}


# ── Simulation / plan ───────────────────────────────────────────────────────

class _Item:
    __slots__ = ("kind", "topic_id", "subject_id", "stream", "stage", "due", "minutes", "repair_id", "title", "projected")

    def __init__(self, kind, topic_id, subject_id, stream, stage, due, minutes, repair_id=None, title="", projected=False):
        self.kind, self.topic_id, self.subject_id, self.stream = kind, topic_id, subject_id, stream
        self.stage, self.due, self.minutes, self.repair_id, self.title = stage, due, minutes, repair_id, title
        # True for work that exists only in the forecast (a topic you have not actually learned yet).
        self.projected = projected

    def priority(self):
        if self.kind == "repair":
            return PRIORITY["REPAIR"]
        if self.kind == "consolidation":
            return PRIORITY["REPAIR"]
        return PRIORITY.get(self.stage, 6)


def _split_extra(data, used, lanes, today, stream_of, stream=None):
    """Credit today's logged time to the extra GS Core block: GS learning, and revision beyond the revision lane.

    When the day's own learning is GS too (a one-subject period), only GS time beyond that lane counts here."""
    if "extra" not in lanes:
        return used
    subject_of = {t["id"]: s["id"] for s, t in all_topics(data)}
    gs = sum(float(log.get("hours", 0) or 0) * 60 for log in data.get("studyLogs", [])
             if log.get("date") == today and log.get("kind", "learning") == "learning"
             and stream_of.get(subject_of.get(log.get("topicId"))) == "gs")
    over = max(0, used.get("rev", 0) - lanes.get("rev", 0))
    if stream == "gs":
        gs = max(0, gs - lanes.get("learn", 0))
    return {**used, "learn": max(0, used.get("learn", 0) - gs), "extra": gs + over}


def _logged_today(data, today):
    used = {}
    for log in data.get("studyLogs", []):
        if log.get("date") != today:
            continue
        lane = {"learning": "learn", "retrieval": "rev", "repair": "rev", "ca": "ca", "test": "test"}.get(log.get("kind", "learning"), "rev")
        used[lane] = used.get(lane, 0) + float(log.get("hours", 0) or 0) * 60
    return used


def build_plan(data, today=None, until=None):
    """Simulate from today to `until` (default: Mains day).

    Returns {"days": {date: plan}, "projection": {...}}. Today's plan reflects actual state;
    future days assume due work is done on the day it is placed (score ~ "okay").
    """
    today = today or today_ist()
    settings = settings_of(data)
    kd = key_dates(settings)
    until = until or max(kd["mains"], add_days(today, 1))
    off = frozenset(data.get("offDays", []))
    subjects = {s["id"]: s for s in data.get("subjects", [])}
    stream_of = {sid: (s.get("stream") if s.get("stream") in STREAMS else "gs") for sid, s in subjects.items()}
    hours = hours_index(data)
    index = {t["id"]: (s, t) for s, t in all_topics(data)}
    pace = {sid: subject_pace(data, s, hours)[0] for sid, s in subjects.items()}
    actual_hours = lambda topic_id, sid: hours.get(topic_id, 0.0) or pace.get(sid, DEFAULT_GUIDE_HOURS)

    pending, active, queues, parked = [], {}, {stream: [] for stream in STREAMS}, []
    finish = {}
    open_repairs = [r for r in data.get("repairs", []) if not r.get("done")]
    for subject in ordered_subjects(data):
        sid = subject["id"]
        stream = stream_of[sid]
        learned_all = True
        for topic in subject.get("topics", []):
            status = topic.get("status", "not-started")
            if is_learned(topic):
                state = lifecycle(topic, off)
                pending.append(_Item("stage", topic["id"], sid, stream, state["stage"], state["due"],
                                     stage_minutes(state["stage"], actual_hours(topic["id"], sid))))
                continue
            learned_all = False
            if status == "learning" and stream not in active:
                logged = hours.get(topic["id"], 0.0) + timer_seconds(topic) / 3600
                active[stream] = {"topic": topic, "subject": subject,
                                  "remaining": max(pace[sid] - logged, 0.15 * pace[sid]) * 60}
            elif status in ("not-started", "learning", "parked"):
                # Parked topics stay in study order: the projection assumes you resume them.
                if status == "parked":
                    parked.append(topic["id"])
                queues[stream].append((topic, subject))
        if learned_all and subject.get("topics"):
            done_dates = [t["completionDate"] for t in subject["topics"]]
            finish[sid] = max(done_dates)
    for repair in open_repairs:
        owner = index.get(repair.get("topicId"))
        sid = owner[0]["id"] if owner else repair.get("subjectId")
        pending.append(_Item("repair", repair.get("topicId"), sid, stream_of.get(sid, "gs"), "REPAIR",
                             repair.get("due", today), REPAIR_MINUTES, repair_id=repair["id"],
                             title=repair.get("note") or repair.get("category", "repair")))

    for info in consolidations_due(data):
        pending.append(_Item("consolidation", None, info["subjectId"], stream_of.get(info["subjectId"], "gs"),
                             info["kind"].upper(), info["due"], info["minutes"], repair_id=info["key"], title=info))
    remaining_topics = {sid: sum(1 for t in s.get("topics", []) if not is_learned(t)) for sid, s in subjects.items()}
    used_today = _logged_today(data, today)
    days, guard_days = {}, {stream: 0 for stream in STREAMS}
    ca = {"backlog": None, "unlock": None, "months": []}
    weekly_rev = {}
    sweep_cursor = 0
    sweep_subjects = [s["id"] for s in ordered_subjects(data) if s.get("topics")]
    day = today

    def schedule_next(item, done_day):
        if item.kind != "stage":
            return
        topic_hours = actual_hours(item.topic_id, item.subject_id)
        nxt = following(item.stage) if item.stage not in ("RC1", "RC2") else ("RC2" if item.stage == "RC1" else "R7")
        gap = base_gap(item.stage) if item.stage not in ("RC1", "RC2") else 7
        gap = max(1, gap + spread_days(item.topic_id, item.stage, gap))
        if item.stage.startswith("M"):
            gap = min(gap, MAINTENANCE_CAP)
        due = add_days(done_day, gap)
        if nxt.startswith("M") and due >= kd["lock"]:
            return  # maintenance after the lock is covered by note sweeps
        if due > kd["prelims"]:
            return
        pending.append(_Item("stage", item.topic_id, item.subject_id, item.stream, nxt, due, stage_minutes(nxt, topic_hours),
                             projected=item.projected))

    ca_ctx = {"open": True, "unlock": None}

    def place(item, lane, minutes, plan):
        plan["items"].append(_render_item(index, item, lane, minutes, today, off, ca_ctx))

    def learn_in(target, left, plan, lane="learn"):
        """Spend up to `left` learning minutes on a stream's active topic, then its next ones. Returns what is left."""
        is_today = plan["date"] == today
        while left > 0:
            current = active.get(target)
            if current is None:
                focus = focus_subject(data, plan["date"], settings)
                if focus and remaining_topics[focus["id"]] > 0:
                    at = next((i for i, (_, s) in enumerate(queues[target]) if s["id"] == focus["id"]), None)
                    if at is None:
                        break
                    queues[target].insert(0, queues[target].pop(at))
                if not queues[target]:
                    break
                if is_today:
                    # Suggest the next unparked topic; a parked one only if nothing else is left.
                    topic, subject = next(((t, s) for t, s in queues[target] if t.get("status") != "parked"),
                                          queues[target][0])
                    resume = topic.get("status") == "parked"
                    plan["items"].append({"lane": lane, "type": "start", "topicId": topic["id"],
                                          "topicName": topic["name"], "subjectId": subject["id"],
                                          "subjectName": subject["name"], "stream": target, "minutes": left,
                                          "title": f"{'Resume parked' if resume else 'Start next'}: {topic['name']}",
                                          "steps": learning_steps(subject, not any(is_learned(t) for t in subject.get("topics", [])))})
                    left = 0
                    break
                topic, subject = queues[target].pop(0)
                current = active[target] = {"topic": topic, "subject": subject,
                                            "remaining": pace[subject["id"]] * 60}
            spend = min(left, current["remaining"])
            if not is_today:
                # Today's slot is only a plan: remaining time shrinks with time you actually log,
                # so a started topic stays on the calendar until you finish it.
                current["remaining"] -= spend
            left -= spend
            topic, subject = current["topic"], current["subject"]
            if spend >= 1:
                plan["items"].append({"lane": lane, "type": "learning", "topicId": topic["id"],
                                      "topicName": topic["name"], "subjectId": subject["id"],
                                      "subjectName": subject["name"], "stream": target,
                                      "minutes": int(round(spend)),
                                      "title": f"Learn: {topic['name']}",
                                      "steps": learning_steps(subject, not any(is_learned(t) for t in subject.get("topics", []))),
                                      "projected": topic.get("status") != "learning",
                                      "remainingMinutes": int(round(max(0, current["remaining"] - spend))) if is_today else None})
            if current["remaining"] <= 0.5:
                if is_today:
                    break  # never auto-finish real topics; the user finishes them
                sid = subject["id"]
                pending.append(_Item("stage", topic["id"], sid, target, "R1", add_days(plan["date"], 1), stage_minutes("R1", pace[sid]),
                                     projected=True))
                remaining_topics[sid] -= 1
                if remaining_topics[sid] <= 0:
                    finish[sid] = plan["date"]
                active.pop(target, None)
            else:
                break
        return left

    while day <= until:
        unlock = ca_unlock_date(data, settings, finish)
        if day >= unlock and ca["backlog"] is None:
            ca["unlock"] = unlock
            ca["months"] = ca_backlog(data, settings, unlock)
            ca["backlog"] = len(ca["months"]) * float(settings.get("caMagazineHours", 3)) * 60
        ca_state = "locked" if day < unlock else ("catchup" if ca["backlog"] and ca["backlog"] > 0 else "open")
        ca_ctx.update(open=ca_state != "locked", unlock=unlock, today=day == today)
        lanes_info = day_lanes(data, day, settings, kd, ca_state)
        lanes = dict(lanes_info["lanes"])
        is_today = day == today
        if is_today:
            for lane, minutes in _split_extra(data, used_today, lanes, today, stream_of, lanes_info["stream"]).items():
                if lane in lanes:
                    lanes[lane] = max(0, lanes[lane] - int(round(minutes)))
        planned = dict(lanes_info["lanes"])
        if lanes_info.get("reservedMinutes"):
            planned["reserved"] = lanes_info["reservedMinutes"]
        plan = {**lanes_info, "lanesPlanned": planned, "lanes": lanes, "items": [], "guard": {},
                "loggedMinutes": int(round(sum(used_today.values()))) if is_today else 0}

        due_now = sorted([item for item in pending if item.due <= day], key=lambda i: (i.priority(), i.due))
        # Backlog guard (§5.3): weekly revision capacity vs overdue load, or any R-stage > guardDays late.
        for stream in STREAMS:
            overdue = [i for i in due_now if i.stream == stream and i.due < day and i.kind != "consolidation"]
            minutes = sum(i.minutes for i in overdue)
            worst = max([late_days(i.due, day, off) for i in overdue if i.kind == "stage" and not i.stage.startswith("M")] or [0])
            plan["guard"][stream] = bool(overdue) and (minutes > 450 or worst > int(settings["guardDays"]))
            if plan["guard"][stream] and day < kd["cutoff"]:
                guard_days[stream] += 1

        placed = set()
        lane_order = ["rev", "buffer"]
        for item in due_now:
            # A layer review / subject test is one block: the spare buffer first, else it takes learning time,
            # but only when no more urgent revision is still waiting (overdue R1/R3/R7 and repairs go first).
            if item.kind == "consolidation":
                waiting = any(id(other) not in placed for other in due_now
                              if other.kind != "consolidation" and other.priority() <= item.priority())
                order = ["buffer", "rev"] if waiting else ["buffer", "rev", "learn"]
            else:
                order = lane_order + (["test"] if item.stage.startswith("M") else [])
            for lane in order:
                if lanes.get(lane, 0) >= item.minutes:
                    lanes[lane] -= item.minutes
                    place(item, lane, item.minutes, plan)
                    placed.add(id(item))
                    break

        # Learning lane: guarded streams clear their backlog first.
        stream = lanes_info.get("stream")
        learn_left = lanes.get("learn", 0)
        if learn_left and stream:
            order = [stream, "s2" if stream == "gs" else "gs"]
            for guarded in order:
                if not plan["guard"].get(guarded):
                    continue
                for item in due_now:
                    if id(item) in placed or item.stream != guarded or item.minutes > learn_left:
                        continue
                    learn_left -= item.minutes
                    place(item, "learn", item.minutes, plan)
                    placed.add(id(item))
            for target in order:
                if learn_left <= 0 or plan["guard"].get(target):
                    continue
                learn_left = learn_in(target, learn_left, plan)
                if is_today and any(i.get("lane") == "learn" and i.get("type") in ("learning", "start") for i in plan["items"]):
                    break
            lanes["learn"] = int(round(learn_left))
        # Leftover learning time absorbs any remaining backlog.
        for item in due_now:
            if id(item) in placed:
                continue
            if lanes.get("learn", 0) >= item.minutes and day < kd["cutoff"]:
                lanes["learn"] -= item.minutes
                place(item, "learn", item.minutes, plan)
                placed.add(id(item))

        # Extra GS Core block: GS revisions still waiting come first, then GS learning (Stream 2 once GS is finished).
        if lanes.get("extra"):
            left = lanes["extra"]
            for item in due_now:
                if id(item) not in placed and item.stream == "gs" and item.minutes <= left:
                    left -= item.minutes
                    place(item, "extra", item.minutes, plan)
                    placed.add(id(item))
            for target in STREAMS:
                if left > 0:
                    before = len(plan["items"])
                    left = learn_in(target, left, plan, "extra")
                    if is_today and len(plan["items"]) > before:
                        break  # one topic to work on; its minutes are the whole block
            lanes["extra"] = int(round(left))

        for item in due_now:
            if id(item) in placed:
                pending.remove(item)
                week = iso(d(day) - timedelta(days=d(day).weekday()))
                weekly_rev[week] = weekly_rev.get(week, 0) + item.minutes
                if not is_today:
                    schedule_next(item, day)
        plan["overdue"] = [_render_item(index, i, "rev", i.minutes, today, off, ca_ctx) for i in due_now if id(i) not in placed] if is_today else []
        plan["backlogCount"] = sum(1 for i in due_now if id(i) not in placed)

        if ca_state == "catchup" and lanes_info["lanes"].get("ca") and d(day).weekday() == 5:
            per_month = float(settings.get("caMagazineHours", 3)) * 60
            total = len(ca["months"]) * per_month
            plan["caMonth"] = ca["months"][min(len(ca["months"]) - 1, int((total - ca["backlog"]) // per_month))] if ca["months"] else None
            ca["backlog"] -= lanes_info["lanes"]["ca"]
        if ca_state == "locked":
            plan["caNote"] = unlock
        _fixed_items(plan, lanes, day, kd, sweep_subjects, sweep_cursor, data)
        if lanes_info["lanes"].get("sweep") and sweep_subjects:
            sweep_cursor += 1
        plan["freeMinutes"] = sum(v for k, v in lanes.items() if k in ("learn", "buffer") and v > 0)
        days[day] = plan
        day = add_days(day, 1)

    projection = _projection(data, settings, kd, finish, active, queues, parked, guard_days, weekly_rev, today, pace, hours)
    projected_unlock = ca["unlock"] or ca_unlock_date(data, settings, finish)
    months = months_between(settings["startDate"], projected_unlock) if projected_unlock > settings["startDate"] else []
    projection["ca"] = {**ca_status(data, today, settings), "projectedUnlock": projected_unlock, "projectedMonths": months}
    return {"days": days, "projection": projection, "keyDates": kd, "settings": settings}


def _render_item(index, item, lane, minutes, today, off, ca_ctx=None):
    subject, topic = index.get(item.topic_id, (None, None))
    base = {"lane": lane, "minutes": int(minutes), "topicId": item.topic_id, "projected": item.projected,
            "topicName": topic["name"] if topic else None,
            "subjectId": subject["id"] if subject else item.subject_id,
            "subjectName": subject["name"] if subject else None, "stream": item.stream, "due": item.due,
            "overdueDays": late_days(item.due, today, off) if item.due < today else 0}
    if item.kind == "repair":
        return {**base, "type": "repair", "repairId": item.repair_id, "title": f"Repair: {item.title}",
                "mainsCheck": is_mains_repair(item.title),
                "steps": ["Fix the gap in your notes (10–15 min, from the book if needed)", "It will be retested at the next retrieval"]}
    if item.kind == "consolidation":
        info = item.title
        return {**base, "type": "consolidation", "kind": info["kind"], "key": info["key"], "layer": info.get("layer"),
                "title": info["title"], "steps": info["steps"], "topicId": None, "topicName": None,
                "topics": info.get("topics", [])}
    ca_ctx = ca_ctx or {}
    ca_open = ca_ctx.get("open", True)
    backfill = bool(topic) and item.stage.startswith("M") and ca_open and ca_ctx.get("today") and \
        needs_ca_backfill(topic, ca_ctx.get("unlock"), off)
    task = stage_task(topic or {}, subject or {}, item.stage, ca_open=ca_open, ca_backfill=backfill)
    return {**base, "type": "retrieval", "stage": item.stage, "title": task["label"], "steps": task["steps"],
            "scoreType": task["scoreType"], "answer": task["answer"]}


def _fixed_items(plan, lanes, day, kd, sweep_subjects, sweep_cursor, data):
    items = plan["items"]
    weekday = d(day).weekday()
    mode = plan["mode"]

    def add(lane, title, steps=None, **extra):
        minutes = lanes.get(lane, 0)
        if minutes > 0:
            items.append({"lane": lane, "type": "fixed", "title": title, "steps": steps or [], "minutes": minutes, **extra})
            lanes[lane] = 0

    if lanes.get("ca"):
        if plan.get("caMonth"):
            year, month = plan["caMonth"].split("-")
            label = f"{MONTH_NAMES[int(month) - 1]} {year}"
            add("ca", f"Monthly magazine catch-up: {label}", [
                f"UPSC Essentials monthly magazine for {label}",
                "Paste useful items onto their topics (topic → + CA link)",
                "Tick the month on the Current Affairs page when finished"], caMonth=plan["caMonth"])
        elif weekday == 5:
            add("ca", "Current affairs consolidation", ["Add the best of the week's linked news to your topic notes"])
        else:
            add("ca", "Current affairs · UPSC Key", ["Indian Express UPSC Key + the day's news, syllabus-mapped",
                                                     "Paste useful links onto their topics (topic → + CA link)"])
    import review  # local import: review builds on this module
    slot = review.review_slots(day, settings_of(data)) if weekday in (5, 6) else None
    if lanes.get("test"):
        test = sunday_test(day, kd)
        maintenance = [i["topicName"] for i in items if i.get("lane") == "test" and i.get("topicName")]
        include = [f"Include: {', '.join(maintenance[:12])}"] if maintenance else []
        if slot:
            add("test", slot["title"], slot["steps"] + [f"This week's format: {test['title']}"] + include,
                paper=test.get("paper"), review=slot["cycle"])
        else:
            add("test", test["title"], test["parts"] + include, paper=test.get("paper"))
    if lanes.get("practice"):
        add("practice", "Daily practice: one Mains answer + a few MCQs", [
            "One 150-word answer (7 min) to a Mains PYQ, only on a topic you have already learned",
            "If a timed answer is already due today, it counts: use the time for MCQs",
            "MCQs on learned topics for the rest of the slot (about 8 in 10 min)",
            "Record both on their topics (+ Practice)"])
    if lanes.get("errlog"):
        add("errlog", "Error log", ["Log every mistake from the test", "Classify: concept / memory / misreading / structure",
                                    "Each one becomes a 15-min repair"])
    if lanes.get("sweep") and sweep_subjects:
        subject_id = sweep_subjects[sweep_cursor % len(sweep_subjects)]
        subject = next((s for s in data.get("subjects", []) if s["id"] == subject_id), {"name": subject_id})
        side = "Mains points" if mode == "mains" else "Prelims points"
        add("sweep", f"Note sweep: {subject['name']}", [f"Rapid closed-book pass over the {side} of every topic page", "Weak topics first; log gaps"],
            subjectId=subject_id)
    if lanes.get("mock"):
        add("mock", "Full Mains mock day" if mode == "mains" else "Full Prelims GS mock (9:30)",
            ["Two papers back-to-back under exam conditions"] if mode == "mains" else ["Exam timing, OMR discipline"])
    if lanes.get("csat"):
        add("csat", "CSAT paper (2:30)" if weekday >= 5 else "CSAT timed paper", ["Full timed paper", "Check the 33% safety margin"])
    if lanes.get("review"):
        add("review", "Post-mortem", ["Every wrong answer into the error log"])
    if lanes.get("answers"):
        add("answers", "Answer writing", ["One GS section: 10 questions in 90 min", "4 Sociology answers"])
    if lanes.get("essay"):
        add("essay", "Essay", ["One full essay under time"])
    if lanes.get("ethics"):
        add("ethics", "Ethics case studies", ["5 case studies, timed"])
    if lanes.get("interview"):
        add("interview", "Interview preparation", ["DAF bank questions", "2-minute verbal answers on current issues"])
    if plan.get("reservedMinutes"):
        if slot and weekday == 5:
            title, steps = slot["title"], slot["steps"]
        elif slot and slot["part"] == "mains":
            title = "Reserved block"
            steps = ["First: compare your Mains answers with the answer key and log the errors (about 45 min)",
                     "Then fix the gaps in your OneNote pages (about 45 min)", "The rest is your own time"]
        elif slot:
            title = "Reserved block"
            steps = ["First: fix your OneNote pages for every error from today's paper (about 45 min)",
                     "The rest is your own time: the tracker plans nothing here"]
        elif weekday == 5:
            title, steps = "Reserved block", ["Your own Saturday time: the tracker plans nothing here"]
        else:
            title, steps = "Reserved block", ["Your own Sunday time: the tracker plans nothing here"]
        items.append({"lane": "reserved", "type": "reserved", "title": title, "steps": steps,
                      "minutes": plan["reservedMinutes"], "review": slot["cycle"] if slot else None})
    if lanes.get("buffer"):
        items.append({"lane": "buffer", "type": "fixed", "title": "Spillover buffer",
                      "steps": ["Finish anything missed this week", "If nothing was missed, this time is free"],
                      "minutes": lanes["buffer"]})
    if lanes.get("learn") and plan["mode"] in ("normal",):
        items.append({"lane": "learn", "type": "fixed", "title": "Free learning time",
                      "steps": ["No queued topic in this stream; use for revision or rest"], "minutes": lanes["learn"]})


def _projection(data, settings, kd, finish, active, queues, parked, guard_days, weekly_rev, today, pace, hours):
    subjects = ordered_subjects(data)
    per_subject = []
    for subject in subjects:
        sid = subject["id"]
        topics = subject.get("topics", [])
        learned = [t for t in topics if is_learned(t)]
        used = sum(learning_hours(data, t["id"], index=hours) for t in topics)
        guide = guide_hours(subject)
        projected = finish.get(sid) if topics else None
        target = subject.get("targetDate")
        status = "done" if topics and len(learned) == len(topics) else (
            "unscheduled" if projected is None else
            "late" if target and projected > target else "on-track")
        per_subject.append({
            "id": sid, "name": subject["name"], "stream": subject.get("stream", "gs"), "color": subject.get("color", ""),
            "topics": len(topics), "learned": len(learned), "budgetHours": subject.get("budgetHours"),
            "usedHours": round(used, 2), "guideHours": round(guide, 2), "paceHours": round(pace.get(sid, guide), 2),
            "paceSource": subject_pace(data, subject, hours)[1],
            "earnedHours": round(len(learned) * guide, 2),
            "burnPercent": round(100 * used / (len(learned) * guide), 1) if learned else None,
            "targetDate": target, "projectedDate": projected,
            "slackDays": (d(target) - d(projected)).days if target and projected else None,
            "status": status, "mainsGate": subject.get("mainsGate", True),
            "paper": subject.get("paper"),
        })
    learn_dates = [s["projectedDate"] for s in per_subject if s["topics"]]
    learning_done = max(learn_dates) if learn_dates and all(learn_dates) else None
    gate_subjects = [s for s in per_subject if s["mainsGate"] and s["topics"]]
    gate_dates = [s["projectedDate"] for s in gate_subjects]
    mains_ready = max(gate_dates) if gate_dates and all(gate_dates) else None
    gates = [
        {"id": "mains-ready", "name": "Mains-ready gate", "date": kd["mainsGate"], "projected": mains_ready,
         "slackDays": (d(kd["mainsGate"]) - d(mains_ready)).days if mains_ready else None},
        {"id": "cutoff", "name": "Learning cutoff", "date": kd["cutoff"], "projected": learning_done,
         "slackDays": (d(kd["cutoff"]) - d(learning_done)).days if learning_done else None},
    ]
    for gate in gates:
        gate["status"] = "unknown" if gate["projected"] is None else "on-track" if gate["slackDays"] >= 0 else "at-risk"
    pool = _learning_pool(data, settings, kd, today)
    remaining_budget = sum(max(0.0, (s["budgetHours"] or s["topics"] * DEFAULT_GUIDE_HOURS) - s["usedHours"]) for s in per_subject)
    weeks = sorted(weekly_rev.items())
    return {
        "subjects": per_subject, "gates": gates, "learningDone": learning_done, "mainsReady": mains_ready,
        "pool": {"availableHours": round(pool, 1), "remainingBudgetHours": round(remaining_budget, 1),
                 "fits": remaining_budget <= pool},
        "guardDays": guard_days, "parked": parked,
        "revision": {"peakWeekHours": round(max([m for _, m in weeks] or [0]) / 60, 1),
                     "avgWeekHours": round((sum(m for _, m in weeks) / len(weeks) / 60) if weeks else 0, 1)},
        "active": {stream: (info["topic"]["id"] if info else None) for stream, info in
                   ((s, active.get(s)) for s in STREAMS)},
    }


def _learning_pool(data, settings, kd, today):
    total = 0
    day = max(today, kd["start"])
    while day < kd["cutoff"]:
        lanes = day_lanes(data, day, settings, kd)["lanes"]
        total += lanes.get("learn", 0) + lanes.get("extra", 0)
        day = add_days(day, 1)
    return total / 60


# ── Answers, admin milestones ───────────────────────────────────────────────

TEST_KINDS = {
    "prelims-sectional": {"label": "Prelims sectional", "paper": "PRELIMS", "answers": 0},
    "prelims-full": {"label": "Prelims full mock", "paper": "PRELIMS", "answers": 0},
    "csat": {"label": "CSAT paper", "paper": "CSAT", "answers": 0},
    "mains-sectional": {"label": "Mains sectional", "paper": None, "answers": 10},
    "mains-gs1": {"label": "Full GS1 paper", "paper": "GS1", "answers": 20},
    "mains-gs2": {"label": "Full GS2 paper", "paper": "GS2", "answers": 20},
    "mains-gs3": {"label": "Full GS3 paper", "paper": "GS3", "answers": 20},
    "mains-gs4": {"label": "Full GS4 paper", "paper": "GS4", "answers": 20},
    "essay": {"label": "Essay", "paper": "ESSAY", "answers": 1},
    "optional-p1": {"label": "Sociology Paper I", "paper": "OPT1", "answers": 5},
    "optional-p2": {"label": "Sociology Paper II", "paper": "OPT2", "answers": 5},
    "answers": {"label": "Answer practice", "paper": None, "answers": 3},
    "language-a": {"label": "Language Paper A", "paper": "LANG", "answers": 0},
    "language-b": {"label": "English Paper B", "paper": "LANG", "answers": 0},
    "interview-mock": {"label": "Mock interview", "paper": None, "answers": 0},
}


# ── Practice & grip ─────────────────────────────────────────────────────────
# Prelims: attempted / correct / wrong per set. UPSC marking: +2 correct, -2/3 wrong.
# Mains: question + marks / out of + comment. Recent practice weighs more (half-life 45 days).

PRACTICE_HALF_LIFE = 45
PRELIMS_BANDS = ((70, "strong"), (50, "good"), (35, "shaky"), (0, "weak"))      # net % (UPSC marking)
MAINS_BANDS = ((50, "strong"), (40, "good"), (25, "developing"), (0, "weak"))   # marks %
# Cumulative prelims questions expected on a topic by the time it reaches each stage.
VOLUME_TARGET = {"R1": 10, "R3": 10, "R7": 20, "R15": 25, "R30": 35}


def prelims_net(attempted, correct, wrong):
    """UPSC-style net score as % of the maximum for the questions attempted."""
    if attempted <= 0:
        return 0.0
    return round(100 * (2 * correct - (2 / 3) * wrong) / (2 * attempted), 1)


def band_of(value, bands):
    """The band for a score; a negative net (more wrong than right) falls in the lowest band."""
    return next((name for floor, name in bands if value >= floor), bands[-1][1])


def _weight(entry_date, today):
    age = max(0, (d(today) - d(entry_date)).days)
    return 0.5 ** (age / PRACTICE_HALF_LIFE)


def practice_score(prelims=None, mains=None):
    """Turn what was practised at a revision into the 0-100 score that sets the next gap.

    Prelims net >= 70% extends the gap, 50-69 keeps it, 35-49 shortens it, < 35 resets.
    Mains marks >= 50% extends, 40-49 keeps, 25-39 shortens, < 25 resets.
    """
    scores = []
    if prelims and prelims.get("attempted"):
        net = prelims_net(prelims["attempted"], prelims["correct"], prelims["wrong"])
        scores.append(88 if net >= 70 else 75 if net >= 50 else 60 if net >= 35 else 40)
    if mains and mains.get("maxMarks"):
        pct = 100 * mains["marks"] / mains["maxMarks"]
        scores.append(88 if pct >= 50 else 75 if pct >= 40 else 60 if pct >= 25 else 40)
    return round(sum(scores) / len(scores), 1) if scores else None


def practice_summary(topic, today):
    """Grip, trend, volume and what to do next — from the topic's logged practice."""
    entries = sorted(topic.get("practice", []), key=lambda e: (e.get("date", ""), e.get("id", "")))
    prelims = [e for e in entries if e.get("kind") == "prelims" and e.get("attempted")]
    mains = [e for e in entries if e.get("kind") == "mains" and e.get("maxMarks")]
    state = lifecycle(topic) if is_learned(topic) else None
    stage = state["stage"] if state else None
    result = {"prelims": None, "mains": None}
    if prelims:
        attempted = sum(e["attempted"] for e in prelims)
        correct = sum(e["correct"] for e in prelims)
        wrong = sum(e["wrong"] for e in prelims)
        weights = [_weight(e["date"], today) * e["attempted"] for e in prelims]
        grip = round(sum(w * prelims_net(e["attempted"], e["correct"], e["wrong"]) for w, e in zip(weights, prelims)) / sum(weights), 1)
        answered = correct + wrong
        skipped = attempted - answered
        band = band_of(grip, PRELIMS_BANDS)
        target = VOLUME_TARGET.get(stage) if stage in VOLUME_TARGET else (
            35 + 10 * int(stage[1:]) if stage and stage.startswith("M") else 10)
        advice = {
            "weak": "Weak grip: re-read this topic's section in the book and fix your notes before the next set.",
            "shaky": "Shaky: go through every wrong question and add the trap or missing fact to your notes.",
            "good": "Good: keep the revision schedule; do 10–15 new PYQs/MCQs at the next revision.",
            "strong": "Strong: move to mixed or test-series questions that combine this topic with others.",
        }[band]
        extra = []
        if answered and wrong / answered > 0.3:
            extra.append("Many wrong answers: slow down, eliminate options, and leave true guesses blank (wrong answers cost ⅓).")
        if attempted and skipped / attempted > 0.3:
            extra.append("Many left blank: practise 50-50 elimination — a reasoned attempt often pays.")
        if target and attempted < target:
            extra.append(f"Do more questions: {attempted} done; aim for about {target} by this stage.")
        result["prelims"] = {
            "sets": len(prelims), "attempted": attempted, "correct": correct, "wrong": wrong, "skipped": skipped,
            "accuracy": round(100 * correct / answered, 1) if answered else None,
            "net": prelims_net(attempted, correct, wrong), "grip": grip, "band": band, "target": target,
            "trend": [{"date": e["date"], "net": prelims_net(e["attempted"], e["correct"], e["wrong"]),
                       "attempted": e["attempted"]} for e in prelims[-8:]],
            "advice": [advice] + extra,
        }
    if mains:
        pcts = [100 * e["marks"] / e["maxMarks"] for e in mains]
        weights = [_weight(e["date"], today) for e in mains]
        recent = round(sum(w * p for w, p in zip(weights, pcts)) / sum(weights), 1)
        band = band_of(recent, MAINS_BANDS)
        advice = {
            "weak": "Weak: rebuild the answer from your notes — directive, structure, at least four angles, two examples.",
            "developing": "Developing: compare with a model answer; add the missing angles and examples to your notes.",
            "good": "Good: practise a different directive on this topic next time (critically examine / analyse).",
            "strong": "Strong: maintain with one timed answer at the long-term revisions.",
        }[band]
        first, last = pcts[0], pcts[-1]
        result["mains"] = {
            "answers": len(mains), "average": round(sum(pcts) / len(pcts), 1), "recent": recent, "band": band,
            "change": round(last - first, 1) if len(pcts) > 1 else None,
            "trend": [{"date": e["date"], "percent": round(p, 1)} for e, p in zip(mains[-8:], pcts[-8:])],
            "advice": [advice],
        }
    return result


def validate_practice(payload):
    """Check one prelims set and/or one mains answer. Returns (prelims, mains) dicts or None."""
    prelims = mains = None
    block = payload.get("prelims")
    if isinstance(block, dict) and any(block.get(k) not in (None, "") for k in ("attempted", "correct", "wrong")):
        try:
            attempted, correct, wrong = (int(float(block.get(k) or 0)) for k in ("attempted", "correct", "wrong"))
        except (TypeError, ValueError):
            raise ValueError("Prelims numbers must be whole numbers") from None
        if attempted <= 0 or correct < 0 or wrong < 0:
            raise ValueError("Enter how many questions you attempted (and how many were correct / wrong)")
        if correct + wrong > attempted:
            raise ValueError("Correct + wrong can't be more than attempted")
        prelims = {"attempted": attempted, "correct": correct, "wrong": wrong}
    block = payload.get("mains")
    if isinstance(block, dict) and any(str(block.get(k) or "").strip() for k in ("question", "marks", "comment")):
        try:
            marks = float(block.get("marks"))
            max_marks = float(block.get("maxMarks") or 10)
        except (TypeError, ValueError):
            raise ValueError("Enter the marks for your Mains answer") from None
        if not 0 < max_marks <= 250 or not 0 <= marks <= max_marks:
            raise ValueError("Marks must be between 0 and the maximum")
        mains = {"question": str(block.get("question") or "").strip()[:2000], "marks": marks, "maxMarks": max_marks,
                 "comment": str(block.get("comment") or "").strip()[:2000]}
    return prelims, mains


def answers_by_paper(data):
    counts = {paper: 0 for paper in ("GS1", "GS2", "GS3", "GS4", "OPT1", "OPT2", "ESSAY")}
    for subject, topic in all_topics(data):
        for entry in topic.get("practice", []):
            if entry.get("kind") == "mains" and subject.get("paper") in counts:
                counts[subject["paper"]] += 1
        for record in topic.get("retrievals", []):
            if record.get("answer") and not record.get("practiceIds"):
                paper = record.get("paper") or subject.get("paper")
                if paper in counts:
                    counts[paper] += 1
    full_papers = {paper: 0 for paper in counts}
    for test in data.get("tests", []):
        paper = test.get("paper")
        if paper in counts:
            counts[paper] += int(test.get("answers") or 0)
            if test.get("kind", "").startswith(("mains-gs", "optional-")) or test.get("kind") == "essay":
                full_papers[paper] += 1
    return {"answers": counts, "fullPapers": full_papers, "total": sum(counts.values())}


def admin_milestones(kd):
    prelims_year = d(kd["prelims"]).year
    return [
        {"name": "UPSC annual calendar published", "when": f"~mid-{prelims_year - 1}", "date": f"{prelims_year - 1}-06-01", "approx": True,
         "action": "Update exam dates in Settings; everything reflows"},
        {"name": "Mains-ready gate", "when": kd["mainsGate"], "date": kd["mainsGate"], "approx": False, "action": "Exit criteria in Roadmap"},
        {"name": f"CSE {prelims_year} notification & application", "when": f"~Jan–Feb {prelims_year}", "date": f"{prelims_year}-01-15", "approx": True,
         "action": "Apply in the first days — centres fill first-come; do one-time registration early"},
        {"name": "Learning cutoff", "when": kd["cutoff"], "date": kd["cutoff"], "approx": False, "action": "Last new topic learned"},
        {"name": "Hard Lock (free month)", "when": kd["lock"], "date": kd["lock"], "approx": False, "action": "No new learning"},
        {"name": "Prelims e-admit card", "when": add_days(kd["prelims"], -21), "date": add_days(kd["prelims"], -21), "approx": True, "action": "Download; check centre"},
        {"name": "Prelims", "when": kd["prelims"], "date": kd["prelims"], "approx": False, "action": ""},
        {"name": "Prelims result", "when": add_days(kd["prelims"], 18), "date": add_days(kd["prelims"], 18), "approx": True,
         "action": "Mains sprint already running — don't wait for the result"},
        {"name": "DAF-I", "when": f"~Jun–Jul {prelims_year}", "date": f"{prelims_year}-07-01", "approx": True, "action": "Mandatory for Mains; feeds the interview"},
        {"name": "Mains", "when": kd["mains"], "date": kd["mains"], "approx": False, "action": "Spread over about a week"},
        {"name": "Mains result → DAF-II", "when": f"~Nov–Dec {prelims_year}", "date": f"{prelims_year}-11-20", "approx": True, "action": "Service & cadre preferences"},
        {"name": "Interview", "when": f"~Jan–Apr {prelims_year + 1}", "date": f"{prelims_year + 1}-01-15", "approx": True, "action": "Mock interviews, DAF bank"},
    ]


# ── Data model & migration ──────────────────────────────────────────────────

DATA_VERSION = 4
TOPIC_KEEP = ("id", "name", "examType", "source", "notes", "links", "relatedTopicIds", "prerequisiteIds",
              "startDate", "completionDate", "learningSeconds", "timerStartedAt", "createdAt")
OLD_SETTINGS = ("revisionMins", "weekendRevHrs", "intervals", "activityHours", "examBufferDays", "preparation", "planner")
OLD_KEYS = ("completedRevisions", "completedPractice", "cumulativeRevisions", "subjectCycles", "activityHistory",
            "assessmentAttempts", "repairItems", "holidays", "progressTrackingVersion")


def default_data():
    return {"version": DATA_VERSION, "subjects": [], "settings": copy.deepcopy(DEFAULT_SETTINGS),
            "studyLogs": [], "offDays": [], "repairs": [], "tests": [], "caNotes": [], "caMonthsDone": [],
            "consolidations": [], "caInbox": {}}


def _new_id():
    import uuid
    return uuid.uuid4().hex[:12]


def _subject_shape(subject, position):
    defaults = SUBJECT_DEFAULTS.get(subject.get("id"), {})
    if "stream" not in subject or subject["stream"] not in STREAMS:
        old = subject.get("studyStream")
        name = subject.get("name", "").lower()
        subject["stream"] = defaults.get("stream") or ("s2" if old == "optional" or "sociology" in name or "optional" in name else "gs")
    for key, fallback in (("order", defaults.get("order", 100 + position)),
                          ("budgetHours", defaults.get("budgetHours", round(len(subject.get("topics", [])) * DEFAULT_GUIDE_HOURS))),
                          ("paper", defaults.get("paper")), ("targetDate", defaults.get("targetDate")),
                          ("mainsGate", defaults.get("mainsGate", True)), ("color", "#d4af37"),
                          ("resources", []), ("ntfyTopic", "")):
        subject.setdefault(key, fallback)
    subject.setdefault("topics", [])
    strategy = subject.get("strategy") if isinstance(subject.get("strategy"), dict) else {}
    if not subject.get("resources") and strategy.get("resources"):
        subject["resources"] = [{key: str(item.get(key, "")) for key in ("tier", "title", "scope", "reason")}
                                for item in strategy["resources"] if isinstance(item, dict)]
    if set(strategy) - {"profile"}:
        subject["strategy"] = {"profile": strategy.get("profile", "")}
    subject.setdefault("strategy", {"profile": ""})
    for key in ("studyStream", "defaultStages", "notes_import", "roi"):
        subject.pop(key, None)


def _topic_shape(topic):
    topic.setdefault("examType", "both")
    topic.setdefault("status", "not-started")
    topic.setdefault("sheet", {"front": False, "back": False})
    topic.setdefault("blurtPct", None)
    topic.setdefault("retrievals", [])
    topic.setdefault("parkedReason", None)
    topic.setdefault("noteUrl", None)
    topic.setdefault("mainsReady", None)
    topic.setdefault("practice", [])
    for key in ("links", "relatedTopicIds", "prerequisiteIds"):
        topic.setdefault(key, [])
    topic.setdefault("learningSeconds", 0)
    topic.setdefault("timerStartedAt", None)


def migrate(data):
    """Bring any stored data up to DATA_VERSION. Returns True when something changed."""
    if not isinstance(data, dict):
        raise ValueError("Tracker data must be a JSON object")
    changed = False
    if data.get("version", 0) < DATA_VERSION:
        changed = True
        old_settings = data.get("settings", {}) or {}
        settings = copy.deepcopy(DEFAULT_SETTINGS)
        exams = old_settings.get("examDates", {}) or {}
        for exam in ("prelims", "mains"):
            if exams.get(exam):
                settings["examDates"][exam] = exams[exam]
        if isinstance(old_settings.get("ntfy"), dict):
            settings["ntfy"].update(old_settings["ntfy"])
        for key, value in old_settings.items():
            if key in DEFAULT_SETTINGS and key not in ("examDates", "ntfy", "weekdayHours", "weekendHours"):
                settings[key] = value
        data["settings"] = settings
        completed = data.get("completedRevisions", {}) or {}
        attempts = {a.get("id"): a for a in data.get("assessmentAttempts", [])}
        for position, subject in enumerate(data.get("subjects", [])):
            _subject_shape(subject, position)
            for topic in subject["topics"]:
                old_status = topic.get("status")
                kept = {key: topic[key] for key in TOPIC_KEEP if key in topic}
                topic.clear()
                topic.update(kept)
                if old_status in ("completed", "pipeline-complete") and topic.get("completionDate"):
                    topic["status"] = "learned"
                    retrievals = []
                    for stage in ("R1", "R3", "R7", "R30"):
                        record = completed.get(f"{topic['id']}_{stage}")
                        if not record:
                            continue
                        stamp = record.get("completedAt") if isinstance(record, dict) else record
                        try:
                            when = (datetime.fromtimestamp(stamp / 1000, IST).date().isoformat()
                                    if isinstance(stamp, (int, float)) else str(stamp)[:10])
                            d(when)
                        except (TypeError, ValueError, OverflowError, OSError):
                            continue
                        confidence = record.get("confidence", 2) if isinstance(record, dict) else 2
                        retrievals.append({"id": _new_id(), "date": when, "stage": stage, "minutes": 0,
                                           "score": {1: 55, 2: 75, 3: 88}.get(confidence, 75), "scoreType": "self",
                                           "answer": False, "migrated": True})
                    topic["retrievals"] = sorted(retrievals, key=lambda r: r["date"])
                elif old_status == "learning":
                    topic["status"] = "learning"
                else:
                    topic["status"] = "not-started"
                    topic.pop("startDate", None)
                    topic.pop("completionDate", None)
                _topic_shape(topic)
        logs = []
        for log in data.get("studyLogs", []):
            stage = str(log.get("stage") or log.get("revType") or "learning").lower()
            logs.append({"id": log.get("id") or _new_id(), "topicId": log.get("topicId"), "date": log.get("date"),
                         "hours": float(log.get("hours", 0) or 0),
                         "kind": "learning" if stage == "learning" else "retrieval",
                         "source": log.get("source", "manual")})
        data["studyLogs"] = logs
        data["offDays"] = sorted(set(data.get("holidays", []) or []))
        data["repairs"] = [
            {"id": item.get("id") or _new_id(), "topicId": item.get("topicId"), "subjectId": item.get("subjectId"),
             "category": item.get("category", "concept"), "note": "", "created": item.get("dueDate"),
             "due": item.get("dueDate"), "done": False}
            for item in data.get("repairItems", []) or []
            if item.get("status") not in ("cancelled", "resolved", "closed")
            and not attempts.get(item.get("attemptId"), {}).get("voided")
        ]
        tests = []
        for attempt in attempts.values():
            if attempt.get("voided"):
                continue
            kind = {"mcq": "prelims-sectional", "writing": "answers"}.get(attempt.get("kind"), "prelims-sectional")
            score = attempt.get("netMarks", attempt.get("score"))
            tests.append({"id": attempt.get("id") or _new_id(), "date": attempt.get("date"), "kind": kind,
                          "score": score, "maxScore": attempt.get("maxMarks"), "minutes": attempt.get("minutes"),
                          "answers": 1 if kind == "answers" else 0, "paper": None, "errors": [], "notes": attempt.get("notes", "")})
        data["tests"] = tests
        for key in OLD_KEYS:
            data.pop(key, None)
        data["version"] = DATA_VERSION
    for key, empty in (("subjects", []), ("studyLogs", []), ("offDays", []), ("repairs", []), ("tests", []), ("caNotes", []),
                       ("caMonthsDone", []), ("consolidations", [])):
        if not isinstance(data.get(key), list):
            data[key] = empty
            changed = True
    if not isinstance(data.get("caInbox"), dict):
        # UPSC Essentials inbox decisions: article id → {"state": "added" | "dismissed", "date": ...}
        data["caInbox"] = {}
        changed = True
    if not isinstance(data.get("settings"), dict):
        data["settings"] = copy.deepcopy(DEFAULT_SETTINGS)
        changed = True
    if "reviewMinWeeks" not in data["settings"]:
        # Dec 2026 resize: the old defaults (Sunday 5 h, monthly 4 h, quarterly 5 h) move to 1.5 / 3 / 4.
        # Values the user changed themselves are kept.
        for key, old, new in (("sundayReservedHours", 5, 1.5), ("monthlyReviewHours", 4, 3), ("quarterlyReviewHours", 5, 4)):
            if data["settings"].get(key) == old:
                data["settings"][key] = new
                changed = True
    for key, value in DEFAULT_SETTINGS.items():
        if key not in data["settings"]:
            data["settings"][key] = copy.deepcopy(value)
            changed = True
    for key in OLD_SETTINGS:
        if key in data["settings"]:
            data["settings"].pop(key)
            changed = True
    for position, subject in enumerate(data["subjects"]):
        before = len(subject)
        _subject_shape(subject, position)
        changed = changed or len(subject) != before
        for topic in subject["topics"]:
            before = len(topic)
            _topic_shape(topic)
            changed = changed or len(topic) != before
    return enforce_single_active(data) or changed


SUBJECT_BATCH_FILES = (os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "subject_additions_2026_12.json"),)


def add_subject_batches(data, files=None):
    """Add each published batch of new subjects once to an existing tracker. Returns True when something changed.

    A batch is recorded in data["subjectBatches"] the first time it is applied, so a subject the user later
    deletes is not added back. Subjects whose id already exists are never touched, and an empty tracker
    (no subjects yet) is left alone.
    """
    if not data.get("subjects"):
        return False
    files = SUBJECT_BATCH_FILES if files is None else files
    applied = data.setdefault("subjectBatches", [])
    changed = False
    for path in files:
        try:
            with open(path, encoding="utf-8") as handle:
                batch = json.load(handle)
        except (OSError, ValueError):
            continue
        if batch.get("batch") in applied:
            continue
        existing = {subject.get("id") for subject in data["subjects"]}
        for subject in batch.get("subjects", []):
            if subject.get("id") in existing:
                continue
            subject = copy.deepcopy(subject)
            _subject_shape(subject, len(data["subjects"]))
            for topic in subject["topics"]:
                _topic_shape(topic)
            data["subjects"].append(subject)
        applied.append(batch.get("batch"))
        changed = True
    return changed


CONTENT_UPDATE_FILES = (os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "alignment_2028.json"),)


def _resource_key(resources):
    return [tuple(str(item.get(key, "")) for key in ("tier", "title", "scope")) for item in resources or [] if isinstance(item, dict)]


def _with_content_notes(topic, update, old_page):
    """The topic's notes with the new PDF page and the update's lines. Anything the user wrote stays."""
    notes = topic.get("notes") or ""
    if old_page is not None:
        notes = re.sub(rf"^(Topic [^\n]*\| PDF page ){old_page}(?=\n|$)", rf"\g<1>{update['page']}", notes, count=1)
    lines = [f"{label}: {update[key]}" for key, label in (("add", "2028 addition"), ("correct", "2028 correction")) if update.get(key)]
    return "\n".join(part for part in (notes, *(line for line in lines if line not in notes)) if part)


def apply_content_updates(data, files=None):
    """Apply each published books-and-syllabus update once to an existing tracker. Returns True when something changed.

    Only descriptive fields change: a subject's sourceDocument and resources, and a topic's source document/page and
    notes. Status, dates, hours, revisions, practice, links and current affairs are never touched. A resource list the
    user edited is kept, as are their own topic notes. The update is recorded in data["contentUpdates"], so later
    edits by the user stay; subjects or topics that are not in the tracker are skipped.
    """
    if not data.get("subjects"):
        return False
    files = CONTENT_UPDATE_FILES if files is None else files
    applied = data.setdefault("contentUpdates", [])
    changed = False
    for path in files:
        try:
            with open(path, encoding="utf-8") as handle:
                batch = json.load(handle)
        except (OSError, ValueError):
            continue
        if batch.get("batch") in applied:
            continue
        for subject in data["subjects"]:
            update = batch.get("subjects", {}).get(subject.get("id"))
            if not update:
                continue
            if _resource_key(subject.get("resources")) in ([], _resource_key(update["replacesResources"])):
                subject["resources"] = copy.deepcopy(update["resources"])
            old_document, subject["sourceDocument"] = subject.get("sourceDocument"), update["sourceDocument"]
            for topic in subject["topics"]:
                change = update["topics"].get(topic["id"])
                if not change:
                    continue
                source = topic.get("source") or {}
                ours = bool(source.get("document")) and source.get("document") == old_document
                topic["notes"] = _with_content_notes(topic, change, source.get("page") if ours else None)
                if ours:
                    source.update(document=update["sourceDocument"], page=change["page"])
        applied.append(batch.get("batch"))
        changed = True
    return changed


DATE_UPDATE_FILES = tuple(os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", name)
                          for name in ("start_dates_2027_01.json", "extra_hours_2027_01.json", "saturday_split_2027_09.json",
                                       "start_dates_2027_01_03.json"))


def apply_date_updates(data, files=None):
    """Apply each published change of plan dates or hours once to an existing tracker. Returns True when something changed.

    A date moves only while it still holds the value the update was written for ("from"), so a date the user has
    changed since is kept. A start-date change whose "from" no longer matches skips the whole update. Progress is
    never touched. Recorded in data["contentUpdates"], so later edits by the user stay.
    """
    changed = False
    for path in DATE_UPDATE_FILES if files is None else files:
        try:
            with open(path, encoding="utf-8") as handle:
                batch = json.load(handle)
        except (OSError, ValueError):
            continue
        settings = data.get("settings") or {}
        start = batch.get("settings", {}).get("startDate")
        if (not data.get("subjects") or batch.get("batch") in data.get("contentUpdates", [])
                or (start and settings.get("startDate") != start["from"])):
            continue
        for key, move in batch.get("settings", {}).items():
            if settings.get(key, DEFAULT_SETTINGS.get(key)) == move["from"]:
                settings[key] = move["to"]
        for subject in data["subjects"]:
            move = batch.get("targets", {}).get(subject.get("id"))
            if move and subject.get("targetDate") == move["from"]:
                subject["targetDate"] = move["to"]
        data["offDays"] = sorted(set(data.get("offDays", [])) | set(batch.get("offDays", [])))
        data.setdefault("contentUpdates", []).append(batch["batch"])
        changed = True
    return changed


TOPIC_LINK_FILES = (os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "topic_links_2026_12.json"),)
LINK_REASONS = {"architecture": "Named in the topic architecture", "pyq": "Asked together in a UPSC question"}


def load_topic_links(files=None):
    """Published related-topic maps merged into one: {"themes": [...], "links": {topicId: {otherId: reason}}}."""
    files = TOPIC_LINK_FILES if files is None else files
    merged = {"themes": [], "links": {}}
    for path in files:
        try:
            with open(path, encoding="utf-8") as handle:
                batch = json.load(handle)
        except (OSError, ValueError):
            continue
        merged["themes"].extend(batch.get("themes", []))
        for topic_id, others in batch.get("links", {}).items():
            known = merged["links"].setdefault(topic_id, {})
            for other, reason in others.items():
                known.setdefault(other, reason)
    return merged


def link_reason(reason):
    """Plain words for a stored link reason."""
    if not reason:
        return "Added by you"
    if reason.startswith("theme:"):
        return "Theme: " + reason[len("theme:"):]
    return LINK_REASONS.get(reason, reason)


def add_topic_links(data, files=None):
    """Merge each published related-topic map once into the tracker's relatedTopicIds. Returns True when changed.

    Links are only added, never removed, so links the user made stay. A batch is recorded in data["linkBatches"]
    the first time it is applied, so a link the user removes later is not added back. Links to topics that are
    not in the tracker are skipped.
    """
    if not data.get("subjects"):
        return False
    files = TOPIC_LINK_FILES if files is None else files
    applied = data.setdefault("linkBatches", [])
    changed = False
    for path in files:
        try:
            with open(path, encoding="utf-8") as handle:
                batch = json.load(handle)
        except (OSError, ValueError):
            continue
        if batch.get("batch") in applied:
            continue
        topics = {topic["id"]: topic for _, topic in all_topics(data)}
        for topic_id, others in batch.get("links", {}).items():
            topic = topics.get(topic_id)
            if not topic:
                continue
            related = topic.setdefault("relatedTopicIds", [])
            for other in others:
                if other in topics and other != topic_id and other not in related:
                    related.append(other)
        applied.append(batch.get("batch"))
        changed = True
    return changed


def enforce_single_active(data):
    """One active topic per stream (blueprint §5.6).

    Data from older versions (or an import) can hold several topics 'learning' in one stream.
    Keep the one with a running stopwatch, else the most logged hours, else the earliest in
    study order; park the others with a reason so no time or progress is lost.
    """
    hours = hours_index(data)
    changed = False
    for stream in STREAMS:
        active = [(position, subject, topic)
                  for position, (subject, topic) in enumerate(
                      (s, t) for s in ordered_subjects(data, stream) for t in s.get("topics", []))
                  if topic.get("status") == "learning"]
        if len(active) <= 1:
            continue
        keep = min(active, key=lambda item: (not item[2].get("timerStartedAt"),
                                             -round(hours.get(item[2]["id"], 0.0), 1), item[0]))
        for _, _, topic in active:
            if topic is keep[2]:
                continue
            topic["status"] = "parked"
            topic["parkedReason"] = (f"Auto-parked: only one active topic per {STREAM_LABELS[stream]} — "
                                     f"“{keep[2]['name']}” stays active. Finish or park it, then resume this one.")
            changed = True
    return changed
