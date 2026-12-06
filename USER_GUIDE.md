# UPSC 2028 Tracker — Complete Guide

This is the full manual for the tracker. It explains **what to do every day, every week and in every phase**, how each screen works, and why. The reasoning behind the plan is in the **Strategy** tab (`docs/STRATEGY_2028.md`).

> **In one sentence:** you study and record honestly; the tracker decides what to revise, when, for how long and how many times, and tells you every week whether your real pace still meets the targets.

---

## 1. What the tracker does for you

| Question | Where the answer is |
| --- | --- |
| What do I do today, and in what order? | **Today** |
| Which topic do I learn next in each stream? | **Today**, **Dashboard** |
| When do I revise each topic, and how? | **Today** (due work), topic details (full history) |
| Am I on track for the Mains-ready gate and the learning cutoff? | **Dashboard**, **Roadmap** |
| Is my memory of each topic healthy? | **Dashboard → Memory health**, **Subjects** (coloured dots) |
| Am I writing enough answers in every paper? | **Dashboard → Answers written**, **Roadmap → writing targets** |
| What must I fix from my mistakes? | **Tests & Errors → Open repairs**, and repairs on **Today** |

Three things the tracker deliberately does **not** do:

- It never marks a topic learned or a revision done by itself. Only you do, after the work.
- It never asks you to guess how long a topic will take. Subjects have **budgets**, and the forecast uses your **real pace**.
- It never lets overdue work pile up into a red wall. Late work is triaged and moved to the next free slot.

---

## 2. Setting it up

### 2.1 Login

Your username and password are **not stored in the code**. The server reads them from environment variables:

| Variable | What to put |
| --- | --- |
| `TRACKER_USERNAME` | your username |
| `TRACKER_PASSWORD` | your password (or `TRACKER_PASSWORD_HASH` with a werkzeug hash instead) |
| `FLASK_SECRET_KEY` | optional — any long random text; keeps you logged in across restarts |
| `GITHUB_TOKEN`, `GITHUB_REPO`, `GITHUB_BRANCH` | optional — saves your data to GitHub so it survives Render redeploys (branch defaults to `data`) |

There are **no built-in credentials**. You choose your username and password and store them privately on the server; you then log in with exactly what you typed there.

**On Render (the live website):**

1. Go to render.com → open your tracker service → **Environment**.
2. Click **Add Environment Variable** and add each of these:

| Key | Value |
| --- | --- |
| `TRACKER_USERNAME` | your username (your old one is fine) |
| `TRACKER_PASSWORD` | a **new** password — the old one is visible in the repository's history |
| `FLASK_SECRET_KEY` | optional: any long random text, so you stay logged in after redeploys |

3. Keep your existing `GITHUB_TOKEN`, `GITHUB_REPO` and `GITHUB_BRANCH` exactly as they are.
4. Click **Save Changes**. Render redeploys by itself.
5. Open the website and log in with the username and password from step 2.

Until steps 2–4 are done, the login page says *login is not configured* — nothing is broken and your data is untouched; add the variables and it works.

**To change your password later:** Render → Environment → edit `TRACKER_PASSWORD` → Save Changes. **Forgot it?** Look it up (or set a new one) in the same place — nobody else can see it.

**On your computer (Windows PowerShell):**

```powershell
$env:TRACKER_USERNAME = "your-name"
$env:TRACKER_PASSWORD = "your-password"
& .\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000. Run only one copy of the tracker against the same data file.

Five wrong passwords in five minutes lock the login for five minutes.

### 2.2 Use it on your phone like an app

Open the website in your phone's browser, then choose **Add to Home Screen** (Chrome: ⋮ menu; Safari: Share button). It opens full-screen with its own icon. On a narrow screen the menu becomes a strip of icons on the left.

### 2.3 Your data is safe

- The first time the new version starts, your old data is converted automatically. Nothing you studied is lost.
- With GitHub sync on, every change is copied to the `data` branch in the background. That covers everything you enter: topics, timers and study logs, retrievals, Mains score cards, tests and errors, current affairs and settings (it is one file, `data/tracker_data.json`). Review-paper links live on the same branch in `reviews/index.json`. A failed backup is retried automatically, and Today shows when it last succeeded. If the app starts and can't read the backup from GitHub, it shows a **Backup problem** note and refuses to save for a minute or so rather than overwrite your backup with an old copy.
- **Settings → Download backup** saves everything as one JSON file. Do it every Sunday.

---

## 3. The first day — checklist

1. **Settings → Exam dates.** Enter Prelims and Mains. Leave *Dates are provisional* ticked until UPSC publishes its 2028 calendar (~mid-2027). The tracker derives:
   - **Hard Lock** = Prelims − 31 days (your free month — no new learning).
   - **Learning cutoff** = Hard Lock − 30 days (last new topic learned).
2. **Settings → Study hours.** Weekdays **4**, Saturday/Sunday **8** each (36 h a week), with **1.5** of Sunday's hours reserved for your own plan.
3. **Settings → Paper A language.** Your Indian-language paper for Mains.
4. **Subjects.** Open each stream and check the order and each subject's **budget**. Polity first in GS Core, Sociology Paper I first in Stream 2.
5. **Tests & Errors.** Take one full **CSAT** paper under exam conditions and record it. Your score decides how much CSAT practice you need (see §11.3).
6. **Settings → Notifications** (optional). Install the free *ntfy* app, choose a private topic name, enter it, and press *Send test*.
7. **Settings → Download backup.**

---

## 4. The screens

| Screen | Use it for |
| --- | --- |
| **Dashboard** | The phase you are in, countdowns, your two active topics, both gates, pace per subject, memory health, answers per paper, upcoming milestones |
| **Today** | The day's work in blocks: revision, learning, current affairs, Sunday test. Start/pause timers, record scores |
| **Subjects** | Both streams, budgets, every topic's status, health dot and next revision; add or reorder subjects; open topic details |
| **Roadmap** | Phase timeline, gates, target vs projected date per subject, capacity check, writing targets, all milestones |
| **Calendar** | What is planned on future days and what you did on past days; mark days off |
| **PYQ Map** | Every UPSC question 2016–2026 tagged to your topics: a topic × year heatmap, each topic's weight, and a search box for the whole database |
| **Topic Links** | The eagle view of how topics connect: a subject × subject grid of links (click a cell for the topic pairs) and 162 themes that cut across subjects |
| **Mains Answers** | Your answer-writing streak, the score trend per paper, rubric scores by month, the latest score cards and your weakest topics; import an evaluation from the Mains evaluator |
| **Tests & Errors** | Record any test or mock, list mistakes (each becomes a repair), see answers per paper |
| **Current Affairs** | Notes tagged to topics — they come back at that topic's next revision |
| **Settings** | Hours, exam dates, plan structure, notifications, theme, backup/import |
| **HTML Pages** | Upload and open your micro-partition pages |
| **Cheat Sheets** | Static reference: Mains directive words in four shapes, the two directive traps, intro/body/conclusion types, the GS4 case-study skeleton, and every Prelims MCQ format with how to attack it |
| **Guide** | This manual and the strategy |

Keyboard: keys **1–9** switch screens, **Esc** closes a dialog.

---

## 5. Your week

**Until current affairs opens** (when Polity and Economy are both learned, or 1 Jul 2027 at the latest):

| Day | Learning | Revision | Tests |
| --- | --- | --- | --- |
| Mon · Tue · Thu | 3 h 30 **GS Core** | 30 min | — |
| Wed · Fri | 3 h 30 **Stream 2** | 30 min | — |
| Sat | 5 h **GS Core** | 3 h revision batch | — |
| Sun | 2 h **Stream 2** | — | 3 h **review paper** · 1 h error log · 30 min spillover · **1 h 30 reserved block** |

**After current affairs opens:**

| Day | Learning | Revision | Tests & current affairs |
| --- | --- | --- | --- |
| Mon · Tue · Thu | 2 h 45 **GS Core** | 30 min | 45 min UPSC Key |
| Wed · Fri | 2 h 45 **Stream 2** | 30 min | 45 min UPSC Key |
| Sat | 4 h **GS Core** (alternates with Stream 2 from Sep 2027) | 3 h revision batch | 1 h consolidation — **2 h monthly-magazine catch-up** (3 h learning) until the skipped months are done |
| Sun | 2 h **Stream 2** | — | 3 h **review paper** · 1 h error log · 30 min spillover · **1 h 30 reserved block** |

- **Revision first** every day — retrieval works best when you are fresh.
- **GS Core** = Polity → Economy → Geography → Environment → Modern History → IR → Ancient/Medieval/Art & Culture → S&T.
- **Stream 2** = Sociology I → Sociology II → Society/Social Justice → Ethics → Security/Disaster Management → World/Post-Independence History.
- Both streams prepare **Prelims and Mains together**. The two streams exist so you switch subjects across days (better memory) and so Sociology runs alongside GS.
- **Sunday reserved block (1 h 30):** after the review paper, for checking it against the answer key and fixing your OneNote pages (about 45 min each); what's left is your own time. The tracker never schedules learning or revision into it; it shows as **Reserved block** on Today and **◇ Reserved 1h 30m** on the Calendar. It comes out of the spillover buffer, so Sunday keeps its 2 h of Stream 2 learning and Sociology stays on track. Change it in **Settings → Study hours → Sunday reserved hours** (0 = no reserved block). A 5 h block cost Sociology about 3–7 weeks.
- **Revisions due on a Sunday** go into the 30-minute spillover first; anything left waits for Monday's revision block.
- **Review weekends:** the month's last Saturday gives **3 h** (4 h in Mar, Jun, Sep and Dec) to the monthly or quarterly review's Prelims paper: a 2 h paper plus time to check it, taken from learning first. Saturday's revision block stays. There is no monthly or quarterly review in the first **6 weeks** (so not on 26–27 Dec 2026); those weekends keep the normal weekly paper. See §10.3.
- **Reset week:** every 10th week, weekdays drop to 75 min of light work (revision, plus UPSC Key once current affairs is open). Weekends stay normal. It shows as `reset` on Today and the Calendar.

A weekday example if you work or attend college:

| Time | Block |
| --- | --- |
| 6:15 – 6:45 | Revision (whatever Today lists) |
| 6:45 – 7:30 | UPSC Key → paste useful links onto topics (once current affairs is open; until then this is learning time) |
| 7:00 – 9:45 pm | Learning (one sitting, phone away) |

---

## 6. Every day, step by step

1. Open **Today**.
2. **Revision block:** for each item press **Do it** — a timer starts — follow the steps shown (open your note), then come back and record what you practised: prelims questions (attempted / correct / wrong) and/or a Mains answer (question, marks, your analysis) (§8). The minutes are filled in from the timer; type them only if you did the revision before pressing Do it. You can close the window meanwhile; the timer keeps running (and restarts if left running for over 3 hours). **Pause** it for a break — in the revision window or right on the Today item, which shows the live clock — and **Resume** when you're back; **Reset** starts it again from 0:00. A paused timer is kept, even if you close the app. Saving stops the timer and records the minutes. The timer lives on the device you started it on, so finish there.
3. **Learning block:** press **Start** on today's stream topic (or **Resume**). The stopwatch keeps running even if you close the browser. Press **Pause** when you stop. When the topic is complete, press **Finish** (§7).
4. **Current affairs** (once open): read the UPSC Key; paste useful links onto their topics (§12).
5. **Repairs** (if listed): fix the gap in your notes, then press **Done**.
6. If something is under **Waiting for a free slot**, it simply didn't fit today. It moves to the next free slot (usually Saturday's 3-hour block). Do one now if you have time.
7. Ill, travelling, festival? Press **Mark today off**. Nothing is scheduled and nothing counts as late.

---

## 7. Learning a topic

### 7.1 Before you start

- Only **one active topic per stream**. If you must switch, **Park** the current one with a reason (it appears on the Dashboard). Unpark it later with **Start**.
- Look at the topic's **guide** — the subject budget divided by its topics (e.g. Polity 120 h ÷ 57 ≈ 2 h). It is not a deadline; it tells you how deep to go. At 1.5× the guide the tracker asks *still inside bounded sources?*
- Use only the subject's bounded sources (Subjects → open the subject): **foundation** (NCERT), **spine** (one standard book) and **depth** (only to resolve a specific gap).

### 7.2 The learning session

Today shows these steps on the learning item.

**Subject kick-off (only for the first topic of a subject):**

- Read the last 10 years of that subject's PYQs — 60–90 minutes, no solving, just notice how questions are built.
- Skim the NCERT (foundation) chapters fast for the skeleton. No notes yet.
- Subject extras: Polity — start the classification matrices (constitutional vs statutory bodies, appointment and removal); Sociology I — the thinker matrix (Marx, Weber, Durkheim, Parsons, Merton, Mead: concepts · method · critique · one Indian application); Environment — protected areas × state × species, conventions × year × body; Geography — keep the atlas open.

**Every topic:**

1. **Start** the topic.
2. **Read the topic's PYQs first** (2–3 minutes) so you know what UPSC asks about it.
3. **Read the topic** in your spine book, **questioning yourself as you go**: *why is this so? how does it work? so what for governance?* These questions are in your head — they are how you understand, not something you write down. **Don't write in OneNote while reading**; at most a rough page of keywords and page numbers.
4. **Close the book and blurt for 10 minutes**: write everything you remember on a blank page.
5. **Reopen the book** and see what you missed. Your **blurt %** is roughly the share of the key points you got (6 of 10 = 60).
6. **Write your OneNote page** for the topic — in your own words, in your own format, **under clear headings**, filling the gaps the blurt showed. Keep it revisable in about 15–20 minutes.
7. **Finish.** Enter the blurt %, tick *notes written*, and add any hours studied without the stopwatch. **R1 is due tomorrow.**

**Your OneNote page:** one page per topic, a section per subject. The **headings are your recall prompts**: in OneNote desktop, **Alt+Shift+1** collapses the page to its headings — you recall what is under each one, then expand to check. Link the page to its topic (topic → *OneNote page link*; in OneNote right-click the page → *Copy link to page*), and every revision item gets an **Open note** button.

**The Mains part of your notes grows over the revisions**, not on day 0: at R1 you read the Mains PYQs, at R7 you write your first answer and do the **Mains check**, at R15 you add current affairs.

### 7.3 Stopwatch tips

- Starting another topic's timer automatically pauses and saves the running one.
- Time crossing midnight is split onto the right dates.
- Studied without the stopwatch? Topic → **Log hours**.
- Forgot to pause? Pausing after more than 5 hours shows a warning. Open the topic → **Learning log** → delete the wrong entry, then **Log hours** with the real time.

---

## 8. Revising

### 8.1 The stages

| Stage | When | What exactly to do | What you record |
| --- | --- | --- | --- |
| **R1** | Day 1 | Collapse your OneNote page to its headings and recall what's under each; expand and check. Solve the topic's PYQs (5–10 Prelims; read the Mains ones and note each directive — *discuss, critically examine, analyse*). Anything a PYQ asked that your notes don't have — add it from the book | Prelims: attempted · correct · wrong |
| **R3** | Day 3 | Recall only the points you missed in R1 | Nothing needed (just Save) |
| **R7** | Day 7 | **Timed Mains answer** to a Mains PYQ, without looking — 150 words in 7 min or 250 in 11. Mark it and note what was missing. Then the **Mains check** (§8.3). Prelims-only topics: 15 mixed MCQs | Mains: question · marks / out of · your analysis |
| **R15** | Day 15 | Explain the topic aloud in 2 minutes as if teaching. Add one current-affairs example to your notes (from the topic's news links). Sociology II: link it to a Paper I thinker | Nothing needed |
| **R30** | Day 30 | Cold recall from the headings; 10 PYQs/MCQs. Mains topics: a second timed answer on a different PYQ (and the Mains check again if it wasn't complete) | Prelims and/or Mains |
| **M1, M2, …** | ~Day 60, Day 120, then about every 90 days | Alternating: recall + 10 PYQs/MCQs one time, a timed answer the next | Prelims or Mains |

The minutes are timed from when you press **Do it**. The plan's estimate comes from your **actual** learning time for that topic (a 2-hour Polity topic: R1 ≈ 20 min; an 8-hour Sociology topic: R1 ≈ 45 min).

### 8.2 Recording practice — prelims and Mains

There are no ratings. You record only what you actually practised:

- **Prelims questions (PYQs / MCQs):** how many you **attempted**, how many were **correct**, how many **wrong** (the rest count as left blank). The dialog shows your accuracy and your **UPSC net score**: +2 for each correct, −⅔ for each wrong, as a % of the maximum.
- **Mains answer:** paste the **question**, enter your **marks** and **out of** (10 for 150 words, 15 for 250), and write **your analysis** — what was good, what was missing. Realistic UPSC answers score about 30–50%.

**Log practice any time.** Weekend PYQs, a test section, an extra answer: open the topic (or press **+ Practice** on its row) → **Log practice**. It updates your grip and history but does not move the revision dates.

**Revision history** (in the topic details) shows each revision newest first: when it was due and done (early / on time / late), the minutes, what you logged (prelims correct/attempted with net score; Mains marks with the question and your analysis), the Mains check, and what it decided — e.g. *Strong — gap extended → next R3 on 5 Dec (3-day gap)*.

**Your grip on a topic** is built from these entries, with recent practice counting more (a set from six weeks ago counts about half as much as today's). Each topic shows:

| | Strong | Good | Shaky / developing | Weak |
| --- | --- | --- | --- | --- |
| **Prelims grip** (UPSC net score) | 70%+ | 50–69% | 35–49% | below 35% |
| **Mains** (recent marks) | 50%+ | 40–49% | 25–39% | below 25% |

…plus a trend of your last sets and answers, and **what to do next**:

- **Weak:** re-read this topic's section in the book and fix your notes before the next set (a task is added automatically).
- **Shaky:** go through every wrong question and add the trap or missing fact to your notes.
- **Good:** keep the schedule; do 10–15 new questions at the next revision.
- **Strong:** move to mixed or test-series questions that combine this topic with others.
- **Many wrong answers** (over 30% of those you answered): slow down and leave true guesses blank — wrong answers cost ⅓.
- **Many left blank** (over 30%): practise 50-50 elimination.
- **Volume:** the questions you're expected to have done grow with each revision — about 10 by R1, 20 by R7, 35 by R30, then +10 per long-term revision. The topic shows your count against that target.

Each subject shows its average prelims grip and Mains marks, and Mains answers are counted per paper on the Dashboard and Roadmap.

### 8.3 The Mains check — "have you made sure?"

On R7 (and later answer stages until it is complete), after writing your answer, the tracker asks you to confirm each of these:

1. I analysed this topic's Mains PYQs: what each one asks and its directive.
2. My notes cover the angles those PYQs need (constitutional, social, economic, ethical, governance…).
3. My notes have 2–3 examples, data points, judgments or reports to quote.
4. My notes have a way-forward / conclusion line.
5. I can frame an intro → body → conclusion answer from my notes without the book.
6. I added to my notes everything my answer needed and didn't have.

**All ticked → the topic is Mains-ready ✓** (shown on the topic, per subject, and on the Roadmap). Anything unticked becomes a short task listing exactly what is missing, and the check comes back at the topic's next answer.

**Redo it whenever you're ready.** Once you've fixed your notes, you don't have to wait for the next answer: press **Re-check** on the Mains task (Today, the topic's Repairs, or Tests & Errors), or **Do the Mains check** in the topic's Notes section. Your earlier ticks are kept, so you only tick what you've fixed. All ticked → Mains-ready ✓ and the task closes; otherwise the task updates to list only what's still missing.

### 8.4 How your results set the next revision

| Result at a revision | Next gap |
| --- | --- |
| Prelims net 70%+ or Mains 50%+ (strong) | **1.5× longer** |
| Prelims net 50–69% or Mains 40–49% (good) | normal |
| Prelims net 35–49% or Mains 25–39% (shaky) | **0.6× shorter**, topic turns amber |
| Prelims net below 35% or Mains below 25% (weak) | **Restart:** Recovery 1 in 3 days, Recovery 2 in 7 days, then the failed stage again — and a 15-minute fix-it task. **A second failure on the same topic** makes that task *re-read the topic's section in the book, then fix your notes* — the one time the book is re-read |
| Nothing recorded (e.g. R3, R15) | normal |

If you record both prelims and Mains at one revision, both count. Many wrong answers with an otherwise fine result add a task: review each wrong question and add the trap to your notes.

Lateness rules:

- More than **3 days late:** the gap is not extended, even with a high score.
- More than **14 days late:** a shaky or weak result restarts the topic.
- **Off days never count** as late.

### 8.5 Worked example

Polity · *Preamble of the Constitution*, learned Monday 7 Dec 2026:

| Done | Stage | What you logged | Result | Next |
| --- | --- | --- | --- | --- |
| 8 Dec | R1 | Prelims 10 attempted, 8 correct, 1 wrong → net 76.7% (strong) | gap 2 × 1.5 = 3 days | R3 on 11 Dec |
| 11 Dec | R3 | nothing (recalled the misses) | normal (4 days) | R7 on 15 Dec |
| 15 Dec | R7 | Mains 4.5 / 10 = 45% (good), analysis: "missed Kesavananda" | normal (8 days) | R15 on 23 Dec |
| 23 Dec | R15 | nothing (explained aloud) | normal (15 days) | R30 on 7 Jan |
| 7 Jan | R30 | Prelims 10 / 6 correct / 3 wrong → net 50% (good) · Mains 6 / 10 = 60% (strong) | normal (30 days) | M1 on 6 Feb |
| 6 Feb | M1 | Prelims 12 / 11 correct / 1 wrong → net 88.9% (strong) | extended (60 × 1.5 = 90 days) | M2 on 7 May |

Weekend of 19 Dec you also did 15 Preamble PYQs from a test book and logged them with **+ Practice** (11 correct, 3 wrong): your grip updates, the dates above don't move.

Had R7 scored 2 / 10 (20%, weak) on 15 Dec: Recovery 1 on 18 Dec, Recovery 2 on 25 Dec, R7 again on 1 Jan — plus a fix-it task due 17 Dec.

### 8.6 Mistakes in recording

Open the topic → **Undo last retrieval**. It also removes the time and any repair it created.

### 8.7 How many times each topic is revised before Prelims

| Learned in | Revisions before the lock | + lock-month sweeps | Total |
| --- | --- | --- | --- |
| Dec 2026 – Mar 2027 | ~10 | 2 | ~12 |
| Apr – Jun 2027 | ~9 | 2 | ~11 |
| Jul – Sep 2027 | ~8 | 2 | ~10 |
| Oct – Dec 2027 | ~7 | 2 | ~9 |
| Jan – Mar 2028 | ~5–6 | 2 | ~7–8 |

---

## 9. Health, repairs and recovery mode

**Health dots** (Subjects, Dashboard):

- 🟢 last score ≥ 75% and on time
- 🟡 last score 50–74%, or overdue
- 🔴 last score below 50%, more than 14 days overdue, or 3+ open repairs

**Repairs** are 15-minute fixes: correct your notes where the mistake came from (from the book if needed). They are created automatically by a failed revision or by mistakes you list after a test, and you can add one by hand (**+ Repair**). They appear in the revision block two days later. The topic is retested at its next revision.

**Recovery mode (backlog guard):** if a stream's revision is badly behind — more than one week's revision time overdue, or any R-stage more than 7 days late — new learning in that stream pauses and its learning time clears the backlog first. An orange banner explains it. It switches off by itself once the backlog is cleared. This is part of the plan, not a failure.

Catch-up order: R1 → R3 → R7 → repairs → R15 → R30 → maintenance (oldest first).

---

## 10. Sundays

### 10.1 The 3-hour test changes by phase

| Period | What the Sunday test is |
| --- | --- |
| Until Jun 2027 | 90 min Prelims MCQs (current subjects + the topics listed on Today) + 90 min of 3–4 timed answers on this week's topics |
| Jul – Dec 2027 (4-week cycle) | Week 1: Prelims sectional + 1 h answers · Week 2: **full GS Mains paper** (GS1 → GS2 → GS3 → GS4 in turn) · Week 3: **essay** + Sociology answers · Week 4: **full Sociology paper** or a GS sectional |
| Jan – Apr 2028 | Full Prelims mocks: monthly in January, fortnightly in February–March, weekly in April; sectionals on other Sundays; answers continue until end of February |

When maintenance revisions fall on a Sunday, the Today screen lists those topics under the test: include them.

### 10.2 The error log (1 hour)

Go through every wrong answer and record it in **Tests & Errors** as one of:

| Category | Meaning | Example |
| --- | --- | --- |
| **concept** | you didn't understand it | confused the Finance Commission with the GST Council |
| **memory** | you knew it once, forgot it | forgot which amendment added Article 21A |
| **misreading** | you misread the question | missed "not" in "Which of the following is NOT…" |
| **structure** | the answer was badly built | no introduction; one-dimensional body |

Sunday has a 1-hour error-log slot right after the test. Each becomes a repair due in two days. **Never re-read a whole chapter because of three mistakes** — fix the three.

### 10.3 Reviews: weekly, bi-weekly, monthly and quarterly papers

Your Sunday test is a **question paper built from what you actually did**. The **Reviews** page shows each review: which topics you touched, which stages you finished, your practice bands, weak topics, and the question plan.

| Review | When | Covers | Prelims | Mains | Time (sit · analyse · fix notes) |
| --- | --- | --- | --- | --- | --- |
| Weekly | most Sundays | the last 7 days | ~5 per topic (15–40) | 1 per learned topic, up to 4 | ~1 h–1 h 30 · 30–45 min · 45 min |
| Bi-weekly | every 2nd Sunday | the last 14 days | ~4 per topic (30–50) | up to 5 | ~2 h · 45 min · 1 h |
| Monthly | the month's last Saturday (Prelims) + Sunday (Mains), from 6 weeks after the start | the month, plus ~20% earlier topics | up to 100 | up to 10 | Sat ~3 h · Sun 3 h paper + reserved block |
| Quarterly | the last weekend of Mar, Jun, Sep, Dec, from 6 weeks after the start (first: Mar 2027) | everything learned, weak topics weighted | up to 100 (full mock) | up to 20 (full paper) | Sat ~4 h · Sun 3 h paper + reserved block |

- **How questions follow your stage:** topics at R1/R3 get direct, two-statement, pick-the-statements and "how many of the above" MCQs and 10-mark questions. From R7 come "how many statements are correct", pair matching, Statement-I/II and 15-markers. From R30, Statement-I/II/III, List-I/List-II, assertion-reason, ordering and multi-dimensional questions.
- **Every paper varies on purpose.** The plan sets the format of every MCQ so the paper mirrors UPSC's 2023–26 mix (all 11 formats appear once a paper has room; short papers rotate the rare ones in week by week), plus a few "which is NOT correct" stems. Each Mains question gets its directive word (rotating across the four shapes: describe, analyse, judge, compare), a frame (plain, two-part, current hook, no directive, data-based) and a lead dimension (constitutional, economic, ethical, international…). The Reviews page shows these next to each item. The **Cheat Sheets** page explains every directive word and format.
- **Cross-topic questions** link topics you've finished, across subjects too (10% of a weekly paper, 15% bi-weekly, 20% monthly, 30% quarterly). They only appear once you've covered two subjects.
- **Weak topics** (low practice bands, open repairs, a recent reset) get double the questions. Topics UPSC asks often (PYQ weight **high**) get 1.5×, rarely asked ones 0.75×, and the questions copy the angles and formats of real PYQs (see §10.4).
- **The papers** are made at **6 AM** on the review day by a scheduled run: a question paper PDF (with an answer grid) and a separate answer key with explanations, traps and Mains answer outlines. They go to your Google Drive folder, and the Reviews page links them.
- **After the paper:** check with the key, log every wrong answer in Tests & Errors (each becomes a repair), then use the start of your reserved block to fix your OneNote pages. The answer key's "Fix in notes" lines tell you what to add.
- **Evaluating your Mains answers** happens in Claude: upload your written answers with the answer key and ask for an evaluation.
- Reviews run from the start date until the Hard Lock. After that, full mocks and note sweeps take over.

### 10.4 The PYQ map and database

The tracker holds **every Prelims GS-I and Mains question from 2016 to 2026** (GS I–IV, Essay, Sociology I and II): about 2,400 questions read from the official upsc.gov.in papers. **Every subject is tagged to your topics** (about 2,240 questions). Essay topics, a few unreadable scan fragments and off-syllabus items (sports, awards) are stored and searchable but carry no topic.

- **PYQ Map page:** pick a subject to see a topic × year heatmap (darker = asked more that year). Click a topic to read all its questions, Prelims with options. The search box finds questions by words ("money bill", "repo rate", "Durkheim").
- **Related topics:** every topic page lists its related topics, other subjects first. Hover one to see why it is linked: named in the topic architecture, asked together in a UPSC question, or part of a cross-subject theme. Remove a link with ×, or add your own with **Link another topic**. The review papers pair related topics for their link questions.
- **Weight:** each topic is **high**, **medium** or **low**. Score = Prelims questions + 1.5 × Mains questions, with the last 5 years counting double; high is the top quarter of the subject's topics. You see it as a chip on Today, in Subjects and in topic details.
- **In revisions:** a revision item shows the latest question UPSC asked on that topic. Answer it from memory as part of the revision. Topic details list all of the topic's PYQs.
- **In review papers:** high-weight topics get more questions, and the question framer mirrors how UPSC asked each topic.
- The text comes from scanned papers read by OCR, so expect small spelling slips. A few questions could not be read cleanly and are not tagged.

### 10.5 Mains answers: streak and score cards

Every Mains answer you log becomes a **score card on its topic**. Score cards feed the topic's Mains grip, its next revision gap and the answers-per-paper count.

- **From the Mains evaluator:** send it your question and answer. It gives you a PDF report and an **evaluation.json**. On **Mains Answers**, press **+ Import evaluation**, paste the JSON and press **Read it**. The tracker shows the score card and suggests the topic from the evaluator's topic and paper. Check the topic, add the PDF's Drive link if you like, and save.
- **Without a report:** use **+ Log practice** on the topic. Enter the marks, and optionally the seven rubric scores under "Rubric scores".
- **The rubric:** these are the evaluator's seven lines, 20 points in all: Demand (4), Structure (2), Content (5), Examples and data (3), Analysis (3), Conclusion (2), Presentation and word limit (1). The weakest line is marked on each card.
- **Streak:** the number of days in a row with at least one answer. Off days don't break it. Today still counts until midnight, so the streak shows "write one today to keep it going" instead of resetting. The grid shows the last 16 weeks.
- **Trend:** shows your weekly average % for each paper. Toppers usually score 45–55% of the marks.
- **Rubric by month:** shows your average points on each rubric line, so you can see which habit is improving.
- **Topics:** lists topics weakest first, with each topic's usual gap.
- **Repairs:** a low answer (under 25%) opens the usual "rebuild the answer" repair. An answer from 25% to 40% that has a rubric opens a short repair for its weakest line, using the evaluator's first fix.

---

## 11. Tests, mocks and CSAT

### 11.1 Recording a test

**Tests & Errors → Record a test:** type, date, score and maximum, minutes, number of answers written (leave *auto* for full papers), the paper for sectionals, and the mistakes. Delete a test to remove its repairs too.

### 11.2 Answer counting

Answers are counted per paper (GS1–4, Sociology I/II, Essay) from:

- R7, R30 and alternate maintenance revisions of Mains topics, and
- tests: a full GS paper adds 20, a Sociology paper 5, an essay 1, sectionals what you enter.

**Mains-ready targets by 31 Dec 2027** (Roadmap): 6 full GS papers, 6 essays, 3 full Sociology papers, about 600 timed answers. Have at least one answer a week reviewed by a mentor, test series or peer from July 2027.

### 11.3 CSAT

CSAT is qualifying at 33%, but failing it ends the attempt. After the diagnostic:

| Diagnostic | Plan |
| --- | --- |
| 60% or more | one paper every two weeks from Oct 2027 |
| 40–60% | 2 h a week from Jun 2027 (use the Sunday spillover) |
| below 40% | 3–4 h a week from Feb 2027 |

In the lock month: two timed CSAT papers a week regardless.

### 11.4 Language papers (Mains)

Paper A (your Indian language) and Paper B (English) are qualifying at 25%, but failing either means **your other Mains papers are not evaluated**. Write two practice papers in the second half of 2027 to confirm you are safe, then about 15–20 hours in the Mains sprint.

---

## 12. Current affairs

Your resources: Indian Express **UPSC Essentials** — the daily **UPSC Key** and the **monthly magazine**.

### 12.1 Why current affairs waits for Polity and Economy

News only makes sense — and only sticks — when you can attach it to something you have learned. "Governor withholds assent" means little before Articles 200–201; "repo rate held" means little before monetary policy. And the news most likely to be asked in Prelims 2028 comes from roughly the 12–15 months before the exam, not from your first few weeks. So:

1. **Locked:** until **Polity and Economy are both learned**, or **1 Jul 2027** at the latest, there is no current-affairs time. The weekday 45 minutes and Saturday's hour go to learning — about 75 extra learning hours before April 2027 (Polity and Economy finish 3–4 weeks sooner).
2. **Catch-up:** from the day after the second subject is finished, daily UPSC Key starts, and every Saturday gets a **2-hour magazine slot** for the months you skipped (December onwards). Tick each month on the Current Affairs page when done. At about 3 hours a magazine, five months take roughly 8 Saturdays.
3. **Open:** once all months are ticked, Saturday goes back to a 1-hour consolidation.

The Dashboard chip and the Current Affairs page show which stage you are in and the projected opening date. Change the gate subjects, the latest date or hours per magazine in **Settings → Current affairs**.

### 12.2 Daily routine (once open)

1. Read the **UPSC Key** for 45 minutes.
2. For anything useful, attach it to its topic:
   - from the topic: open the topic → **+ CA link** → paste the link, optionally add what it adds; or
   - from **Current Affairs**: paste the link, search and add one or more topics, **Save**.
3. **Saturday (1 hour):** add the best of the week's links to the Mains points of your notes.
4. February: Budget and Economic Survey go to the Economy topics.

### 12.3 It comes back at revision time

Every revision item on **Today** shows 📰 *n* when its topic has news links. Open the topic to see them — at R15 and the maintenance revisions, use them to update your notes. That way each topic has its current affairs ready when you revise it.

Example — link: the UPSC Key article on the Supreme Court's timeline for governors' assent; topics: *Governor*, *Centre-State Relations - Legislative*; note: *deemed timelines for assent*.

---

## 13. Subjects, budgets and pace

### 13.1 Reading a subject card

- **Learned** — topics finished / total.
- **Budget** — hours used of the subject's budget (bar turns red when over).
- **Guide** — budget ÷ topics: the depth to aim for per topic.
- **Target** — when the first pass should be complete.
- **Health bar** — green / amber / red share of learned topics.

### 13.2 Why budgets instead of estimates

Nobody can know in advance how long a topic will take, and adding up 211 guesses inflates the total. Expert figures like "~2,200 hours is enough" work because each subject gets a **share** and the scope is kept inside it: one standard source, the micro-partition, no extra PDFs. So the tracker never asks for a per-topic estimate. After you finish **3 topics in a subject**, its forecast switches from the budget guide to your **real average**.

### 13.3 Budget burn

Budget burn = hours used ÷ (topics learned × guide).

| Burn | Meaning | Action |
| --- | --- | --- |
| under 100% | inside budget | keep going |
| 100–110% | slightly deep | check you are only using the spine |
| over 110% | over budget | tighten sources now; or rebalance budgets between subjects; or add an hour on weekends |

The first real check comes after about **10 Polity topics (mid-January 2027)**.

### 13.4 Managing subjects

- **Edit:** name, stream, budget, Mains paper, target date, Mains-ready gate, colour, bounded sources.
- **↑ Earlier / ↓ Later:** change the order inside a stream.
- **+ Topics:** paste new topics, one per line, in study order.
- **Delete:** removes the subject and all its progress (type DELETE to confirm).

### 13.5 Adding the remaining subjects

**Subjects → + Add subject**, then paste the topic list. Suggested setup from the strategy:

| Subject | Stream & position | Budget | Paper | Target | Mains-ready gate |
| --- | --- | --- | --- | --- | --- |
| International Relations | GS Core, after Modern History | 40 h | GS 2 | 4 Dec 2027 | yes |
| Ancient + Medieval + Art & Culture | GS Core, after IR | 90 h | GS 1 | 24 Feb 2028 | no |
| Science & Technology | GS Core, last | 40 h | GS 3 | 14 Mar 2028 | no |
| Indian Society + Social Justice | Stream 2, after Sociology II | 35 h | GS 1 | 23 Oct 2027 | yes |
| Ethics (GS4) | Stream 2, next | 60 h | GS 4 | 19 Dec 2027 | yes |
| Internal Security + Disaster Mgmt | Stream 2, next | 30 h | GS 3 | 13 Jan 2028 | no |
| World + Post-Independence History | Stream 2, last | 35 h | GS 1 | 20 Feb 2028 | no |

After adding, check **Roadmap → Capacity**: *budgets fit* must stay green.

---

## 14. Roadmap and gates

- **Phase timeline** — where you are today on the way to Mains.
- **Mains-ready gate (31 Dec 2027)** — all subjects marked *Mains-ready gate* learned, plus the writing targets.
- **Learning cutoff** — every subject learned. Green with slack = fine; red = act now.
- **Subjects table** — target vs projected date and the pace source (*budget* or *real*).
- **Capacity** — learning hours available until the cutoff vs remaining budgets; average and peak weekly revision load; how many recovery-mode days are projected.
- **Milestones** — exam and admin dates. Items marked ~ follow past years; confirm on upsc.gov.in.

Projections assume the work before each day is done on time. If you fall behind, the dates move — that is the early warning.

---

## 15. Calendar and off days

- **Future days:** mode (`reset`, `off`, `sweep`, `lock`, `mains`), number of revisions, the topic you'll be learning, the Sunday test, and `recovery` days.
- **Past days and today:** everything you completed stays on the day you did it — each revision with what you logged (e.g. *Prelims 18/20 (net 86.7%) · Mains 6/10*) and whether it was early or late, extra practice, Mains checks, finished topics, repairs and tests. Today shows **Done today** first, then **Still to do**.
- A revision done early disappears from its original due day (it's done) and shows on the day you did it, e.g. *due 5 Dec — done 3 days early*.
- Click a day for details. **Mark as off day** works for today and the future; the whole plan reflows.
- Markers show the key dates: foundation start, Mains-ready gate, cutoff, Hard Lock, Prelims, Mains.

---

## 16. The phases, from today to the final result

| Phase | Dates | What changes in the tracker | What you focus on |
| --- | --- | --- | --- |
| **P0 Setup** | until 6 Dec 2026 | normal plan; you may start early | setup checklist, CSAT diagnostic |
| **P1 Foundation** | 7 Dec 2026 – 30 Jun 2027 | Sunday: MCQs + answers | Polity → Economy → Geography; Sociology I → II; timed answers from March |
| **P2 Mains build** | 1 Jul – 31 Dec 2027 | 4-week Sunday cycle; 50:50 streams from September | Geography → Environment → Modern History → IR; Sociology II → Society → Ethics; full papers, essays |
| **P3 Prelims conversion** | 1 Jan – learning cutoff | mocks become frequent; writing reduces after February | fact-heavy subjects (Ancient/Medieval/Art & Culture, S&T) learned closest to Prelims; Budget 2028 |
| **P3 Static sweep** | cutoff – Hard Lock | learning time becomes **note sweeps** by subject | Prelims points of all your notes, sectionals, 12-month current affairs |
| **P4 Lock month** | Hard Lock – Prelims | **no learning**; weekday sweeps; weekend GS mock 9:30 + CSAT 2:30 | sweep 1 all subjects, sweep 2 weak topics first, last days error log + CA; sleep and wake at exam times |
| **P5 Mains sprint** | day after Prelims – Mains | answer-writing days, weekly mock Mains day, essay and Ethics on Sundays | the Mains points of all your notes; two full 5-day Mains simulations at the end; DAF-I |
| **P6 Interview** | after Mains | light days: CA + interview prep | rest 2 weeks; DAF question bank; mock interviews after the Mains result |

Do not wait for the Prelims result to start the Mains sprint.

---

## 17. Reviews

**Every Sunday (5 minutes):**

1. **Roadmap:** both gates green? any subject late? budget burn under ~110%?
2. **Dashboard → Memory health:** red topics first.
3. **Tests & Errors:** clear open repairs.
4. **Settings → Download backup.**

**First Sunday of the month (15 minutes):**

1. Compare mock scores with the previous month.
2. Answers per paper — is any paper neglected?
3. Re-check exam dates and milestones (notification, application window).
4. Decide one change for the month (e.g. stricter sources for an over-budget subject).

---

## 18. Settings reference

| Setting | Default | Effect |
| --- | --- | --- |
| Weekday hours | 4 | weekday budget: 12.5% revision, ~69% learning, ~19% current affairs (current affairs → learning until it opens) |
| Saturday / Sunday hours (each) | 8 | Saturday 50% learning, 37.5% revision, 12.5% CA; Sunday learning, test, error log, buffer |
| Monthly / quarterly review hours | 3 / 4 | taken from the month's last Saturday (learning first) for the review's Prelims paper; 0 turns it off |
| Reviews folder link | — | your Google Drive folder of review papers, linked on the Reviews page |
| Sunday reserved hours | 1.5 | taken out of Sunday first; nothing from the tracker goes in it. What's left keeps the test/mock first, then essay, post-mortem, error log, learning, buffer. 0 = no reserved block |
| Reset week every N weeks | 10 | 0 turns reset weeks off |
| Prelims / Mains | your dates | every derived date reflows |
| Dates are provisional | on | shows a reminder on the Dashboard |
| Paper A language | — | for your records |
| Foundation starts | 7 Dec 2026 | start of P1 and of the reset-week count |
| Phase 1 ends | 30 Jun 2027 | P1 → P2 (Sunday rotation changes) |
| Mains-ready gate | 31 Dec 2027 | P2 → P3; the gate date |
| 50:50 split from | 1 Sep 2027 | Saturday alternates between streams |
| Free days before Prelims | 31 | Hard Lock = Prelims − this |
| Cutoff before lock | 30 | learning cutoff = Hard Lock − this |
| Backlog guard (days late) | 7 | recovery mode when an R-stage is this many days late |
| Current affairs: gate subjects | Polity, Economy | daily current affairs opens the day after all of these are learned |
| Current affairs: latest start | 1 Jul 2027 | opens on this date even if the gate subjects are not finished |
| Hours per monthly magazine | 3 | sizes the Saturday catch-up |
| Notifications | off | ntfy topic for start/finish messages |

Dates must stay in order: start < phase 1 end < Mains-ready gate < cutoff < Hard Lock < Prelims < Mains.

---

## 19. Backups and resets

- **Download backup** — the whole tracker as JSON.
- **Import backup** — replaces everything with the file (older backups are converted automatically).
- **Fresh start** — clears all progress (logs, revisions, tests, notes, off days) but keeps subjects, topics, budgets and settings. Type *FRESH START* to confirm. Download a backup first.
- **Topic → Reset progress** — returns one topic to *not started*.

---

## 20. Troubleshooting and FAQ

**The login page says login is not configured.** Set `TRACKER_USERNAME` and `TRACKER_PASSWORD` on the server (§2.1) and restart/redeploy.

**"One active topic per stream" when I press Start.** Finish or **Park** the active topic in that stream first.

**"Learn the prerequisites first."** The topic depends on another topic you haven't learned.

**I can't press Finish.** You need a blurt %, the *notes written* tick, and some learning time (stopwatch or *extra hours*).

**I left the stopwatch running.** Topic → Learning log → delete the wrong entry → Log hours with the real time.

**I recorded the wrong score.** Topic → Undo last retrieval, then record again.

**I missed a whole week.** Mark the days off if you were ill; otherwise just continue. Recovery mode will catch up in the right order and the Roadmap shows the effect on your dates.

**Today shows "Waiting for a free slot".** Today's revision time is full; those items move to the next free slot. Nothing is lost.

**There is no learning on Today.** It's a reset week, an off day, recovery mode for that stream, or past the learning cutoff.

**UPSC published the exam dates.** Settings → Exam dates → enter them and untick *provisional*. Everything reflows.

**I want Environment before Geography.** Subjects → Environment → ↑ Earlier.

**The website on my phone shows old pages.** Pull to refresh; the app updates itself on the next load.

---

## 21. Glossary

| Term | Meaning |
| --- | --- |
| **Stream** | One of the two parallel learning tracks: GS Core and Stream 2 |
| **Blurt** | Writing everything you remember right after reading, before checking |
| **Notes (OneNote page)** | Your page for a topic, in your own words under headings; the headings are your recall prompts |
| **Retrieval / revision** | Recalling from memory or testing yourself — never re-reading |
| **R1 … R30** | The first five revisions, named after their day |
| **M1, M2, …** | Long-term maintenance revisions until Prelims |
| **Recovery 1 / 2** | Extra short-gap revisions after a score below 50% |
| **Repair** | A 15-minute fix of one specific mistake |
| **Budget / guide** | Hours given to a subject / that budget per topic |
| **Pace** | Your real average hours per topic (after 3 topics) |
| **Budget burn** | Hours used compared with hours "earned" by finished topics |
| **Backlog guard / recovery mode** | Learning pauses in a stream until overdue revision is cleared |
| **Reset week** | A lighter week every 10 weeks |
| **Mains-ready gate** | 31 Dec 2027: Mains subjects learned and writing targets met |
| **Learning cutoff** | Last day to learn a new topic |
| **Hard Lock** | Start of the free month before Prelims — no new learning |
| **Sweep** | A rapid closed-book pass over a subject's OneNote pages |
| **Grip** | How well you know a topic, from your recent prelims results (UPSC net score) and Mains marks |
| **UPSC net score** | +2 per correct, −⅔ per wrong, as a % of the maximum for the questions attempted |
| **Mains check / Mains-ready ✓** | The confirmation that a topic's notes have everything a Mains answer needs |
