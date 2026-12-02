# UPSC 2028 Tracker — User Guide

The tracker runs the plan in [docs/STRATEGY_2028.md](docs/STRATEGY_2028.md). You study; the tracker
decides **what to revise, when, for how long, and how many times**, and tells you every week whether
your real pace meets the targets.

## 1. Run it

### Login (required)

Credentials are read from environment variables. They are never stored in the code.

| Variable | Value |
| --- | --- |
| `TRACKER_USERNAME` | your username |
| `TRACKER_PASSWORD` | your password (hashed in memory at startup) — or use `TRACKER_PASSWORD_HASH` |
| `FLASK_SECRET_KEY` | optional; any long random string (keeps you logged in across restarts) |
| `GITHUB_TOKEN`, `GITHUB_REPO`, `GITHUB_BRANCH` | optional; syncs your data to GitHub so it survives Render redeploys (branch defaults to `data`) |

**On Render:** open the service → Environment → add `TRACKER_USERNAME` and `TRACKER_PASSWORD`
(and keep your existing `GITHUB_*` variables) → redeploy. Until these are set, the login page says
login is not configured.

**On your computer (PowerShell):**

```powershell
$env:TRACKER_USERNAME = "your-name"; $env:TRACKER_PASSWORD = "your-password"
& .\.venv\Scripts\python.exe app.py
```

Then open http://127.0.0.1:5000. Run only one tracker against the same data file.

### Your data

- On first start the old data is migrated automatically (version 3 → 4). Nothing you studied is lost.
- **Settings → Download backup** saves everything as JSON. Do it weekly.
- **Settings → Fresh start** clears progress but keeps subjects, topics, budgets and settings.

## 2. First day

1. **Settings → Exam dates.** Enter your Prelims and Mains dates. Keep "provisional" ticked until UPSC
   publishes its calendar. The Hard Lock (no new learning, 31 days before Prelims) and the learning
   cutoff (30 days before the lock) follow automatically.
2. **Settings → Study hours.** Weekdays 4 h; Saturday and Sunday 8 h each.
3. **Subjects.** Check the order of each stream (↑ Earlier / ↓ Later) and each subject's budget.
4. Take one full **CSAT diagnostic** paper and record it in **Tests & Errors**.

## 3. Every day

Open **Today**. Work top to bottom:

| Lane | What to do |
| --- | --- |
| **Revision** | Do every retrieval listed. Press **Do it**, follow the steps, then record the score. |
| **Learning** | Today's stream (GS Core on Mon/Tue/Thu/Sat, Stream 2 on Wed/Fri/Sun). Press **Start** — the stopwatch runs even if you close the page. |
| **Current affairs** | One newspaper. Save useful notes in **Current Affairs**, tagged to topics. |
| **Sunday** | The test shown, then the error log (every mistake becomes a 15-minute repair), then the spillover buffer — free time if your week was clean. |

If something doesn't fit today, it waits for the next free slot (usually Saturday's 3-hour revision
block). It never turns into a wall of red. Sick or festival day? **Mark today off** — the plan reflows.

## 4. Learning a topic

1. **Start** the topic. Only one topic per stream can be active; **Park** one (with a reason) if you must switch.
2. Read one bounded unit, asking *why / how / so what for governance?*
3. Close the book and **blurt for 10 minutes** on a blank sheet. Reopen and mark what you missed.
4. Build the **2-sided sheet**:
   - **Front (Prelims):** questions on the left, crisp answers on the right — articles, facts, distinctions, traps.
   - **Back (Mains):** the topic's Mains PYQs, 4–6 dimensions, 2–3 examples / data / judgments, a way forward.
5. **Finish.** Enter your blurt % and tick both sides of the sheet. R1 is due tomorrow.

Stay near the topic **guide** (subject budget ÷ topics). The tracker nudges you at 1.5× the guide.

## 5. Revising: what the scores do

| Stage | When | What you do |
| --- | --- | --- |
| R1 | Day 1 | Recall the front; 5–10 Prelims PYQs; read the Mains PYQs |
| R3 | Day 3 | Only what you missed in R1 |
| R7 | Day 7 | One **timed Mains answer** from the back of the sheet (or 15 MCQs for Prelims-only topics) |
| R15 | Day 15 | Explain it aloud in 2 minutes; add a current-affairs example |
| R30 | Day 30 | Cold recall + a second timed answer |
| M1, M2 … | ~Day 60, Day 120, then every ~90 days | Alternate recall and timed answers until Prelims |

How to score:

- **Items / MCQs:** questions on the sheet answered correctly without peeking, out of the total.
- **Answer rubric:** 0–2 each for directive, structure, dimensions, evidence, word/time limit.
- **Self-rating:** only when you can't measure.

| Score | Next gap |
| --- | --- |
| 85% or more (rubric 8+) | 1.5× longer |
| 70–84% (rubric 6–7) | normal |
| 50–69% (rubric 4–5) | 0.6× shorter |
| below 50% (rubric 3 or less) | reset: recovery in 3 days, then 7, then retry — and a repair task is created |

More than 3 days late: the gap is not extended. More than 14 days late: you need 70% or it resets.
Off days never count as late. **Undo last retrieval** (in the topic) fixes a mistaken entry.

## 6. Protection rules

- **Backlog guard.** If a stream's revision is badly overdue, its new learning pauses and that time clears
  the backlog first ("Recovery mode"). It resumes on its own.
- **Reset week** every 10th week: weekdays drop to revision + current affairs.
- **Learning cutoff → Hard Lock → Prelims.** No new topics after the lock; the lock month is sheet sweeps and
  mocks at exam timings (9:30 GS, 2:30 CSAT).
- After Prelims there is **no new learning** — the Mains sprint is answer writing from the back of the sheets.

## 7. Weekly check (Sunday, 5 minutes)

1. **Roadmap:** are both gates green? Any subject late? Is budget burn under ~110%?
2. **Dashboard → Memory health:** fix red topics first.
3. **Tests & Errors:** clear open repairs.
4. **Settings → Download backup.**

After about 10 Polity topics (mid-January 2027) the forecast uses your real pace. If Polity runs more than
10% over budget, act then: tighten sources, rebalance budgets, or add an hour on weekends.

## 8. Adding subjects

**Subjects → Add subject:** name, stream, budget (hours), Mains paper, target date, whether it belongs to
the Mains-ready gate, bounded sources, and the topic list (one per line, in study order). Planned order
from the strategy:

- **GS Core**, after Modern History: IR → Ancient + Medieval + Art & Culture → Science & Technology.
- **Stream 2**, after Sociology II: Indian Society + Social Justice → Ethics → Internal Security + Disaster
  Management → World + Post-Independence History.

The Roadmap's capacity card shows immediately whether the new budgets still fit before the cutoff.

## 9. Screens

| Screen | Use |
| --- | --- |
| Dashboard | Phase, countdowns, active topics, gates, pace vs target, memory health, answers per paper |
| Today | The day's plan by lane, timers, scoring |
| Subjects | Streams, budgets, topic status, health and next retrieval; topic details |
| Roadmap | Phase timeline, gates, projections, capacity, writing targets, milestones |
| Calendar | Planned days ahead, actual days behind; mark off days |
| Tests & Errors | Record tests and mistakes, open repairs, answers per paper |
| Current Affairs | Notes tagged to topics |
| Settings | Hours, exam dates, plan structure, notifications, theme, backups |
| HTML Pages | Your uploaded micro-partition pages |

Keys 1–9 switch screens; Esc closes a dialog.
