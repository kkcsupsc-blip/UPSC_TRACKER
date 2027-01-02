# UPSC 2028 Tracker — Complete Guide

This is the full manual for the tracker. It explains **what to do every day, every week and in every phase**, how each screen works, and why. The reasoning behind the plan is in the **Strategy** tab (`docs/STRATEGY_2028.md`).

> **In one sentence:** you study and record honestly; the tracker decides what to revise, when, for how long and how many times, and tells you every week whether your real pace still meets the targets.

---

## What's new (December 2026)

A quick list of everything that changed recently, with where to read more.

| Change | In plain words | See |
| --- | --- | --- |
| Prelims Answers page | Tap A–D for each question of a review paper; the tracker scores it, files every answer on its topic and shows strengths and weaknesses by topic and question type. Weak spots get extra Strengthen questions in the next paper. | 10.5a |
| **All 14 subjects are in** | The seven remaining GS subjects (IR, Ancient/Medieval/Art & Culture, S&T, Society, Ethics, Internal Security/DM, World/Post-Independence History) were added for you: **14 subjects, 311 topics**. Your progress on the first seven was not touched. CSAT is not a subject with topics; it is its own time block in the plan | §13.5, §11.3 |
| **Sunday reserved block is 1 h 30** | Sunday keeps 1 h 30 for checking the review paper and fixing your notes, and the rest of that block is yours. It used to be 5 h, which pushed Sociology back by weeks | §5 |
| **Review papers every weekend** | A scheduled task makes your question paper and answer key as PDFs at **2:59 AM IST** on Saturdays and Sundays, puts them in the **UPSC Reviews** folder on your Google Drive and lists them on the **Reviews** page. Formats and Mains directive words change from paper to paper. If you studied nothing in the week, **no paper is made**: papers only cover topics you are learning or revising | §10.3 |
| **PYQ Map for every subject** | Every UPSC question from 2016 to 2026 is tagged to your topics in all 14 subjects. Each topic gets a heatmap row and a weight (high / medium / low) | §10.4 |
| **Topic links and the eagle view** | Each topic lists related topics, mostly from other subjects (about 2,100 links). The **Topic Links** page shows how whole subjects connect | §10.6 |
| **Mains evaluator and score cards** | Send a question and your answer to the Mains evaluator in Claude, then import only the small **…-tracker.json** it gives you. Each answer becomes a score card on its topic, with streak, trends, rubric and a **directive check** that tracks your directive slips | §10.5 |
| **Cheat Sheets page** | Directive words, answer structures, the GS4 case-study skeleton and every Prelims MCQ format, on one page | §10.7 |
| **Review papers count as revisions** | On the Reviews page, enter each topic's score from the answer key. A topic whose revision is due within 3 days gets it counted, so you don't revise it twice | §10.3 |
| **Layer reviews and subject tests** | A week after you finish a layer of a subject (for example Polity's Judiciary topics), Today shows a 45-minute layer review. A week after a whole subject, a 2-hour subject test | §8.8 |
| **Maintenance spread out** | The long gaps after R30 are nudged a little per topic, so a subject learned in a few weeks no longer comes back as one big wave every 90 days | §8.4 |
| **R15 and current affairs** | Until the current-affairs lane opens, R15 no longer asks for a news example. The first maintenance revision after it opens asks you to add one instead | §8.1 |
| **CA Trends page** | Every Prelims and Mains question from 2016 to 2026 is tagged as static, static-in-news or pure current affairs, with the news it hung on. The page shows the CA share by year, subject and type of news, how old the news was, and which topics UPSC ties to news most | §12.4 |
| **CA questions in review papers** | Once current affairs opens, a share of each review paper carries a news angle (10–15% at first, rising to UPSC's own share in 2028). Topics UPSC often ties to news get those questions first | §12.5 |
| **Advanced CA evaluator** | A second Mains evaluator for current-affairs-ready answers (from Jul 2027): same marks, plus a CA score out of 5, a fact check of your dated claims and the news to add. Score cards show a **CA n/5** chip | §10.5 |
| **UPSC Essentials inbox** | Every Sunday a scheduled task collects the week's Indian Express UPSC Essentials articles (UPSC Key, Knowledge Nuggets, Specials, quizzes, Mains practice) with suggested topics. They wait on the **Current Affairs** page and on topic pages as suggestions, so when current affairs opens months of news are already sorted by topic | §12.6 |
| **Optional IE quizzes** | On Wednesdays (Polity) and Fridays (Economy), Today offers the previous evening's 5-question Indian Express quiz, once you have started that subject. Optional, outside the plan's minutes | §12.7 |
| **Safer backup** | Every change goes to the `data` branch on GitHub. A failed backup retries by itself, and the app won't overwrite your backup with an old copy | §2.3 |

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
| What did UPSC ask on this topic, and how often? | **PYQ Map**, and the PYQ list in each topic |
| Which weekend paper do I sit, and where is it? | **Reviews** (links to the PDFs on Google Drive) |
| How are my Mains answers improving, and which directives do I get wrong? | **Mains Answers** |
| Which topics connect to this one? | Topic details → **Related topics**, and **Topic Links** |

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
- With GitHub sync on, every change is copied to the `data` branch in the background. That covers everything you enter: topics, timers and study logs, retrievals, Mains score cards, tests and errors, current affairs and settings (it is one file, `data/tracker_data.json`). Review-paper links live on the same branch in `reviews/index.json`. A failed backup is retried automatically (first after a few seconds, then less often, up to every 5 minutes), and Today shows **Backed up to GitHub · last …** when it last succeeded. If the app starts and can't read the backup from GitHub (for example right after Render redeploys), it shows a **Backup problem** note: you can still look at everything, but saving is refused and the app tries GitHub again every 20 seconds. This stops it from overwriting your real backup with an old copy. Wait a minute and refresh; if the note stays, check `GITHUB_TOKEN` on Render.
- The review-paper task writes only `reviews/index.json` on the `data` branch. It never touches your progress file.
- **Settings → Download backup** saves everything as one JSON file. Do it every Sunday.

---

## 3. The first day — checklist

1. **Settings → Exam dates.** Enter Prelims and Mains. Leave *Dates are provisional* ticked until UPSC publishes its 2028 calendar (~mid-2027). The tracker derives:
   - **Hard Lock** = Prelims − 31 days (your free month — no new learning).
   - **Learning cutoff** = Hard Lock − 30 days (last new topic learned).
2. **Settings → Study hours.** Weekdays **4**, Saturday/Sunday **8** each (36 h a week), with **1.5** of Sunday's hours reserved for your own plan.
3. **Settings → Paper A language.** Your Indian-language paper for Mains.
4. **Subjects.** All 14 subjects are already loaded (311 topics). Open each stream and check the order and each subject's **budget**. Polity first in GS Core, Sociology Paper I first in Stream 2.
5. **Tests & Errors.** Take one full **CSAT** paper under exam conditions and record it. Your score decides how much CSAT practice you need (see §11.3).
6. **Settings → Notifications** (optional). Install the free *ntfy* app, choose a private topic name, enter it, and press *Send test*.
7. **Settings → Reviews folder link** (optional). Paste the link to your **UPSC Reviews** folder on Google Drive so the Reviews page can open it.
8. **Settings → Download backup.**

---

## 4. The screens

| Screen | Use it for |
| --- | --- |
| **Dashboard** | The phase you are in, countdowns, your two active topics, both gates, pace per subject, memory health, answers per paper, upcoming milestones |
| **Today** | The day's work in blocks: revision, learning, current affairs, Sunday test. Start/pause timers, record scores |
| **Subjects** | Both streams, budgets, every topic's status, health dot and next revision; add or reorder subjects; open topic details |
| **Roadmap** | Phase timeline, gates, target vs projected date per subject, capacity check, writing targets, all milestones |
| **Calendar** | What is planned on future days and what you did on past days; mark days off |
| **Reviews** | This weekend's review: what you covered, the question plan (formats, directive words), and links to the question paper and answer key on Google Drive |
| **PYQ Map** | Every UPSC question 2016–2026 tagged to your topics in all 14 subjects: a topic × year heatmap (sort by weight or in subject order), each topic's weight, and a search box for the whole database |
| **Topic Links** | The eagle view of how topics connect: a subject × subject grid of links (click a cell for the topic pairs) and 162 themes that cut across subjects |
| **Mains Answers** | Your answer-writing streak, the score trend per paper, rubric scores by month, how often you followed the directive, a week-by-week view, and topics by score subject-wise with every score card; import the evaluator's tracker JSONs (several at once) |
| **Tests & Errors** | Record a mock test or full paper, list mistakes (each becomes a repair), see answers per paper |
| **Current Affairs** | Notes tagged to topics — they come back at that topic's next revision. Also the **UPSC Essentials inbox**: the collected articles by month; those with suggested topics are added automatically |
| **Settings** | Hours, exam dates, plan structure, notifications, theme, backup/import |
| **HTML Pages** | Upload and open your micro-partition pages |
| **Cheat Sheets** | Static reference: Mains directive words in four shapes, the two directive traps, intro/body/conclusion types, the GS4 case-study skeleton, and every Prelims MCQ format with how to attack it |
| **Guide** | This manual and the strategy |

Keyboard: keys **1–9** switch to the first nine screens in the menu, **Esc** closes a dialog.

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
| Sat | 4 h **GS Core** (alternates with Stream 2 from Feb 2027) | 3 h revision batch | 1 h consolidation — **2 h monthly-magazine catch-up** (3 h learning) until the skipped months are done |
| Sun | 2 h **Stream 2** | — | 3 h **review paper** · 1 h error log · 30 min spillover · **1 h 30 reserved block** |

- **Extra GS Core block (Wednesday and Friday, 3 h, from 3 Jan 2027):** on top of the normal 4 hours, so those days are 7 hours. The Stream 2 plan for the day doesn't change. The block takes GS revisions that are waiting first, then GS learning. It stops at the learning cutoff and is skipped in reset weeks. Change the hours or start date in **Settings → Study hours** (0 = off).
- **One-subject period (Polity, until 31 Jan 2027):** every learning block goes to Polity, Stream 2 days included, and Stream 2 waits. Both streams run again from 1 February. It ends early if the subject is finished. Change it in **Settings → Study hours → Study only this subject**.
- **Daily practice (20 min, from 3 Jan 2027):** one 150-word Mains answer and a few MCQs on topics you have already learned, on top of the day's hours, every day until the Hard Lock. If a timed answer is already due that day, it counts. Record both with **+ Practice**.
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
| **R15** | Day 15 | Explain the topic aloud in 2 minutes as if teaching. Once current affairs is open: add one current-affairs example to your notes (from the topic's news links). Sociology II: link it to a Paper I thinker | Nothing needed |
| **R30** | Day 30 | Cold recall from the headings; 10 PYQs/MCQs. Mains topics: a second timed answer on a different PYQ (and the Mains check again if it wasn't complete) | Prelims and/or Mains |
| **M1, M2, …** | ~Day 60, Day 120, then about every 90 days | Alternating: recall + 10 PYQs/MCQs one time (Mains-only topics: recall + a 5-minute answer outline), a timed answer the next. If R15 came before current affairs opened, the first M stage after it opens adds a **CA back-fill** step | Prelims or Mains |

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

**Long gaps are spread a little.** The gaps after R30 and after each M stage are nudged by a fixed amount for each topic, up to 15% either way (a 90-day gap becomes 77 to 103 days). Topics of one subject that you learned within a few weeks then come back spread over the month, not all in one week. The nudge never changes the short R1 to R15 gaps.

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
| 7 Jan | R30 | Prelims 10 / 6 correct / 3 wrong → net 50% (good) · Mains 6 / 10 = 60% (strong) | normal (about 30 days, nudged per topic) | M1 around 6 Feb |
| 6 Feb | M1 | Prelims 12 / 11 correct / 1 wrong → net 88.9% (strong) | extended (60 × 1.5 = about 90 days, nudged per topic) | M2 around 7 May |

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

### 8.8 Layer reviews and subject tests

Topics are revised one by one, so the tracker also brings each block of a subject together once:

| When | What | Time |
| --- | --- | --- |
| A week after the last topic of a **layer** is learned (a layer is a block in the subject's micro-partition, for example Polity's *Judiciary*) | **Layer review:** a one-page map of the layer from memory, 15 mixed MCQs/PYQs across its topics, one cross-topic answer, then fix your notes | 45 min |
| A week after the **whole subject** is learned | **Subject test:** 50 MCQs + 5 timed answers across the layers, and a one-page subject map | 2 h |

- Both show on **Today** with a **Done** button. Record your score if you like; a weak result (below the "good" band) adds a fix-it task for that layer or subject.
- They use the spare Sunday buffer or the revision lane first. Otherwise they take learning time, but only once no more urgent revision (R1, R3, R7, repairs) is waiting.
- A subject's last layer gets no separate layer review, because the subject test covers it. Mains-only subjects (Sociology) get answers and outlines instead of MCQs.
- Done one by mistake? Delete it from that day on the Calendar (it also removes its time and any task it created).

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
| Weekly | most Sundays | the last 7 days | 30 per Prelims topic (45 for a weak or often-asked topic), plus ~10% cross-topic | 2 per learned topic, plus a cross-topic one once topics mature | 2 GS + 1 Sociology topic: ~2 h · 1 h · 45 min |
| Bi-weekly | every 2nd Sunday | the last 14 days | 30 per Prelims topic (45 for a weak or often-asked topic), plus ~15% cross-topic | 2 per learned topic (up to 12) | 2 GS + 1 Sociology topic: ~2 h · 1 h · 1 h |
| Monthly | the month's last Saturday (Prelims) + Sunday (Mains), from 6 weeks after the start | the month, plus ~20% earlier topics | up to 100 | up to 10 | Sat ~3 h · Sun 3 h paper + reserved block |
| Quarterly | the last weekend of Mar, Jun, Sep, Dec, from 6 weeks after the start (first: Mar 2027) | everything learned, weak topics weighted | up to 100 (full mock) | up to 20 (full paper) | Sat ~4 h · Sun 3 h paper + reserved block |

Mains-only topics (Sociology, Ethics and the Mains-only topics of IR, Society and World History) get no Prelims MCQs, only their 2 Mains questions. A topic you are still learning (not finished in the window) gets half: 15 MCQs on the basics of the part covered. Weeks with nothing new (maintenance and warm-up papers) keep their smaller papers.

- **How questions follow your stage:** topics at R1/R3 get direct, two-statement, pick-the-statements and "how many of the above" MCQs and 10-mark questions. From R7 come "how many statements are correct", pair matching, Statement-I/II and 15-markers. From R30, Statement-I/II/III, List-I/List-II, assertion-reason, ordering and multi-dimensional questions.
- **Every paper varies on purpose.** The plan sets the format of every MCQ so the paper mirrors UPSC's 2023–26 mix (all 11 formats appear once a paper has room; short papers rotate the rare ones in week by week), plus a few "which is NOT correct" stems. Each Mains question gets its directive word (rotating across the four shapes: describe, analyse, judge, compare), a frame (plain, two-part, current hook, no directive, data-based) and a lead dimension (constitutional, economic, ethical, international…). The Reviews page shows these next to each item. The **Cheat Sheets** page explains every directive word and format.
- **Cross-topic questions** link topics you've finished, across subjects too (10% of a weekly paper, 15% bi-weekly, 20% monthly, 30% quarterly). They only appear once you've covered two subjects.
- **Weak topics** (low practice bands, open repairs, a recent reset) get double the questions. Topics UPSC asks often (PYQ weight **high**) get 1.5×, rarely asked ones 0.75×, and the questions copy the angles and formats of real PYQs (see §10.4).
- **Where the papers come from:** a scheduled task in Claude runs at **2:59 AM IST every Saturday and Sunday**. It reads your progress from the backup, checks whether a review falls that day (if not, it does nothing), and makes two PDFs: the **question paper** (with an answer grid) and a separate **answer key** with explanations, traps, "Fix in notes" lines and Mains answer outlines. Both go to your Google Drive in **UPSC Reviews / <date> <name>** (for example *UPSC Reviews / 2026-12-13 Weekly review*). The **Reviews** page lists the links as soon as they are ready, so open them from there when you wake up.
- **How a weekly or bi-weekly folder is laid out:** the full paper and answer key sit in the date folder, so you can still sit the whole paper in one go. Next to them is one folder per **subject**, and inside it one folder per **topic** with that topic's own question paper and answer key. Questions that link two or more topics (or subjects) go in a separate **Cross-topic and cross-subject** folder. Question numbers match the full paper, so a topic PDF is the same questions, just filed by topic:
  ```
  UPSC Reviews / 2026-12-20 Weekly review /
      Full question paper, Full answer key
      Polity and Governance / Preamble of the Constitution /   question paper + answer key
      Sociology Paper I / Modernity & the Emergence of Sociology /   question paper + answer key
      Cross-topic and cross-subject /   question paper + answer key
  ```
  The **Reviews** page shows the same layout: subject, then topic, each with its paper and key, and each topic's links also sit beside its row in **Log your results per topic**. Monthly and quarterly papers stay as one paper and one key in the date folder, since you sit them as a single exam-style test. Most Saturdays have no paper; Saturday papers appear only on monthly and quarterly weekends.
- **Weeks with nothing new get no paper.** If you learned or revised nothing in the window, the scheduled run skips that review: nothing is added to Google Drive or the Reviews page. Papers only ever cover topics you are actually studying. (You can still ask for a maintenance or PYQ warm-up paper by hand.)
- **After the paper:** check with the key, then fill in **Log your results per topic** at the bottom of the review on the Reviews page (Prelims attempted, correct and wrong, and Mains marks, per topic). A topic whose revision is due within 3 days gets it **counted as that revision**, so it leaves your Today list. Every other topic gets the result as practice (its grip moves, its dates don't). Then log the wrong answers and cross-topic mistakes in Tests & Errors (each becomes a repair), and use the start of your reserved block to fix your OneNote pages. The answer key's "Fix in notes" lines tell you what to add.
- **Current affairs in the paper:** once current affairs opens, a share of each paper carries a news angle, rising from 10–15% in 2027 to UPSC's own share in 2028 (§12.5).
- **Evaluating your Mains answers:** send each Mains question and your answer to the Mains evaluator and import the result (§10.5).
- Reviews run from the start date until the Hard Lock. After that, full mocks and note sweeps take over.

### 10.4 The PYQ map and database

The tracker holds **every Prelims GS-I and Mains question from 2016 to 2026** (GS I–IV, Essay, Sociology I and II): about 2,400 questions read from the official upsc.gov.in papers. **Every subject is tagged to your topics** (about 2,240 questions). Essay topics, a few unreadable scan fragments and off-syllabus items (sports, awards) are stored and searchable but carry no topic.

- **PYQ Map page:** pick any of the 14 subjects to see a topic × year heatmap (darker = asked more that year). Sort it **by weight** to see what UPSC asks most, or **in subject order** to follow your study sequence. Click a topic to read all its questions, Prelims with options. The search box finds questions by words ("money bill", "repo rate", "Durkheim").
- **Weight:** each topic is **high**, **medium** or **low**. Score = Prelims questions + 1.5 × Mains questions, with the last 5 years counting double; high is the top quarter of the subject's topics. You see it as a chip on Today, in Subjects and in topic details.
- **In revisions:** a revision item shows the latest question UPSC asked on that topic. Answer it from memory as part of the revision. Topic details list all of the topic's PYQs.
- **In review papers:** high-weight topics get more questions, and the question framer mirrors how UPSC asked each topic.
- The text comes from scanned papers read by OCR, so expect small spelling slips. A few questions could not be read cleanly and are not tagged.
- The database has **Prelims GS Paper I only**, not CSAT papers.

### 10.5 Mains answers: streak and score cards

Every Mains answer you log becomes a **score card on its topic**. Score cards feed the topic's Mains grip, its next revision gap and the answers-per-paper count.

**The Mains evaluator workflow, step by step:**

1. **Write the answer** by hand or typed, within the time and word limit (7 min for 150 words, 11 min for 250).
2. **Send it to the evaluator.** In Claude, send the question and your answer (typed text or a clear photo of the page). The **upsc-mains-evaluator** skill marks it on UPSC's real, strict scale.
3. **You get back:**
   - a **PDF report**: marks and band, the seven rubric lines, what is missing, one or two model answers, the **directive check**, and how the answer would change under other directive words;
   - a small file named like **2026-12-05-gs2-federalism-tracker.json**. This is the only file the tracker needs. (There may also be a bigger "full" JSON that built the PDF; ignore it.)
4. **Import it.** On **Mains Answers**, press **+ Import evaluation**, open the **…-tracker.json**, copy everything in it, paste it in the box and press **Read it**. Wrote several answers in one sitting? Paste all their tracker JSONs one after another in the same box. (If the evaluator printed the JSON in chat instead of a file, copy that.)
5. **Check and save.** You get one row per answer. The evaluator tags each answer with its tracker topic, so that topic is already picked and marked *(tagged by the evaluator)*; the date and the report's Google Drive link are filled in too. Just confirm (change the topic if it's wrong) and press **Save**, or **Save all N score cards** for a whole sitting.
6. **Fix your notes** using the report's top fixes. The weakest rubric line may open a short repair (see *Repairs* below).

- **Directive check:** the evaluator says which directive the question asked (for example *Critically examine*) and what your answer actually reads like (for example *Describe*). Each score card shows "Directive: asked X, answer read like Y": **green** when they match, **red** when they don't. The Mains page adds it up over your last 10 checked answers: "Directive followed in 7 of 10 recent answers. Usual slips: **Discuss** written as **Enumerate** (2)". If the same slip keeps coming back, open **Cheat Sheets** and reread that directive word. Older evaluations without a check import as before.
- **Advanced (current-affairs) evaluation:** from **1 Jul 2027**, answers on topics at R30 or later in GS2, GS3, Essay and Sociology Paper II go to the **upsc-mains-evaluator-ca** skill instead. Review-paper Mains questions marked **CA** go there too. It gives the same marks on the same scale, then adds a **current-affairs overlay**: a CA score out of 5 (how current the examples are, how well the news is tied to the static point, and whether every dated claim is right), a fact check of your dated claims, and the developments to add next time, each with its source and date. The score card shows a **CA n/5** chip: green from 3.5, amber from 2, red below 2. The CA score never changes your marks.
- **Without a report:** use **+ Log practice** on the topic. Enter the marks, and optionally the seven rubric scores under "Rubric scores".
- **The rubric:** these are the evaluator's seven lines, 20 points in all: Demand (4), Structure (2), Content (5), Examples and data (3), Analysis (3), Conclusion (2), Presentation and word limit (1). The weakest line is marked on each card.
- **Streak:** the number of days in a row with at least one answer. Off days don't break it. Today still counts until midnight, so the streak shows "write one today to keep it going" instead of resetting. The grid shows the last 16 weeks.
- **Trend:** shows your weekly average % for each paper. Toppers usually score 45–55% of the marks.
- **Rubric by month:** shows your average points on each rubric line, so you can see which habit is improving.
- **Week by week:** a week picker, like on the Reviews page. For any week it shows how many answers you wrote, your average overall and per paper, directives followed and slips, the weakest rubric lines, and every score card from that week.
- **Topics by Mains score:** grouped by subject, weakest subject first. Open a subject to see its topics, and open a topic to see every score card on it, each with an **Open the report** link.
- **Repairs:** a low answer (under 25%) opens the usual "rebuild the answer" repair. An answer from 25% to 40% that has a rubric opens a short repair for its weakest line, using the evaluator's first fix.

### 10.5a Prelims answers: answer sheet, strengths and weaknesses

Each review paper comes with an **answer key** (saved by the morning run next to the PDFs). Every question in it already carries the topic it was written for and its format (how many statements, Statement-I/II, pair matching…), so you never tag anything yourself.

1. Sit the paper from the PDF.
2. Open **Prelims Answers** (or **Mark your Prelims answers** on the Reviews page) and tap **Mark <date>**.
3. Tap the letter you marked for each question; leave **–** for a blank. Taps are kept on the device until you save, so you can stop halfway.
4. Tap **Check against the key and save**. You get your marks (+2 right, −⅔ wrong).

What happens to the result: each topic's own questions become that topic's Prelims result for the paper, exactly as if you had typed attempted / correct / wrong on the Reviews page (a revision due within 3 days is counted; otherwise it is practice). Cross-topic questions count only on the Prelims page. **Remove** on a marked paper takes it all back.

The page shows your net score (recent papers count more), weak and strong **topic × question type** spots, results by format, difficulty, current affairs and NOT-stems, each topic with the traps you fell for, and your recent wrong answers. Every review paper then adds a **Strengthen** section: extra questions on your weakest topic × question type spots, aimed at those traps. A paper made in chat can be marked too: **Paste an answer key** and paste its answer-key.json.

### 10.6 Topic links and the eagle view

UPSC loves questions that join two subjects (federalism and fiscal transfers, climate change and food security). So every one of the 311 topics now has **related topics**: about 2,100 links in all, mostly across subjects.

- **On each topic:** topic details → **Related topics**, grouped by subject, other subjects first. Hover a link to see why it is there: it was named in the topic architecture, UPSC asked the two together in one question, or they share a cross-subject theme. Remove a link with **×**, or add your own with **Link another topic**. Your own links are never removed by an update.
- **Topic Links page (eagle view):** a subject × subject grid. Each cell shows how many links join the two subjects; darker means more. Click a cell to see the actual topic pairs. Below it are **162 themes** that cut across subjects (search them, e.g. "water", "federalism"), each with its topics.
- **How to use it:** when you finish a topic, glance at its related topics and add one line to your OneNote page connecting them. At R15, use a link for your "so what" example.
- **In review papers:** the cross-topic questions pair related topics first, then topics from different subjects, then different chapters.

### 10.7 Cheat Sheets

A fixed reference page (it doesn't change with your progress), with its own contents list and search:

- **The exam habit:** circle the directive, underline the qualifiers, count the parts of the question.
- **The four answer shapes:** *Describe* = facts; *Analyse* = parts and links; *Judge* = both sides plus a verdict; *Compare* = a table. One table per shape lists each directive word, what it asks and how to write it.
- **The two traps:** no directive word means *critically examine*; two directive words mean separate headings with roughly equal words.
- **Answer structure:** introduction types, body patterns, value additions, conclusion types, and a **GS4 case-study skeleton**.
- **Prelims:** every MCQ format UPSC uses, how to attack each, trap words, classic swaps, and the maths of negative marking.

Keep it open when you check a review paper or read an evaluator report.

---

## 11. Tests, mocks and CSAT

### 11.1 Recording a test

**Tests & Errors → Record a mock test** is for full papers from a test series: Prelims and CSAT mocks, full GS papers, essays and sectionals. Enter the type, date, score and maximum, minutes, number of answers written (leave *auto* for full papers), the paper for sectionals, and the mistakes; each mistake becomes a 15-minute repair. Delete a test to remove its repairs too.

**Single Mains answers don't go here.** Import them on **Mains Answers** (§10.5). The old "Answer practice" type is gone from the form; old entries of that type still show in the history.

### 11.2 Answer counting

Answers are counted per paper (GS1–4, Sociology I/II, Essay) from:

- R7, R30 and alternate maintenance revisions of Mains topics, and
- tests: a full GS paper adds 20, a Sociology paper 5, an essay 1, sectionals what you enter.

**Mains-ready targets by 31 Dec 2027** (Roadmap): 6 full GS papers, 6 essays, 3 full Sociology papers, about 600 timed answers. Have at least one answer a week reviewed by a mentor, test series or peer from July 2027.

### 11.3 CSAT

CSAT is qualifying at 33%, but failing it ends the attempt. In the tracker it is **its own lane**, not a subject with topics: you won't see CSAT on the Subjects page or the PYQ Map. Instead it shows up as time blocks: **CSAT practice** in the Sunday sectionals from March 2028, and **CSAT papers** in the lock month (weekends at 2:30, plus Tuesday and Thursday). Record every CSAT paper in **Tests & Errors** as a CSAT test. After the diagnostic:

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

1. Read the **UPSC Key** and the day's **Knowledge Nugget** (about 45 minutes together).
2. For anything useful, attach it to its topic. The quickest way is the **UPSC Essentials inbox** (§12.6): the article is usually already there and added to its topics automatically. Otherwise:
   - from the topic: open the topic → **+ CA link** → paste the link, optionally add what it adds; or
   - from **Current Affairs**: paste the link, search and add one or more topics, **Save**.
3. **Saturday (1 hour):** add the best of the week's links to the Mains points of your notes.
4. February: Budget and Economic Survey go to the Economy topics.

### 12.3 It comes back at revision time

Every revision item on **Today** shows 📰 *n* when its topic has news links. Open the topic to see them — at R15 and the maintenance revisions, use them to update your notes. That way each topic has its current affairs ready when you revise it.

Example — link: the UPSC Key article on the Supreme Court's timeline for governors' assent; topics: *Governor*, *Centre-State Relations - Legislative*; note: *deemed timelines for assent*.

### 12.4 The CA Trends page

Every Prelims and Mains question from 2016 to 2026 (except Essay topics) carries a **CA level**:
- **static**: answerable from books alone;
- **static in news**: a static fact or concept that UPSC picked because it was in the news (a body after a judgment, a treaty after a summit);
- **pure CA**: a fact you could only know from the news (a new scheme's features, a summit's host).

Questions with a news link also carry the **hook** (the news), its **year** and its **type** (scheme, report or index, judgment, law or bill, summit or treaty, S&T, species or place, economic data, international or national event).

The page shows:
- the **CA share by year**, for Prelims and Mains, split by level;
- a **subject × year grid**;
- the **types of news** UPSC uses;
- the **lag**: how old the news usually is on exam day (mostly about a year, rarely more than 2);
- a **topic table** with each topic's CA weight next to how many CA links you have saved on it. A high-weight topic with no links is a gap to fill.

Overall, about **25% of Prelims** questions and **11% of Mains** questions are tied to news. In Prelims, most of those are static in news. The tags were made from the question text, so treat a hook year as approximate.

### 12.5 Current affairs in review papers

Review papers mix in questions with a news angle on this schedule:

| Phase | When | Prelims | Mains | Which topics |
| --- | --- | --- | --- | --- |
| Locked | before current affairs opens | none | none | — |
| Early | from the opening to 30 Jun 2027 | 10% | 15% | topics at R30 or later |
| Build | Jul–Dec 2027 | 20% | 30% | topics from R7 on |
| Exam year | Jan 2028 to Prelims | UPSC's own share over the last three papers (about 27% now) | 40% | topics from R7 on |
| Mains sprint | after Prelims | — | 50% | topics from R7 on |

- Topics UPSC often ties to news (high **CA weight**) get these questions first.
- On the Reviews page, the question plan says which phase you are in. A **CA** chip marks the topics and Mains questions that carry the news angle.
- The question framer builds each one from your own CA links first, then from a web search of official sources. The answer key gives the news item's source and date. If it can't verify a development, it writes a static question instead.

### 12.6 The UPSC Essentials inbox

Every **Sunday morning** a scheduled task reads the public article list of Indian Express **UPSC Essentials** (the section's RSS feed: titles, links and dates only, never the paid text). It suggests up to five of your topics for each article and saves the list to GitHub, next to your backup. The tracker shows it:

- **Current Affairs → UPSC Essentials inbox:** one month at a time, filtered to *Key, Nuggets, Specials* (the default), *Quizzes and Mains practice*, *Weekly quiz and Top 20*, or everything. Each article has **Add** (it becomes a CA link on the suggested topics, dated the day it was published), **Change topics** (fills the *Add to a topic* form so you can pick the topics and write a note) and **Dismiss**.
- **Topic pages:** under *Current-affairs links*, the articles suggested for that topic, with the same buttons.
- **Today:** an **IE n** chip on the topic you are learning (optional reading: most Nuggets are half static background), and, once current affairs is open, on revision items too. Click it to open the topic.

**Automatic adding (on by default).** You don't have to press **Add**. The next time you open the tracker after the Sunday run, every article that came with suggested topics becomes a CA link on those topics by itself, dated the day it was published. So the articles show up under each topic's *Current-affairs links*, in the 📰 count, on the CA Trends page and in review papers without any clicks. News that no topic fitted is added too, under **Miscellaneous** (a CA link with no topic: type *miscellaneous* in the CA list's search to see them; you can re-add one with topics from the inbox's *Change topics* form if you later find where it belongs). What stays in the inbox is only the quizzes, Top 20 and weekly quiz, which are links to open, not notes. If an automatic link is wrong, delete it: it is marked dismissed and won't come back. Turn this off in **Settings → Current affairs** to go back to adding and dismissing each article yourself; then suggestions don't count anywhere until you add them, and deleting a link from the inbox puts the article back in the inbox.

**Reading them.** Each CA link shows its series (hover the label for what it is) and a **☐ Read** box. Opening the link ticks it read; click the box to tick or untick by hand. The Current Affairs list shows *Unread* by default, and each topic page says how many of its links are unread. **Current Affairs → What are these?** explains every series (UPSC Key, Knowledge Nugget, Specials, Mains practice, quizzes…).

**While current affairs is locked you don't need to touch it.** It just fills up, so that when current affairs opens the months you catch up on from the magazine are already sorted by topic: read the month's magazine, and use each topic's links to look up what the magazine flagged.

What can't be automated: reading the articles (the UPSC Key and the magazine are for subscribers, so you read them signed in), downloading the magazine, and judging what is worth keeping. If indianexpress.com can't be reached one Sunday, the task says so and the next run catches up: the feed goes back about seven weeks.

### 12.7 Optional Indian Express quizzes

Indian Express publishes a 5-question Polity quiz on Tuesday evenings and an Economy quiz on Thursday evenings. Once you have started Polity (or Economy), Today shows an **Optional** card on **Wednesday** (Polity) or **Friday** (Economy) linking to it, about 10 minutes. It is outside the plan: skip it on a heavy day. Turn it off in **Settings → Current affairs**.

---

## 13. Subjects, budgets and pace

### 13.1 Reading a subject card

- **Learned** — topics finished / total.
- **Budget** — hours used of the subject's budget (bar turns red when over).
- **Guide** — budget ÷ topics: the depth to aim for per topic.
- **Target** — when the first pass should be complete.
- **Health bar** — green / amber / red share of learned topics.

### 13.2 Why budgets instead of estimates

Nobody can know in advance how long a topic will take, and adding up 311 guesses inflates the total. Expert figures like "~2,200 hours is enough" work because each subject gets a **share** and the scope is kept inside it: one standard source, the micro-partition, no extra PDFs. So the tracker never asks for a per-topic estimate. After you finish **3 topics in a subject**, its forecast switches from the budget guide to your **real average**.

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

### 13.5 All 14 subjects (311 topics)

The seven remaining GS subjects were **added for you** in December 2026 from the topic architectures, with their topics, layers, bounded sources, budgets, targets and papers. Nothing about your first seven subjects or your progress changed. If you delete one of these subjects later, it is not added back.

**2028 books and syllabus (December 2026).** Every subject now shows the books from your final 2028 resource map, with the hours and the layers each book is for. Where a subject has parts (Geography, Ancient and Medieval with Culture, World and Post-independence, Internal Security), each part has its own main book. Topic pages have a **Syllabus notes** section: a **2028 addition** is a syllabus point to study under that topic, and a **2028 correction** is a fact that changed since the older architecture document. Page numbers point to the `_2028` documents. Topics, budgets, dates and your progress did not change.

| Stream | Order | Subject | Topics | Budget | Paper | Target | Mains-ready gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GS Core | 1–5 | Polity, Economy, Geography, Environment, Modern History | (from the start) | | | | |
| GS Core | 6 | International Relations | 15 | 40 h | GS 2 | 25 Oct 2027 | yes |
| GS Core | 7 | Ancient, Medieval History and Art & Culture | 25 | 90 h | GS 1 | 3 Jan 2028 | no |
| GS Core | 8 | Science & Technology | 14 | 40 h | GS 3 | 31 Jan 2028 | no |
| Stream 2 | 1–2 | Sociology I, Sociology II | (from the start) | | | | |
| Stream 2 | 3 | Indian Society and Social Justice | 11 | 35 h | GS 1 | 31 Oct 2027 | yes |
| Stream 2 | 4 | Ethics, Integrity and Aptitude | 16 | 60 h | GS 4 | 31 Dec 2027 | yes |
| Stream 2 | 5 | Internal Security and Disaster Management | 9 | 30 h | GS 3 | 29 Jan 2028 | no |
| Stream 2 | 6 | World History and Post-Independence India | 10 | 35 h | GS 1 | 4 Mar 2028 | no |

**CSAT** and **Essay** are not subjects: they are lanes in the plan (§11.3, §10.1).

**What it did to the plan** (checked on your data when they were added): the learning budget grew from 735 h to about 1,065 h, against about 1,325 h available. With the 3 January 2027 start and the extra GS Core hours, learning is projected to finish around 8 Jan 2028 (cutoff 20 Mar 2028), and the Mains-ready gate around 20 Nov 2027 (gate 31 Dec 2027). Keep an eye on **Roadmap → Capacity**: *budgets fit* must stay green.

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
| **P0 Setup** | until 31 Dec 2026 | nothing planned from 27 Dec (off days) | setup checklist, CSAT diagnostic |
| **P1 Foundation** | 1 Jan – 30 Jun 2027 | Sunday: MCQs + answers | Polity → Economy → Geography; Sociology I → II; timed answers from March |
| **P2 Mains build** | 1 Jul – 31 Dec 2027 | 4-week Sunday cycle; 50:50 streams (since February) | Geography → Environment → Modern History → IR; Sociology II → Society → Ethics; full papers, essays |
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
4. **Mains Answers:** is the streak alive? any directive slip repeating?
5. **Settings → Download backup.**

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
| Reviews folder link | — | your **UPSC Reviews** folder on Google Drive, linked on the Reviews page (the paper links themselves come from the scheduled task) |
| Sunday reserved hours | 1.5 | taken out of Sunday first; nothing from the tracker goes in it. What's left keeps the test/mock first, then essay, post-mortem, error log, learning, buffer. 0 = no reserved block |
| Saturday reserved hours | 0 | an optional block every Saturday, taken out of learning first. On a monthly or quarterly review Saturday the larger of this and the review hours applies. Every Saturday hour costs about 1 hour of learning a week: 2 h pushes the Mains-ready gate past 31 Dec 2027 |
| Reset week every N weeks | 10 | 0 turns reset weeks off |
| Prelims / Mains | your dates | every derived date reflows |
| Dates are provisional | on | shows a reminder on the Dashboard |
| Paper A language | — | for your records |
| Extra GS Core hours (Wed & Fri) | 3, from 3 Jan 2027 | on top of weekday hours; waiting GS revisions first, then GS learning; until the learning cutoff |
| Study only this subject | Polity, until 31 Jan 2027 | all learning blocks go to this subject until that day; the other stream waits |
| Daily practice minutes | 20, from 3 Jan 2027 | one Mains answer and a few MCQs, on top of the day's hours; until the Hard Lock |
| Foundation starts | 3 Jan 2027 | start of P1 and of the reset-week count |
| Phase 1 ends | 30 Jun 2027 | P1 → P2 (Sunday rotation changes) |
| Mains-ready gate | 31 Dec 2027 | P2 → P3; the gate date |
| 50:50 split from | 1 Feb 2027 | Saturday alternates between streams |
| Free days before Prelims | 31 | Hard Lock = Prelims − this |
| Cutoff before lock | 30 | learning cutoff = Hard Lock − this |
| Backlog guard (days late) | 7 | recovery mode when an R-stage is this many days late |
| Current affairs: gate subjects | Polity, Economy | daily current affairs opens the day after all of these are learned |
| Current affairs: latest start | 1 Jul 2027 | opens on this date even if the gate subjects are not finished |
| Hours per monthly magazine | 3 | sizes the Saturday catch-up |
| Optional Indian Express quizzes | on | Wednesday Polity / Friday Economy quiz card on Today, once you have started that subject |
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

**Today says "Backup problem" and I can't save.** The app couldn't read your backup from GitHub when it started, so it refuses to save rather than overwrite it. Wait a minute and refresh; it retries every 20 seconds. If it stays, check `GITHUB_TOKEN`, `GITHUB_REPO` and `GITHUB_BRANCH` on Render.

**The Reviews page has no paper for this weekend.** The papers appear after the 2:59 AM IST run on a review day. Weekly papers are on Sundays; Saturday papers come only on monthly and quarterly weekends. If a review day's paper is still missing in the morning, open your **UPSC Reviews** folder on Google Drive, or ask Claude to check the scheduled task.

**The Mains import says "That isn't valid JSON" or "no score.awarded".** Paste the whole **…-tracker.json**, from the first `{` to the last `}`. A PDF, a screenshot or part of the file won't work.

**There is no paper this weekend.** You learned or revised nothing in the review window, so the run skipped it. Papers only cover topics you are studying.

**Where do I see CSAT?** CSAT has no topics, so it isn't on Subjects or the PYQ Map. It appears as CSAT blocks on Today in its phases, and you record papers in Tests & Errors (§11.3).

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
| **Reserved block** | Sunday's 1 h 30 that the tracker never fills: check the review paper, fix notes, then your own time |
| **Review paper** | The weekend question paper and answer key built from what you studied, made at 2:59 AM IST and linked on the Reviews page |
| **Maintenance paper / warm-up paper** | A review paper for a week with nothing new: earlier topics (maintenance) or real PYQs on upcoming topics (warm-up) |
| **PYQ weight** | High, medium or low: how often UPSC asks a topic, with recent years counting double |
| **Lane** | A kind of time block in the day's plan (learning, revision, CSAT, essay, current affairs…). CSAT and Essay are lanes, not subjects |
| **Related topic / theme** | A topic linked to another (often in a different subject); a theme is a group of linked topics across subjects |
| **Score card** | One evaluated Mains answer saved on its topic, with marks, the seven rubric lines and the directive check |
| **Directive / directive slip** | The command word of a Mains question (discuss, critically examine…); a slip is when the answer reads like a different directive |
| **Tracker JSON** | The small `…-tracker.json` file from the Mains evaluator: the only file you import |
