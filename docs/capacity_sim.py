"""Capacity simulation behind docs/STRATEGY_2028.md (day-level, greedy).

Usage: python docs/capacity_sim.py [reset_every_weeks=8] [estimate_scale=1.0]
Recommended run: python docs/capacity_sim.py 10 1.0   (estimate_scale 1.15 = 15% budget overrun)
Inputs are top-down SUBJECT BUDGETS (hours), not per-topic estimates.
Subjects marked * are placeholders not yet in the tracker.

Assumptions (all tunable at top):
- Weekday 4h, Saturday 8h, Sunday 8h (16h/weekend)
- Every 8th week is a Reset week: no new learning
- Lean topic lifecycle: R1, R3, R7, R15, R30, then maintenance M (adaptive, ~60/120/90...)
"""
import sys
from datetime import date, timedelta
from collections import defaultdict

START = date(2026, 12, 7)
PRELIMS = date(2028, 5, 28)          # provisional (last Sunday of May)
HARD_LOCK = PRELIMS - timedelta(days=31)   # 1 month idle-free
LEARN_CUTOFF = HARD_LOCK - timedelta(days=30)  # last prelims topic must start R-cycle by here

RESET_EVERY = int(sys.argv[1]) if len(sys.argv) > 1 else 8
SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0   # learning-estimate multiplier

# Weekly template -> per-day lane hours
WEEKDAY = {"learn": 2.75, "rev": 0.5, "ca": 0.75}
SAT = {"learn": 4.0, "rev": 3.0, "ca": 1.0}
SUN = {"learn": 2.0, "test": 4.0, "buffer": 2.0}
RESET_WEEKDAY = {"rev": 1.0, "ca": 0.75}
RESET_SAT = dict(SAT)
RESET_SUN = dict(SUN)

GS = [  # GS CORE stream; learning split 12.25:7.5 until Aug 2027, 50:50 from Sep 2027 # (integrated Prelims+Mains): analytical first, fact-heavy last
    ("Polity", 57, 120/57), ("Economy", 37, 110/37), ("Geography", 35, 110/35),
    ("Environment", 21, 60/21), ("Modern History", 22, 65/22), ("IR*", 12, 40/12),
    ("Ancient+Medieval+Art&Culture*", 30, 90/30), ("Science & Tech*", 15, 40/15),
]
OPT = [  # STREAM 2: Optional, then GS Mains specials
    ("Sociology P1", 18, 150/18), ("Sociology P2", 21, 120/21),
    ("Society+Social Justice*", 12, 35/12), ("Ethics GS4*", 16, 60/16),
    ("Security+Disaster Mgmt*", 10, 30/10), ("World+Post-Indep History*", 10, 35/10),
]
GS_SHARE = 12.25 / 19.75  # Prelims stream share of learning lane

STAGES = [("R1", 1, .12, .33, .75), ("R3", 3, .05, .17, .33), ("R7", 7, .10, .33, .60),
          ("R15", 15, .05, .17, .33), ("R30", 30, .07, .25, .50)]
M_GAPS = [30, 60, 90]  # after R30: +30 (=D60), +60 (=D120), then every 90


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def queue(subjects):
    out = []
    for name, n, h in subjects:
        out += [[name, h * SCALE] for _ in range(n)]
    return out


gsq, opq = queue(GS), queue(OPT)
due = defaultdict(list)   # date -> list of [topic_hours, stage_idx, subject]
backlog = []              # overdue revision items
finish = {}
cur = {"gs": None, "opt": None}
day = START
stats = defaultdict(float)
max_backlog = 0
retrievals = defaultdict(int)
weekly_rev = defaultdict(float)
learned_at = {}

def schedule_after(d, hours, idx, subj, key):
    if idx < len(STAGES):
        gap = STAGES[idx][1] - (STAGES[idx - 1][1] if idx else 0)
    else:
        m = idx - len(STAGES)
        gap = M_GAPS[min(m, len(M_GAPS) - 1)]
    nd = d + timedelta(days=gap)
    if nd < HARD_LOCK:
        due[nd].append([hours, idx, subj, key])

uid = 0
while day < HARD_LOCK:
    week = (day - START).days // 7
    reset = RESET_EVERY and (week + 1) % RESET_EVERY == 0
    wd = day.weekday()
    tpl = (RESET_SUN if wd == 6 else RESET_SAT if wd == 5 else RESET_WEEKDAY) if reset else \
          (SUN if wd == 6 else SAT if wd == 5 else WEEKDAY)
    pool = dict(tpl)
    backlog += due.pop(day, [])
    # revision: rev -> buffer -> test (tests serve maintenance items only)
    remaining = []
    for item in sorted(backlog, key=lambda it: it[1]):
        h, idx, subj, key = item
        cost = clamp(h * STAGES[idx][2], STAGES[idx][3], STAGES[idx][4]) if idx < len(STAGES) else clamp(h * .05, .17, .33)
        lanes = ["rev", "buffer"] + (["test"] if idx >= len(STAGES) else [])
        paid = False
        for lane in lanes:
            if pool.get(lane, 0) >= cost - 1e-9:
                pool[lane] -= cost; paid = True; break
        if paid:
            stats["revision"] += cost; weekly_rev[week] += cost
            retrievals[key] += 1
            schedule_after(day, h, idx + 1, subj, key)
        else:
            remaining.append(item)
    backlog = remaining
    max_backlog = max(max_backlog, len(backlog))
    guard = len(backlog) > 12   # backlog guard: learning lane pays revision first
    if guard:
        rem = []
        for item in backlog:
            h, idx, subj, key = item
            cost = clamp(h * STAGES[idx][2], STAGES[idx][3], STAGES[idx][4]) if idx < len(STAGES) else clamp(h * .05, .17, .33)
            if pool.get("learn", 0) >= cost:
                pool["learn"] -= cost; stats["revision"] += cost; stats["guard"] += cost
                retrievals[key] += 1
                schedule_after(day, h, idx + 1, subj, key)
            else:
                rem.append(item)
        backlog = rem
    # learning: GS and Optional lanes; idle lane donates to the other
    learn = pool.get("learn", 0)
    active = [s for s, q in (("gs", gsq), ("opt", opq)) if cur[s] or q]
    for s in ("gs", "opt"):
        q = gsq if s == "gs" else opq
        if s not in active:
            continue
        gsh = 0.5 if day >= date(2027, 9, 1) else GS_SHARE
        share = learn if len(active) == 1 else learn * (gsh if s == "gs" else 1 - gsh)
        while share > 1e-9 and (cur[s] or q):
            if not cur[s]:
                cur[s] = q.pop(0) + [uid]; uid += 1
            spend = min(share, cur[s][1])
            cur[s][1] -= spend; share -= spend; stats["learning"] += spend
            if cur[s][1] <= 1e-9:
                name = cur[s][0]
                orig = next(h for n, _, h in GS + OPT if n == name) * SCALE
                key = cur[s][2]
                learned_at[key] = (day, name)
                schedule_after(day, orig, 0, name, key)
                finish[name] = day
                cur[s] = None
    stats["ca"] += pool.get("ca", 0) if "ca" in tpl else 0
    stats["buffer_free"] += pool.get("buffer", 0)
    stats["test_free"] += pool.get("test", 0)
    day += timedelta(days=1)

print(f"Reset every {RESET_EVERY} wks | estimate scale x{SCALE}")
print(f"Window {START} -> hard lock {HARD_LOCK} (prelims {PRELIMS}); learning cutoff {LEARN_CUTOFF}")
for name, *_ in GS + OPT:
    f = finish.get(name)
    flag = "" if f and f <= LEARN_CUTOFF else "  <-- LATE" if f else "  <-- NOT FINISHED"
    print(f"  {name:32s} first pass done {f}{flag}")
left = sum(h for _, h in gsq + opq) + sum(c[1] for c in cur.values() if c)
print(f"Unfinished learning at lock: {left:.0f}h")
print({k: round(v) for k, v in stats.items()}, "max backlog items", max_backlog)
peak = max(weekly_rev.values())
print(f"Peak weekly revision {peak:.1f}h; avg {sum(weekly_rev.values())/len(weekly_rev):.1f}h")
# retrievals before lock, by learn month
bym = defaultdict(list)
for k, (d, n) in learned_at.items():
    bym[d.strftime('%Y-%m')].append(retrievals[k])
print("Avg retrievals before hard-lock by learning month:", {m: round(sum(v)/len(v), 1) for m, v in sorted(bym.items())})
