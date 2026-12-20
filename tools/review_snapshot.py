"""Print the review snapshot (progress + question plan) for a date as JSON.

Usage: python tools/review_snapshot.py --data data/tracker_data.json [--date YYYY-MM-DD] [--cycle weekly]
Exits with {"cycle": null} when no review falls on the date (unless --cycle forces one).
Also gives {"cycle": null} when nothing was learned or revised in the window, so the scheduled run
makes no paper: kishore wants papers only on topics he is studying, never maintenance or PYQ warm-up
papers on idle weeks. Pass --cycle (or --allow-idle) to get such a paper anyway.
Used by the scheduled question-framer run; the app shows the same snapshot on the Reviews page.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import engine  # noqa: E402
import review  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--date", default=engine.today_ist())
    parser.add_argument("--cycle", choices=review.CYCLES)
    parser.add_argument("--part", choices=("prelims", "mains", "both"))
    parser.add_argument("--allow-idle", action="store_true",
                        help="keep the maintenance / PYQ warm-up plan when nothing was studied in the window")
    parser.add_argument("--out", help="also save the snapshot here, for render_pdf.py --snapshot")
    args = parser.parse_args()
    with open(args.data, encoding="utf-8") as handle:
        data = json.load(handle)
    engine.migrate(data)
    info = None
    if args.cycle:
        default_part = "both" if args.cycle in ("weekly", "biweekly") else "prelims"
        found = review.review_cycle(args.date, engine.settings_of(data)) or {}
        info = {"cycle": args.cycle, "part": args.part or default_part,
                "saturday": found.get("saturday") or engine.add_days(args.date, -((engine.d(args.date).weekday() - 5) % 7))}
    snap = review.snapshot(data, args.date, info)
    if snap.get("cycle") and not (args.cycle or args.allow_idle) and snap["questionPlan"].get("mode") != "progress":
        snap = {"date": snap["date"], "cycle": None, "skippedCycle": snap["cycle"],
                "skipped": "no topics learned or revised in the review window, so no paper"}
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(snap, handle, indent=2, ensure_ascii=False)
    json.dump(snap, sys.stdout, indent=2, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
