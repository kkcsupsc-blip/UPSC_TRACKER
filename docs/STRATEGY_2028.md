# UPSC CSE 2028 — Strategy Blueprint & Tracker Specification

> Status: **Draft v2 (2 Dec 2026)**, to be agreed before implementation.
> This document is the single source of truth for *what the tracker must do*.
> v2 change: **per-topic hour estimates are removed.** Planning uses top-down subject budgets plus your measured pace (§3.1).
> Capacity figures come from [`docs/capacity_sim.py`](capacity_sim.py) (`python docs/capacity_sim.py 10 1.0`).

---

## 0. Ten principles the tracker enforces

1. **Retrieval, not rereading.** Every revision is a closed-book recall or a test, never re-reading the book.
2. **One page per topic.** On learning day each topic is compressed into a 1-page two-column Q&A sheet. After that, revision only ever touches the sheet.
3. **Expanding, adaptive gaps.** The gap after each retrieval depends on the **measured score**, not just a checkbox.
4. **Walled lanes.** Learning, revision, testing/CA and buffer hours are separate. Revision can never silently eat tomorrow's learning, and learning can never starve revision.
5. **One active topic per stream.** Finish one GS topic and one Optional topic before opening the next.
6. **Absence of errors ≠ retention.** Every topic is retrieved on a schedule for life, not only when a test happens to touch it.
7. **Bad weeks are planned for.** Missed days reflow quietly; overdue items are triaged, never piled into a red wall.
8. **Plan vs. projected, every week.** Each subject has a target window, and the tracker shows whether your real pace meets it.
9. **One month before Prelims is sacred.** No new learning after the Hard Lock.
10. **Sleep is part of the schedule.** 7–8 hours. Memory consolidation happens in sleep.

---

## 1. Key dates (provisional until UPSC publishes the 2028 calendar)

| Milestone | Date | Rule |
|---|---|---|
| Go-live / setup week | 2–6 Dec 2026 | Tracker reset, CSAT diagnostic, newspaper routine, PYQ books ready |
| Foundation starts | **Mon 7 Dec 2026** | First Polity + Sociology P1 topics |
| Sociology first pass complete | target **late Sep 2027** | Stream 2 moves on to Mains-only GS (Ethics first) |
| Prelims learning cutoff | **Tue 28 Mar 2028** | Last Prelims topic learned, so its R1→R30 finishes before the lock |
| **Hard Lock (1 month free)** | **Thu 27 Apr 2028** | Zero new learning. Only sweeps, mocks, error log |
| Prelims (provisional) | **Sun 28 May 2028** | Last Sunday of May, as in 2025 and 2026 |
| Mains (provisional) | ~25 Aug 2028 | About 90 days after Prelims |

The tracker derives every date from the Prelims date: `hardLock = prelims − 31 days`, `learningCutoff = hardLock − 30 days`. When UPSC announces the real date, change one setting and everything reflows.

---

## 2. Capacity: your real hours

- **Weekdays 4 h**, **Saturday 8 h, Sunday 8 h** (16 h per weekend) → **36 h/week**.
- Window 7 Dec 2026 → 27 Apr 2028 ≈ **72 weeks ≈ 2,590 h gross**.
- After reset weeks and inevitable lost days: ~**2,300 h usable**.

### 2.1 The normal week (Phase 1)

| Day | Lane 1 — Learning | Lane 2 — Revision | Lane 3 — Test / CA | Buffer |
|---|---|---|---|---|
| Mon | 2 h 45 **GS** | 30 m (R1/R3 due) | 45 m CA | — |
| Tue | 2 h 45 **GS** | 30 m | 45 m CA | — |
| Wed | 2 h 45 **Optional** | 30 m | 45 m CA | — |
| Thu | 2 h 45 **GS** | 30 m | 45 m CA | — |
| Fri | 2 h 45 **Optional** | 30 m | 45 m CA | — |
| Sat | 4 h **GS** (deep block) | 3 h (R7, R15, R30, maintenance, repairs) | 1 h CA consolidation | — |
| Sun | 2 h **Optional** | — | 3 h test + 1 h error log | 2 h spillover |
| **Total** | **19.75 h** (GS 12.25, Opt 7.5) | **5.5 h** | **8.75 h** | **2 h** |

Rules:
- **Revision first.** Lane 2 is done before Lane 1 each day; retrieval when fresh beats retrieval when tired.
- **Whole days per stream** (GS Mon/Tue/Thu/Sat, Optional Wed/Fri/Sun). This interleaves across days and keeps deep 2–4 h blocks. Splitting 4 h into 1 h 20 + 1 h 20 fragments deep reading.
- **Sunday spillover.** It absorbs anything missed in the week so Monday always starts clean. **If nothing was missed, those 2 hours are free.** That's your reward for a clean week.
- **Reset week every 10th week** (weekdays drop to 30 m revision + 45 m CA; weekends normal). Align these with Holi, Diwali and year-end. It costs ~95 h over the window. The simulation shows the plan still fits, and it is what keeps you going for 18 months.

### 2.2 How the week changes over time

| Phase | Window | Learning | Revision | Test / CA | What changes |
|---|---|---|---|---|---|
| **P1 Foundation** | 7 Dec 2026 → ~mid-Oct 2027 | 55% (GS 34 / Opt 21) | 15% | 24% | Weekly template above |
| **P2 Completion** | ~late Sep 2027 → 28 Mar 2028 | 55% | 15–20% | 24–30% | Stream 2 days move from Sociology to Mains-only GS. Sociology moves to maintenance + 1 optional answer in the Sunday slot. **Monthly full-length Prelims mock** from Nov 2027 (replaces one Sunday sectional), **fortnightly** from Feb 2028 |
| **P3 Static sweep** | 28 Mar → 27 Apr 2028 | 0% new | 45% | 55% | Lane 1 hours become subject-by-subject 1-page sweeps + sectional tests + 12-month CA consolidation |
| **P4 Lock month** | 27 Apr → 27 May 2028 | 0% | 40% | 60% | See §7 |
| **P5 Mains window** | 29 May → Aug 2028 | Mains-only GS | Optional + GS | Daily answer writing | See §8 |

The tracker switches phases automatically by date. It warns if a phase transition arrives before its exit criteria are met (e.g. Sociology first pass not done by late Sep 2027).

In the weekly template, "GS" days are the **Prelims stream** and "Optional" days are **Stream 2**: Sociology first, then Mains-only GS.

---

## 3. Subject order, pairing & budgets

### 3.1 Why there are no per-topic hour estimates

Draft v1 guessed hours for each topic (e.g. 2.5 h per Polity topic, 10 h per Sociology topic) and added them up. That method was wrong for three reasons:

1. **A topic's hours can't be known before you study it.** Adding up 211 guesses multiplies the error. Each guess also tends to be generous ("just in case"), so the total inflates.
2. **Expert figures like "2,200 h is enough" are top-down budgets, not sums of estimates.** You fix the total and give each subject a share. Scope is then **bounded to fit the share**: one standard source, the micro-partition, no extra PDFs. The hours are enough *because* scope is capped, not because the material naturally takes exactly that long.
3. Per-topic estimates invite "the plan says 4 h, so I'll fill 4 h" (Parkinson's law). A budget invites "I have 2 h for this; what matters most?"

**Decision:** the per-topic *estimated hours* field is **removed** from planning. In its place:

| Instead of | The tracker uses |
|---|---|
| 211 per-topic guesses | **~14 subject budgets** (hours), auto-proposed from your capacity and editable |
| "Topic will take X h" | A **guide** per topic = subject budget ÷ topics (shown, never enforced). A gentle nudge at 1.5× guide: "Going deep — still inside bounded sources?" |
| Forecast from estimates | Forecast from your **actual pace**: rolling average actual h/topic in that subject once ≥ 3 topics are done (the budget guide before that) |
| Revision time from estimates | Revision time from **actual learning hours** (§4) |

The total learning pool is fixed by your hours. When you add a subject, its budget has to come from the pool. The tracker shows the sum of budgets against the pool, so any over-commitment is visible on the day you add it, not in March 2028.

### 3.2 The two streams

Two parallel streams, **one active topic each**:
- **Prelims stream** (Mon/Tue/Thu/Sat): every Prelims-relevant GS subject.
- **Stream 2** (Wed/Fri/Sun): Sociology first, then the Mains-only GS papers.

This keeps Prelims subjects moving at full pace all the way to March 2028, while Mains-only work still finishes before the lock.

**Prelims stream:**

| # | Subject | Topics | **Budget** | Guide / topic | Simulated first pass | Why here |
|---|---|---|---|---|---|---|
| 1 | **Polity & Governance** | 57 | **120 h** | ~2.1 h | Dec 2026 → **late Feb 2027** | Foundational, static, high Prelims weight; feeds Governance, GS2 and Sociology P2 |
| 2 | **Economy** | 37 | **110 h** | ~3.0 h | → **early May 2027** | Overlaps Budget & Economic Survey (Feb 2027) |
| 3 | **Geography** | 35 | **110 h** | ~3.1 h | → **late Jul 2027** | Physical base for Environment and agriculture |
| 4 | **Environment & Ecology** | 21 | **60 h** | ~2.9 h | → **mid-Sep 2027** | Continues from biogeography; very high Prelims weight |
| 5 | **Modern History** | 22 | **65 h** | ~3.0 h | → **late Oct 2027** | Narrative, fast; opens the history block |
| 6* | Ancient + Medieval + Art & Culture | ~30 | **90 h** | ~3.0 h | → **early Jan 2028** | Prelims-heavy; *to be added* |
| 7* | Science & Technology | ~15 | **40 h** | ~2.7 h | → **early Feb 2028** | Largely CA-driven; *to be added* |
| 8* | International Relations | ~12 | **40 h** | ~3.3 h | → **mid-Mar 2028** | Static core + CA; *to be added* |

**Stream 2:**

| # | Subject | Topics | **Budget** | Guide / topic | Simulated first pass | Why |
|---|---|---|---|---|---|---|
| 1 | **Sociology Paper I** | 18 | **150 h** | ~8.3 h | Dec 2026 → **early May 2027** | Thinkers, theory and methods are the vocabulary for Paper II |
| 2 | **Sociology Paper II** | 21 | **120 h** | ~5.7 h | → **late Sep 2027** | Applies P1 theory to India; each topic links back to a P1 thinker in R15 |
| 3* | Ethics (GS4) | ~16 | **60 h** | ~3.8 h | → **early Dec 2027** | Gets the longest maturation time of the Mains-only papers before Mains |
| 4* | Indian Society + Social Justice | ~12 | **35 h** | ~2.9 h | → **mid-Jan 2028** | Overlaps Sociology P2, so it goes fast |
| 5* | Internal Security + Disaster Mgmt | ~10 | **30 h** | ~3.0 h | → **late Feb 2028** | |
| 6* | World + Post-Independence History | ~10 | **35 h** | ~3.5 h | → **late Mar 2028** | |

| | Hours |
|---|---|
| **Total learning budget** | **1,065 h** |
| Not yet budgeted: CSAT reserve (depends on diagnostic) | up to 60 h |
| Free learning-lane capacity left before lock (contingency) | ~80–140 h |

Within each subject, follow the PDF layer order (Layer 1 → last layer). Prerequisites already in the data still block starts. Budgets for subjects marked * are placeholders until you add their micro-partitions; the tracker re-divides them then.

**CSAT:** take one full diagnostic paper in setup week.
- ≥ 60%: fortnightly practice paper from Oct 2027 in the Sunday test slot.
- 40–60%: 2 h/week from Jun 2027 (taken from the Sunday spillover).
- < 40%: 3–4 h/week from Feb 2027. Re-run the simulation; this shifts dates.

**Current affairs:** 45 m every weekday (one newspaper, syllabus-mapped) + 1 h Saturday consolidation. Every CA note is **tagged to a topic** so it surfaces at that topic's next R15 or maintenance retrieval. Budget, Economic Survey and Budget 2028 go in the Feb CA slots.

---

## 4. The topic lifecycle (lean, retrieval-based)

`L` = your **actual** learning hours for the topic. Stage time scales with it, between a floor and a cap.

| Stage | When | What you do | Time | Score captured |
|---|---|---|---|---|
| **L0 Learn** | Day 0 | Read one bounded unit, asking "why / how" at every subheading → close the book → **blurt 10 min** on a blank sheet → reopen and mark gaps → build the **1-page Q&A sheet** (questions left, crisp answers right), focused on gaps | `L` | **Blurt %**: share of key points recalled cold |
| **R1** | D+1 | Cover the right column and answer every question. Prelims topics: + 5–10 topic PYQs | 12% of L (20–45 m) | Recall % |
| **R3** | D+3 | Only items missed or hesitated in R1 | 5% (10–20 m) | Recall % on those items |
| **R7** | D+7 (Saturday batch) | Generative: **1 timed Mains answer** (150 words / 7 min) or **15 mixed MCQs** that include an older subject | 10% (20–35 m) | MCQ % or self-marked answer |
| **R15** | D+15 | **Explain it aloud in 2 min** (Feynman) + **attach one CA example** to the sheet. Sociology: link a P2 topic to a P1 thinker | 5% (10–20 m) | Self-check (fluent / stuck) |
| **R30** | D+30 | Full cold recall of the whole sheet | 7% (15–30 m) | Recall %, which decides graduation |
| **M1, M2, M…** | ~D+60, D+120, then about every 90 days | 10–20 m sheet recall **or** 10 MCQs. A Sunday test that covers the topic counts | 5% (10–20 m) | Recall % / MCQ % |

**Whole lifecycle ≈ 40% of learning time + ~5% per maintenance.** The old 11-stage pipeline cost ~12 h per topic (~2,500 h for 211 topics, more than your total hours). The old stages fold in like this:

| Old stage | Now lives in |
|---|---|
| MN (micro notes) | The 1-page sheet built on L0 |
| PYQ | R1 |
| ERA / MCQA (error analysis) | The error log → repair items (§5.4) |
| MCQ / MAINS | R7 + Sunday tests |
| MVA (value addition) | R15 CA link |
| R1 / R3 / R7 / R30 | Same names, and now they match their day numbers |

### 4.1 How many times each topic is retrieved before Prelims

From the simulation (lifecycle + maintenance before the Hard Lock, plus 2 sweeps in the lock month):

| Learned in | Retrievals before lock | + lock-month sweeps | **Total** |
|---|---|---|---|
| Dec 2026 – Mar 2027 | ~10 | 2 | **~12** |
| Apr – Jun 2027 | ~9 | 2 | **~11** |
| Jul – Sep 2027 | ~8 | 2 | **~10** |
| Oct – Dec 2027 | ~7 | 2 | **~9** |
| Jan – Mar 2028 | ~5–6 | 2 | **~7–8** |

---

## 5. Adaptive rules (how the tracker decides *when*)

### 5.1 Score → next gap

The score source is chosen in this order: measured recall % (Q&A items answered correctly / total) → MCQ accuracy → self-rating. Self-ratings are a fallback, because the illusion of competence makes them unreliable.

| Score | Effect on next gap |
|---|---|
| ≥ 85% | × 1.5 (maintenance gap capped at 120 days) |
| 70–84% | × 1.0 |
| 50–69% | × 0.6, topic turns amber |
| < 50% | **Reset**: next retrieval in 3 days, then 7, then it rejoins the ladder; a repair item is created |

R1→R3→R7 are never stretched beyond × 1.5. The early ladder exists to stabilise the memory.

### 5.2 Overdue triage (no red walls)

| Overdue by | Rule |
|---|---|
| ≤ 3 days | Do it normally |
| 4–14 days | Do it, but the next gap is **not** extended even if you score high |
| > 14 days | It becomes a **re-entry** retrieval: scored fresh, and the score decides the ladder position |

Order when catching up: R1 > R3 > R7 > repairs > R15 > R30 > maintenance (oldest first).

### 5.3 Backlog guard (enforced)

If overdue revision for a stream exceeds the next 7 days of Lane 2 + buffer, or any R-stage is more than 7 days overdue:
- New learning for that stream **pauses**.
- Its Lane 1 hours clear the backlog.
- The dashboard shows "Recovery mode".
- Learning resumes automatically once the backlog clears.

The simulation shows this triggers for ~1.6 h/week on average. It is a normal part of the plan, not a failure.

### 5.4 Error log → repair loop

Every wrong answer from a Sunday test or R-stage is logged and classified as **Concept gap / Memory lapse / Misreading trap**. Each one creates a **repair item**:
- Due +2 days, 10–15 minutes.
- Correct the 1-page sheet.
- Retest at the next retrieval.

Only that topic's ladder resets (§5.1). The rest of the subject is untouched. Never re-read a whole book because you forgot three facts.

### 5.5 Missed days & life

- Mark a day **Off** (sick, family, festival). The plan reflows, and nothing turns red because of a declared off day.
- A missed learning day is absorbed by Sunday spillover. If that's already used, the subject's projected date moves, and you see it on the roadmap.

### 5.6 One topic per stream

- Starting a second GS topic while one is in progress is blocked: "Finish or park *X* first".
- Parking needs a reason (e.g. waiting for a book). Parked topics are listed on the dashboard.

---

## 6. Topic-level record (what each topic shows)

| Field | Purpose |
|---|---|
| Status | not started / learning / in lifecycle / maintenance / parked |
| Learning hours (actual) vs guide | Actual hours drive stage durations and the subject's pace; the guide (budget ÷ topics) is shown for reference only |
| Blurt % | First-recall quality; low blurt % predicts a hard topic |
| 1-page sheet done ✓ | A topic can't finish learning without its sheet |
| Stage history | Date, minutes, score for every R/M retrieval |
| Last retrieval / score / next due | Core of the staleness view |
| **Health** | 🟢 last score ≥ 75% and on time · 🟡 50–74% or ≤ 7 d overdue · 🔴 < 50%, > 14 d overdue, or ≥ 3 open repairs |
| Open repairs, CA links, PYQs done, answers written | Readiness signals |

**Subject view:** % green topics, staleness heatmap (days since last retrieval per topic), **budget burn** (hours used vs topics done), and projected vs target window.

---

## 7. The lock month (27 Apr → 27 May 2028)

- **No new books, PDFs or topics.** The error log is the only "new" material.
- **Weekdays:** 1-page sheet sweeps by subject rotation.
  - Sweep 1: 27 Apr → 10 May, all subjects.
  - Sweep 2: 11 → 22 May, faster, weak (amber/red) topics first.
  - 23 → 27 May: error log + CA only.
- **CSAT:** 2 timed papers/week.
- **Weekends:** full-length GS mock at **9:30** and CSAT at **2:30** (exam timings), then a post-mortem into the error log.
- **≈ 9 GS mocks + 9 CSAT** in the month. If you can take leave, the tracker scales the template up.
- Sleep fixed and wake time matched to the exam day from the start of the month.

---

## 8. After Prelims (Mains & Interview), brief

- **Mains window (29 May → Aug 2028):** no new learning; every Mains paper was learned before the lock. The window is for Sociology + Mains-only GS revision from the 1-page sheets, daily timed answers (GS + Optional), a weekly essay, Ethics case studies and full Mains test papers.
- **Interview:** DAF bank (hobbies, graduation, home state, job) and verbal R15 practice. Planned in 2028; not part of the current build.

---

## 9. Capacity verdict (honest)

Where your ~2,590 gross hours go before the lock (`python docs/capacity_sim.py 10 1.0`):

| Use | Hours | Share |
|---|---|---|
| First-pass learning (whole syllabus, budgets in §3.2) | ~1,065 | 41% |
| Lifecycle + maintenance retrievals | ~640 | 25% |
| Current affairs | ~345 | 13% |
| Sunday tests + error log | ~290 | 11% |
| Spillover buffer + reset weeks + contingency | ~250 | 10% |

This lines up with the common expert figure of "~2,200+ hours over 15–18 months". Fewer than half of those hours are first reading; the rest is retrieval, current affairs and testing.

| Scenario | Outcome |
|---|---|
| **Whole syllabus incl. Mains-only GS, on budget**, reset every 10 weeks | ✅ Prelims stream done **11 Mar 2028**, Stream 2 done **20 Mar 2028**, before the 28 Mar cutoff |
| Same, but every subject overruns its budget by 15% | ❌ IR, Security and World History spill into the lock (~40 h) |

What follows:
1. **The budget is the discipline.** Staying within ~10% of each subject's budget is what makes 2,200 h enough. The tracker shows budget burn per subject from day one.
2. **Pace is checked early.** After ~10 Polity topics (mid-Jan 2027) the tracker knows your real h/topic. If Polity runs > 10% over, act then: tighten sources, rebalance budgets between subjects, or add an hour on weekends.
3. **Protect the contingency.** Unplanned scope (extra books, coaching PDFs) is the most common way it disappears. The CSAT reserve comes out of the same contingency if the diagnostic shows you need it.

---

## 10. What the tracker must do — implementation phases

| Phase | Deliverable | Done when |
|---|---|---|
| **0. Secure & clean** | Credentials out of source (env var + salted hash); remove ~3,750 commented legacy lines in `app.py`; reset the 2 test-click topics | No secret in repo; all tests pass |
| **1. Calendar & lanes** | Hours 4/8/8; provisional exam dates → derived Hard Lock and learning cutoff; **day-of-week stream assignment**; lanes incl. buffer pool; **one active topic per stream enforced** (API + UI); **backlog guard enforced**; reset weeks; Off days | Starting a 2nd GS topic is refused; guard pauses learning in tests |
| **2. Lean lifecycle engine** | Stages L0/R1/R3/R7/R15/R30 + maintenance ladder; durations as % of actual L; score capture per stage; §5.1 adaptive gaps; §5.2 overdue triage; repair items consume Lane 2; migration from the 11-stage model | Simulated topic follows the §4 timeline; score < 50% resets |
| **3. Budgets, roadmap & projection** | **Remove per-topic estimated hours from planning**; subject budgets auto-proposed from capacity (editable; sum checked against the learning pool); per-topic guide; subject queues per §3.2; forward projection from rolling actual h/topic (budget guide until ≥ 3 topics done); Dashboard: budget burn, target vs projected, slack days, Prelims-ready date | Changing pace moves projected dates; over-budget and late subjects flagged; adding a subject shows its effect on the pool |
| **4. Retention visibility** | Topic health; staleness heatmap; **Sunday test builder** (current subject + maintenance-due topics); error log → repair → retest; CA log tagged to topics, surfacing at R15/M | Every topic has a next-due date until Prelims |
| **5. Lock month & mocks** | Auto sweep schedule; mock tracker (GS score trend, CSAT safety margin); exam-time templates | Lock month generates with no new-learning slots |
| **6. Syllabus completion** | Missing subjects (as you add them), CSAT/Essay/Ethics modules, Mains-window mode, DAF bank | Re-run simulation with real topic lists |

Small bugs to fix along the way (verified):
- Calendar asks confidence for every stage (`static/js/app.js:1474`).
- Batch notification shows "/3" for a 2-round batch (`app.py:6451`).
- Server-local time instead of IST (`app.py:7016`).
- Hardcoded R3/R4/R5 windows (`app.py:5897`).
- Milestone UI written but never mounted (`static/js/planner.js:229`).

---

## 11. Open decisions

1. Weekend hours confirmed as **8 h Sat + 8 h Sun**?
2. Subject budgets in §3.2: accept as the starting point (they re-divide automatically when you add subjects)?
3. Repository visibility: make private (recommended).
4. CSAT diagnostic result (decides the CSAT reserve).
