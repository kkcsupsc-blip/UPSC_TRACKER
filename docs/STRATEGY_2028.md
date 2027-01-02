# UPSC CSE 2028 — Strategy Blueprint & Tracker Specification

> Status: **Draft v3 (2 Dec 2026)**, to be agreed before implementation.
> This document is the single source of truth for *what the tracker must do*, from today until the final result.
>
> - v2: per-topic hour estimates removed; top-down subject budgets plus measured pace.
> - v3: **every topic is studied for Prelims and Mains together**; Mains-heavy subjects come first so that you are **Mains-ready by December 2027**; the plan now covers the **full horizon through Interview**.
>
> **Sources.** The study-method research (Dunlosky et al. 2013; Cepeda et al. 2008), exam structure and past date patterns come from general knowledge. Capacity figures come from [`docs/capacity_sim.py`](capacity_sim.py) (`python docs/capacity_sim.py 10 1.0`) run on your real hours and real topic counts. Exam dates are **provisional** until UPSC publishes its 2028 calendar.

---

## 0. Principles the tracker enforces

1. **One topic, both exams.** Every GS topic is studied once, in integrated mode: the Prelims facts *and* the Mains dimensions, in the same session. There is no separate "Prelims reading" and "Mains reading".
2. **Mains-ready by December 2027.** Analytical, Mains-heavy subjects are learned first; fact-heavy, Prelims-dominant subjects last (closest to Prelims, where recency helps).
3. **Writing from week one.** Every Mains-relevant topic produces timed answers inside its own revision cycle. Writing is never postponed to "after the syllabus".
4. **Retrieval, not rereading.** Revision is closed-book recall or a test, never re-reading the book.
5. **One sheet per topic.** Each topic is compressed into a 2-sided sheet (Prelims Q&A on the front, Mains framework on the back). After learning day, revision only touches the sheet.
6. **Adaptive gaps.** The gap after each retrieval depends on the measured score.
7. **Walled lanes.** Learning, revision, testing/CA and buffer hours are separate.
8. **One active topic per stream.** Finish before you open the next.
9. **Absence of errors ≠ retention.** Every topic stays on a retrieval schedule until the exam.
10. **Bad weeks are planned for.** Missed days reflow quietly; overdue items are triaged, never piled into a red wall.
11. **Budgets, not guesses.** Subjects get hour budgets; your real pace drives the forecast (§3.1).
12. **The month before Prelims is sacred**, and sleep (7–8 h) is part of the schedule.

---

## 1. What the full journey involves

### 1.1 Exam structure (what the tracker prepares you for)

| Stage | Papers | Marks | Note |
|---|---|---|---|
| **Prelims** | GS Paper I (100 Qs) | 200 | Decides the cutoff; ⅓ negative marking |
| | CSAT (80 Qs) | 200 | **Qualifying at 33%**, but failing it ends the attempt |
| **Mains** | Paper A (Indian language) + Paper B (English) | 300 each | **Qualifying at 25%**. Fail either and your other papers are **not evaluated** |
| | Essay (2 essays in 3 h) | 250 | Merit |
| | GS I–IV (20 Qs in 3 h each: 10 × 150 words, 10 × 250 words) | 4 × 250 | Merit. GS IV = Ethics with case studies |
| | Sociology Paper I & II | 2 × 250 | Merit |
| **Interview** | Personality test | 275 | Merit. **Final merit out of 2,025** |

### 1.2 Key dates (provisional; past-year patterns, to be confirmed against the official UPSC calendar)

| Milestone | Expected | Action / rule |
|---|---|---|
| Go-live / setup | Dec 2026 | Tracker reset, CSAT diagnostic, newspaper routine, PYQ books |
| Foundation starts | **Sun 3 Jan 2027** | Polity only in January; Sociology P1 from 1 Feb |
| UPSC annual calendar for 2028 | ~mid-2027 | Tracker updates every derived date from it |
| **Mains-ready gate** | **31 Dec 2027** | §2.3 exit criteria |
| CSE 2028 notification | ~Jan–Feb 2028 | **Apply in the first days.** Centres fill on first-come basis. Do the one-time registration early |
| Prelims learning cutoff | **Tue 28 Mar 2028** | Last new topic learned |
| **Hard Lock (1 month free)** | **Thu 27 Apr 2028** | No new learning |
| Prelims e-admit card | ~3 weeks before Prelims | |
| **Prelims** | **Sun 28 May 2028** (provisional) | |
| Prelims result | ~2–3 weeks later | Start Mains prep the next day; don't wait for the result |
| DAF-I | ~Jun–Jul 2028 | Mandatory to sit for Mains; answers feed the Interview |
| **Mains** | **~late Aug 2028** (spread over about a week) | |
| Mains result → DAF-II | ~Nov–Dec 2028 | Service and cadre preferences |
| **Interview** | ~Jan–Apr 2029 | |
| Final result | ~Apr–May 2029 | |

Derived automatically: `hardLock = prelims − 31 days`, `learningCutoff = hardLock − 30 days`. Change one date and everything reflows.

---

## 2. Capacity and the shape of the journey

- **Weekdays 4 h, Saturday 8 h, Sunday 8 h → 36 h/week**.
- Window 3 Jan 2027 → 18 Apr 2028 ≈ 67 weeks ≈ **2,420 h gross**.

### 2.1 Two streams, both integrated

The two streams exist for **interleaving** (switching subjects across days improves retention) and to run the **Optional in parallel** (500 marks, long maturation time). Neither stream is "Prelims-only":

- **GS Core stream** (Mon / Tue / Thu / Sat): Polity, Economy, Geography, Environment, Modern History, IR, then Ancient/Medieval/Art & Culture and S&T. Every topic is studied for both exams.
- **Stream 2** (Wed / Fri / Sun): Sociology P1 → P2, then the GS Mains specials (Society/Social Justice, Ethics, Security/Disaster Management, World/Post-Independence History).

From Feb 2027 the normal learning hours split **50 : 50** between the streams (January is Polity only), so the Mains specials are finished by December.

### 2.2 The normal week

| Day | Lane 1 — Learning | Lane 2 — Revision | Lane 3 — Test / CA | Buffer |
|---|---|---|---|---|
| Mon | 2 h 45 **GS Core** | 30 m (R1/R3 due) | 45 m CA | — |
| Tue | 2 h 45 **GS Core** | 30 m | 45 m CA | — |
| Wed | 2 h 45 **Stream 2** | 30 m | 45 m CA | — |
| Thu | 2 h 45 **GS Core** | 30 m | 45 m CA | — |
| Fri | 2 h 45 **Stream 2** | 30 m | 45 m CA | — |
| Sat | 4 h **GS Core** (deep block) | 3 h (R7 answers, R15, R30, maintenance, repairs) | 1 h CA consolidation | — |
| Sun | 2 h **Stream 2** | — | 3 h test (rotation in §4.3) + 1 h error log | 2 h spillover |
| **Total** | **19.75 h** | **5.5 h** | **8.75 h** | **2 h** |

**January 2027 is Polity only:** every learning block, Stream 2 days included, goes to Polity until 31 January. Both streams run from 1 February.

From Feb 2027, Saturday's 4 h block alternates weekly between GS Core and Stream 2 to reach the 50 : 50 split.

Rules:
- **Revision first** each day.
- **Whole days per stream**, which protects deep 2–4 h blocks.
- **Sunday spillover** absorbs anything missed; if nothing was missed, it's free time.
- **Reset week every 10th week** (weekdays drop to 30 m revision + 45 m CA; weekends normal), aligned with festivals and year-end.

### 2.3 Phases from today to the final result

| Phase | Window | Learning focus | Writing & testing | Exit gate |
|---|---|---|---|---|
| **P0 Setup** | Dec 2026 | — | CSAT diagnostic | Tracker live, routine set |
| **P1 Foundation** | 3 Jan 2027 → 30 Jun 2027 | GS Core: Polity → Economy → Geography (start). Stream 2: Sociology P1 → P2 (start) | One answer per topic in R7 (structure first, then timed from Mar 2027); Sunday: 1.5 h MCQs + 1.5 h answers | Writing speed 150 words in ≤ 8 min |
| **P2 Mains build** | 1 Jul → 31 Dec 2027 | GS Core: Geography → Environment → Modern History → IR. Stream 2: Sociology P2 → Society/SJ → Ethics | Sunday 4-week rotation (§4.3): full GS papers, essays, Optional papers, sectionals. ≥ 1 answer/week externally reviewed | **Mains-ready (31 Dec 2027)**, see below |
| **P3 Prelims conversion** | 1 Jan → 27 Apr 2028 | GS Core: Ancient/Medieval/Art & Culture → S&T (fact-heavy, learned closest to Prelims). Stream 2: Security/DM → World/Post-Independence. **28 Mar → 27 Apr: static sweep** | Prelims mocks monthly (Jan) → fortnightly (Feb–Mar) → weekly (Apr); CSAT; Mains writing kept to 1 h/week until end Feb, then paused | All learning done by 28 Mar |
| **P4 Lock month** | 27 Apr → 27 May 2028 | **None** | §7 | Prelims |
| **P5 Mains sprint** | 29 May → Mains (~12 weeks) | **None.** Every Mains paper was learned before the lock | §8.1 | Mains |
| **P6 Interview** | Mains → Interview | DAF-based | §8.2 | Final result |

**Mains-ready gate (31 Dec 2027):**
- First pass done: Polity, Economy, Geography, Environment, Modern History, IR, Sociology P1 + P2, Society/SJ, Ethics. In the simulation, Ethics finishes on 19 Dec.
- ≥ 6 full GS Mains papers written under time, ≥ 6 essays, ≥ 3 full Sociology papers.
- Speed: 150 words in 7 min and 250 words in 11 min.
- Every Mains-relevant topic has its Mains framework (back of the sheet) and at least one timed answer.

Two smaller Mains areas, **Security/Disaster Management** (~2–3 GS3 questions) and **World/Post-Independence History** (~1–2 GS1 questions), finish in Jan–Feb 2028. If you want them inside the December gate as well, that needs about +1 h/week from Jun 2027 (e.g. weekends at 8.5 h).

The tracker switches phases by date and warns when a gate is at risk, from the day the projection says so.

---

## 3. Subjects: order, budgets, pace

### 3.1 Budgets, not per-topic estimates

Per-topic hour estimates are **removed from planning**. A topic's hours can't be known in advance, and adding up 211 guesses inflates the total. Expert figures like "~2,200 h over 15–18 months" are **top-down budgets**: fix the total, give each subject a share, and keep the scope inside that share (one standard source, the micro-partition, no extra PDFs).

| Instead of | The tracker uses |
|---|---|
| 211 per-topic guesses | **~14 subject budgets**, auto-proposed from your capacity, editable; their sum is checked against the learning pool |
| "Topic takes X h" | A **guide** = subject budget ÷ topics (never enforced). A nudge at 1.5× guide: "Going deep — still inside bounded sources?" |
| Forecast from estimates | Forecast from your **actual pace** (rolling average h/topic once ≥ 3 topics are done in a subject) |
| Revision time from estimates | Revision time from **actual learning hours** |

When you add a subject, its budget has to come from the pool, so any over-commitment shows up the day you add it.

### 3.2 GS Core stream

| # | Subject | Topics | **Budget** | Guide/topic | Simulated first pass | Why here |
|---|---|---|---|---|---|---|
| 1 | **Polity & Governance** | 57 | **120 h** | ~2.1 h | → **15 Feb 2027** | Foundation for GS2 and Governance; mostly static |
| 2 | **Economy** | 37 | **110 h** | ~3.0 h | → **19 Apr 2027** | GS3 core; overlaps Budget & Economic Survey (Feb 2027) |
| 3 | **Geography** | 35 | **110 h** | ~3.1 h | → **3 Jul 2027** | GS1 core; base for Environment and agriculture |
| 4 | **Environment & Ecology** | 21 | **60 h** | ~2.9 h | → **14 Aug 2027** | GS3 + very high Prelims weight |
| 5 | **Modern History** | 22 | **65 h** | ~3.0 h | → **25 Sep 2027** | GS1 core |
| 6* | International Relations | ~12 | **40 h** | ~3.3 h | → **25 Oct 2027** | GS2 core; static spine + CA |
| 7* | Ancient + Medieval + Art & Culture | ~30 | **90 h** | ~3.0 h | → **3 Jan 2028** | Fact-heavy and Prelims-dominant, so learned closest to Prelims. Art & Culture also covers GS1 |
| 8* | Science & Technology | ~15 | **40 h** | ~2.7 h | → **31 Jan 2028** | Mostly current; freshest is best for Prelims; GS3 |

### 3.3 Stream 2

| # | Subject | Topics | **Budget** | Guide/topic | Simulated first pass | Why |
|---|---|---|---|---|---|---|
| 1 | **Sociology Paper I** | 18 | **150 h** | ~8.3 h | → **9 Jun 2027** | Thinkers, theory and methods are the vocabulary for Paper II |
| 2 | **Sociology Paper II** | 21 | **120 h** | ~5.7 h | → **28 Sep 2027** | Applies P1 to India; each topic links to a P1 thinker in R15 |
| 3* | Indian Society + Social Justice | ~12 | **35 h** | ~2.9 h | → **31 Oct 2027** | Rides on Sociology P2, so it goes fast |
| 4* | Ethics (GS4) | ~16 | **60 h** | ~3.8 h | → **31 Dec 2027** | Inside the Mains-ready gate; case studies start right away |
| 5* | Internal Security + Disaster Mgmt | ~10 | **30 h** | ~3.0 h | → **29 Jan 2028** | Small GS3 share |
| 6* | World + Post-Independence History | ~10 | **35 h** | ~3.5 h | → **4 Mar 2028** | Small GS1 share |

| | Hours |
|---|---|
| **Total learning budget** | **1,065 h** |
| CSAT reserve (depends on the diagnostic) | up to 60 h |
| Contingency (free learning-lane capacity before the lock) | ~80–140 h |

Within a subject, follow the micro-partition layer order. Existing prerequisites still block starts. Budgets for subjects marked * are placeholders until you add them; the tracker re-divides them then.

### 3.4 Lanes that are not subjects

**Current affairs** (45 m weekdays + 1 h Saturday, **once open**):
- **Gate (revised Dec 2026):** no current-affairs time until Polity and Economy are both learned, or 1 Jul 2027 at the latest. Without that base, news can't be placed or retained, and the Prelims 2028 window is mainly the 12–15 months before the exam. The freed time (~45 min weekdays, 1 h Saturday) goes to learning.
- **Catch-up:** after opening, Saturday's slot is 2 h (learning 3 h) until the skipped months are covered from the Indian Express UPSC Essentials monthly magazine.
- Daily source: Indian Express UPSC Key, mapped to the syllabus.
- Each CA note is **tagged to a topic** and appears at that topic's next R15/maintenance. It goes onto the **back (Mains) side** of the sheet as an example, data point, judgment or report.
- Budget and Economic Survey are covered in Feb 2027 and Feb 2028.
- CA stays live until Mains (Aug 2028) and then the Interview.

**CSAT:** take a full diagnostic in setup week.
- ≥ 60%: one paper a fortnight from Oct 2027.
- 40–60%: 2 h/week from Jun 2027.
- < 40%: 3–4 h/week from Feb 2027.
- Either way: 2 timed papers a week in the lock month.

**Language papers (Mains, qualifying):** 2 practice papers in P2 (to check you're safely above 25%), then ~15–20 h in P5. Exempt only if you're from the states UPSC exempts; confirm in the notification.

---

## 4. The topic lifecycle (integrated Prelims + Mains)

`L` = your **actual** learning hours for the topic. Stage time scales with it.

> **Revised Dec 2026 — practice instead of ratings:** revisions record what you practised: prelims questions (attempted / correct / wrong → accuracy and UPSC net score) and/or Mains answers (question, marks, your analysis). A recency-weighted grip per topic sets the next gap and gives advice; practice can also be logged any time. The rubric, self-ratings and the notes-coverage count are retired. Details: USER_GUIDE §8.

> **Revised Dec 2026 for OneNote notes:** notes are written in your own format under headings (not Q&A pairs) after self-questioning while reading and a 10-minute blurt; headings are the recall cues. Finish needs only the notes; the Mains part grows at R1 (Mains PYQs + PYQ coverage check), R7 (first answer + a six-item **Mains check** that marks the topic Mains-ready) and R15 (current affairs). A second reset on a topic triggers a targeted re-read. Details: USER_GUIDE §7–8.

### 4.1 The 2-sided topic sheet

| Front: Prelims Q&A | Back: Mains framework |
|---|---|
| Questions on the left, crisp answers on the right: articles, facts, definitions, distinctions, traps | Mapped Mains PYQ(s) · 4–6 **dimensions** (constitutional / economic / social / ethical / environmental / governance) · 2–3 **examples, data points, judgments, committee reports** · a "way forward" line · a simple diagram if useful |

### 4.2 Stages

| Stage | When | What you do | Time | Score |
|---|---|---|---|---|
| **L0 Learn** | Day 0 | Read one bounded unit, asking "why / how / so what for governance?" → close the book → **blurt 10 min** → mark gaps → build **both sides** of the sheet | `L` | **Blurt %** |
| **R1** | D+1 | Cover answers and recall the front; 5–10 Prelims PYQs; **read the topic's Mains PYQs and note what each directive asks** (discuss / critically examine / analyse) | 12% of L (20–45 m) | Recall % |
| **R3** | D+3 | Only the items missed in R1 | 5% (10–20 m) | Recall % |
| **R7** | D+7 (Saturday) | **Timed Mains answer (mandatory for every Mains-relevant topic)**: 150 words in 7 min or 250 words in 11 min, from the back of the sheet without looking, then self-review against a 5-point rubric. Prelims-only topics: 15 mixed MCQs | 10% (20–35 m) | Rubric score / MCQ % |
| **R15** | D+15 | Explain it aloud in 2 min (Feynman); **upgrade the back side** with one new CA example. Sociology: link a P2 topic to a P1 thinker | 5% (10–20 m) | Fluent / stuck |
| **R30** | D+30 | Cold recall of the front + **a second timed answer** on a different PYQ for Mains-heavy topics | 7–10% (15–35 m) | Recall % + rubric |
| **M1, M2 …** | ~D+60, D+120, then about every 90 days | **Alternate**: Prelims recall/MCQs one time, a timed answer the next. A Sunday test covering the topic counts | 5% (10–20 m) | Recall % / rubric |

Answer self-review rubric (each 0–2, total 10): addresses the directive · structure (intro–body–conclusion) · dimensions covered · evidence (examples/data/judgments) · within word and time limit.

The old 11 stages fold in as follows:

| Old stage | Now lives in |
|---|---|
| MN | The 2-sided sheet |
| PYQ | R1 |
| ERA / MCQA | Error log → repair items |
| MCQ / MAINS | R7, R30, maintenance, Sunday |
| MVA | R15 back-side upgrade |

### 4.3 The writing track (beyond the topic answers)

**Sunday 3-hour slot:**

| Period | Rotation |
|---|---|
| P1 (Dec 2026 – Jun 2027) | Every week: 1.5 h Prelims MCQs (current subject + maintenance-due topics) + 1.5 h answers (3–4 timed, this week's topics) |
| P2 (Jul – Dec 2027), 4-week cycle | W1 Prelims sectional (2 h) + 1 h answers · W2 **full GS Mains paper** (3 h, 20 Qs, rotating GS1→GS2→GS3→GS4) · W3 **Essay** (1.5 h) + 1.5 h Sociology answers · W4 **full Sociology paper** or GS sectional (alternating) |
| P3 (Jan – Apr 2028) | Full Prelims mocks + CSAT; 1 h answers/week until end Feb |
| P5 (Mains sprint) | See §8.1 |

**Ethics:** one case study per week (in R7) from the first Ethics topic.

**Evaluation:** self-rubric always; ≥ 1 answer/week externally reviewed (test series, mentor or peer) from Jul 2027. External marks are recorded in the existing assessment feature.

**Expected volume by the Mains-ready gate** (estimate): ~250 per-topic R7 answers + ~100 R30 answers + ~150 Sunday answers + ~6 full GS papers + ~6 essays + ~3 Sociology papers. That's roughly **600+ timed answers** before December 2027. The tracker counts answers per paper (GS1–4, Optional P1/P2, Essay), so any neglected paper shows up.

### 4.4 How many times each topic is retrieved before Prelims

| Learned in | Retrievals before lock | + lock-month sweeps | **Total** |
|---|---|---|---|
| Dec 2026 – Mar 2027 | ~10 | 2 | **~12** |
| Apr – Jun 2027 | ~9 | 2 | **~11** |
| Jul – Sep 2027 | ~8 | 2 | **~10** |
| Oct – Dec 2027 | ~7 | 2 | **~9** |
| Jan – Mar 2028 | ~5–6 | 2 | **~7–8** |

About half of the retrievals of Mains-relevant topics are timed answers, so writing practice and memory upkeep happen in the same minutes.

---

## 5. Adaptive rules (how the tracker decides *when*)

### 5.1 Score → next gap

Score source, in order of preference: measured recall % → MCQ accuracy → answer rubric → self-rating (fallback only).

| Score | Effect on next gap |
|---|---|
| ≥ 85% (rubric ≥ 8) | × 1.5 (maintenance gap capped at 120 days) |
| 70–84% (rubric 6–7) | × 1.0 |
| 50–69% (rubric 4–5) | × 0.6, topic turns amber |
| < 50% (rubric ≤ 3) | **Reset**: 3 days, then 7, then rejoin the ladder; a repair item is created |

R1→R3→R7 are never stretched beyond × 1.5.

### 5.2 Overdue triage

| Overdue by | Rule |
|---|---|
| ≤ 3 days | Do it normally |
| 4–14 days | Do it; the next gap is **not** extended |
| > 14 days | It becomes a **re-entry** retrieval, scored fresh |

Catch-up order: R1 > R3 > R7 > repairs > R15 > R30 > maintenance (oldest first).

### 5.3 Backlog guard (enforced)

If a stream's overdue revision exceeds the next 7 days of Lane 2 + buffer, or any R-stage is more than 7 days overdue:
- New learning in that stream pauses.
- Its Lane 1 hours clear the backlog ("Recovery mode").
- Learning resumes automatically once the backlog clears.

Expected: ~2 h/week on average.

### 5.4 Error log → repair loop

Every wrong MCQ and every weak answer gets logged as **Concept gap / Memory lapse / Misreading trap / Structure gap** (structure gaps come from answers). Each one creates a repair item:
- Due +2 days, 10–15 minutes.
- Fix the sheet.
- Retest at the next retrieval.

Only that topic's ladder resets.

### 5.5 Missed days, parking, one topic per stream

- Declared **Off** days reflow without any red marks.
- Missed learning is absorbed by Sunday spillover first; after that the projected date moves on the roadmap.
- A second active topic in the same stream is blocked. Parking a topic needs a reason, and parked topics are listed on the dashboard.

---

## 6. What the tracker shows

**Per topic:**
- Status, actual hours vs guide, blurt %
- Sheet front ✓ / back ✓
- Stage history (date, minutes, score)
- Last retrieval, next due
- **Health** 🟢🟡🔴
- Open repairs, CA links, Prelims PYQs done, **answers written**

**Per subject:**
- % green topics
- Staleness heatmap
- **Budget burn** (hours used vs topics done)
- Target vs projected window

**Dashboard:**
- Today's plan by lane
- Phase and next gate (e.g. "Mains-ready gate: on track, 12 days slack")
- Answers written per paper
- Mock score trends (Prelims GS vs expected cutoff band, CSAT safety margin, Mains paper marks)
- Upcoming admin milestones (§1.2)

---

## 7. The lock month (27 Apr → 27 May 2028)

- **No new books, PDFs or topics.** The error log is the only "new" material.
- **Weekdays:** front-of-sheet sweeps by subject rotation.
  - Sweep 1: 27 Apr → 10 May, all subjects.
  - Sweep 2: 11 → 22 May, weak topics first.
  - 23 → 27 May: error log + CA only.
- **CSAT:** 2 timed papers a week.
- **Weekends:** full GS mock at 9:30 + CSAT at 2:30, then post-mortem. About 9 + 9 in the month.
- Sleep and wake time matched to exam day.

---

## 8. After Prelims

### 8.1 Mains sprint (29 May → Mains, ~12 weeks)

No new learning. The back sides of the sheets are the revision base.

| Week block | Focus |
|---|---|
| Weeks 1–2 | Back-side sweep of all GS + Sociology sheets; CA Jun 2027 – May 2028 value addition; DAF-I preparation |
| Weeks 3–10 | Daily: 1 GS paper section (10 Qs, 1.5 h) + 4 Sociology answers. Weekly: **one full mock Mains day** (2 papers back-to-back), 1 essay, 5 Ethics case studies. Language papers: 2 practice papers |
| Weeks 11–12 | Two full **5-day Mains simulations** in the real paper order, then light revision and rest before the exam |

If you can take leave in this window, the tracker scales the template. It works without leave too, because nothing new has to be learned.

### 8.2 Interview (Mains → Interview)

| Window | Focus |
|---|---|
| 2 weeks after Mains | Rest. Keep CA ticking (15 m/day) |
| Until Mains result | Light: CA, a **DAF bank** (questions on your name, home state/district, education, job, hobbies, Sociology), opinions on major issues |
| Mains result → Interview | DAF-II; 4–6 mock interviews; daily R15-style 2-minute verbal answers; CA up to the interview date |

### 8.3 Carry-forward

Every topic's retrieval history, sheets and error log stay in the tracker. Whatever happens at any stage, nothing is ever started from zero.

---

## 9. Capacity verdict

> **3 January 2027 start:** the figures below were worked out for the original 7 December start (~2,590 gross hours). The later start leaves about 2,420. From the start, Wednesday and Friday also carry 3 extra GS Core hours each, and every day a 20-minute practice slot. Learning is now projected to finish around 8 Jan 2028 and the Mains-ready gate around 20 Nov 2027.

Where the ~2,590 gross hours went before the lock:

| Use | Hours | Share |
|---|---|---|
| First-pass learning (whole syllabus, both exams) | ~1,065 | 41% |
| Revision: lifecycle retrievals (incl. per-topic answers) + maintenance | ~640 | 25% |
| Current affairs | ~345 | 13% |
| Sunday tests, full papers, essays, error log | ~290 | 11% |
| Spillover, reset weeks, contingency | ~250 | 10% |

| Scenario | Outcome |
|---|---|
| **Recommended (§2–§3), on budget** | ✅ Mains-ready core done **19 Dec 2027**; all learning done **14 Mar 2028**; 2 weeks of slack before the cutoff |
| Every subject 15% over budget | ❌ Mains-ready slips to late Jan 2028; Ancient/Medieval, S&T and World History spill into the lock (~40 h) |

So:
1. **Staying within ~10% of each budget is what makes the hours enough.** Budget burn is visible from day one.
2. **Your real pace is known after ~10 Polity topics (mid-Jan 2027).** If you're over, act then: tighten sources, rebalance budgets, or add an hour on weekends.
3. **Protect the contingency.** It also funds CSAT if the diagnostic says so.

---

## 10. Implementation phases

| Phase | Deliverable | Done when |
|---|---|---|
| **0. Secure & clean** | Credentials out of source (env var + salted hash); remove ~3,750 commented legacy lines in `app.py`; reset the 2 test-click topics | No secret in repo; tests pass |
| **1. Calendar, streams & lanes** | Hours 4/8/8; provisional exam dates and derived lock/cutoff; **GS Core / Stream 2** with day-of-week assignment and the Feb 2027 50 : 50 switch; lanes incl. buffer; **one active topic per stream enforced**; **backlog guard enforced**; reset weeks; Off days | Second same-stream start refused; guard pauses learning in tests |
| **2. Integrated lifecycle engine** | L0/R1/R3/R7/R15/R30 + alternating maintenance; sheet front/back checkboxes; durations from actual L; score capture (recall %, MCQ %, rubric); §5.1 gaps; §5.2 triage; repairs in Lane 2; migration from the 11-stage model | A simulated topic follows §4.2; rubric ≤ 3 resets |
| **3. Budgets, roadmap & gates** | Per-topic estimates removed; subject budgets (sum checked against pool); guides; queues per §3.2–3.3; projection from real pace; **phase gates incl. Mains-ready**; dashboard slack | Pace changes move dates; gate risk flagged |
| **4. Retention & writing visibility** | Health, staleness heatmap, Sunday rotation builder (§4.3), **answer counter per paper**, error log → repair → retest, CA tagged to topics | Every topic has a next-due date; answer counts per paper visible |
| **5. Exam-mode templates** | Lock month (§7), Mains sprint (§8.1), Interview (§8.2) templates; mock tracker (Prelims, CSAT, Mains papers); admin milestone reminders (§1.2) | Each phase generates its own day plans |
| **6. Syllabus completion** | Subjects marked * as you add them; CSAT, Essay, language papers; DAF bank | Re-run the simulation with real topic lists |

**Implementation status (Dec 2026):** phases 0–5 are built: `engine.py` holds every rule in this
document, `app.py` serves it, and `test_engine.py` / `test_app.py` / `test_persistence.py` cover it.
Phase 6 waits for the remaining subjects' topic lists (added in the app under Subjects → Add subject).

Small verified bugs in the old code (all removed with the rebuild):
- `static/js/app.js:1474`: calendar asks for confidence on every stage.
- `app.py:6451`: batch notification shows "/3" for a 2-round batch.
- `app.py:7016`: server-local time instead of IST.
- `app.py:5897`: hardcoded R3/R4/R5 windows.
- `static/js/planner.js:229`: milestone UI written but never mounted.

---

## 11. Open decisions

1. Weekend hours confirmed as **8 h Sat + 8 h Sun**?
2. Subject budgets (§3.2–3.3) accepted as the starting point?
3. Should Security/DM and World/Post-Independence History also be inside the December gate (needs ~+1 h/week from Jun 2027)?
4. Your **Paper A language** for Mains.
5. Repository visibility: make private (recommended).
6. CSAT diagnostic result.
