import json
import os
import subprocess
import sys
import tempfile
import unittest

import engine
import review
from test_engine import seed

HERE = os.path.dirname(os.path.abspath(__file__))


def learn(data, subject_id, index, day, retrievals=(), hours=3):
    subject = next(s for s in data["subjects"] if s["id"] == subject_id)
    topic = subject["topics"][index]
    topic.update(status="learned", completionDate=day)
    topic["retrievals"] = [{"id": f"{topic['id']}-{k}", "date": d, "score": score, "seq": k}
                           for k, (d, score) in enumerate(retrievals)]
    data["studyLogs"].append({"id": topic["id"] + "-log", "topicId": topic["id"], "date": day, "hours": hours, "kind": "learning"})
    return topic


class CycleTests(unittest.TestCase):
    def setUp(self):
        self.settings = engine.settings_of(seed())

    def cycle(self, day):
        found = review.review_cycle(day, self.settings)
        return (found["cycle"], found["part"]) if found else None

    def test_calendar(self):
        self.assertIsNone(self.cycle("2026-12-06"))                 # before the start
        self.assertEqual(self.cycle("2026-12-13"), ("weekly", "both"))
        self.assertEqual(self.cycle("2026-12-20"), ("biweekly", "both"))
        self.assertIsNone(self.cycle("2026-12-19"))                 # ordinary Saturday
        # Under 6 weeks after the start: no quarterly yet, the weekend stays normal.
        self.assertIsNone(self.cycle("2026-12-26"))
        self.assertEqual(self.cycle("2026-12-27"), ("weekly", "both"))
        self.assertEqual(self.cycle("2027-03-27"), ("quarterly", "prelims"))
        self.assertEqual(self.cycle("2027-03-28"), ("quarterly", "mains"))
        self.assertEqual(self.cycle("2027-01-30"), ("monthly", "prelims"))
        self.assertEqual(self.cycle("2027-01-31"), ("monthly", "mains"))
        # Month ending on a Saturday: its Sunday falls in the next month but belongs to the monthly weekend.
        self.assertEqual(self.cycle("2027-07-31"), ("monthly", "prelims"))
        self.assertEqual(self.cycle("2027-08-01"), ("monthly", "mains"))
        self.assertIsNone(self.cycle("2028-04-30"))                 # after the Hard Lock: mocks take over
        self.assertEqual(review.next_review("2026-12-07", self.settings)["date"], "2026-12-13")
        # The minimum is a setting; 0 brings back the first quarterly on 26 Dec.
        self.assertEqual(review.review_cycle("2026-12-26", {**self.settings, "reviewMinWeeks": 0})["cycle"], "quarterly")

    def test_windows(self):
        self.assertEqual(review.review_window("2026-12-13", review.review_cycle("2026-12-13", self.settings)), ("2026-12-06", "2026-12-12"))
        self.assertEqual(review.review_window("2026-12-20", review.review_cycle("2026-12-20", self.settings)), ("2026-12-06", "2026-12-19"))
        self.assertEqual(review.review_window("2027-01-31", review.review_cycle("2027-01-31", self.settings)), ("2027-01-01", "2027-01-29"))
        self.assertEqual(review.review_window("2027-03-27", review.review_cycle("2027-03-27", self.settings)), ("2027-01-01", "2027-03-26"))


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.data = seed()
        learn(self.data, "polity", 0, "2026-12-08", [("2026-12-09", 80), ("2026-12-11", 45)])
        learn(self.data, "polity", 1, "2026-12-10", [("2026-12-11", 90)])
        learn(self.data, "sociology-1", 0, "2026-12-09", [("2026-12-10", 70)])
        learn(self.data, "polity", 2, "2026-11-20", [("2026-11-21", 80), ("2026-11-24", 80), ("2026-12-01", 85)])

    def test_weekly_snapshot_and_plan(self):
        snap = review.snapshot(self.data, "2026-12-13")
        self.assertEqual((snap["cycle"], snap["part"]), ("weekly", "both"))
        names = {t["id"] for t in snap["topics"]}
        self.assertEqual(names, {"polity-1-1", "polity-1-2", "sociology-1-1-1"})   # polity-1-3 had nothing this week
        self.assertEqual(snap["summary"]["learned"], 3)
        self.assertEqual(snap["summary"]["revisions"], 4)
        self.assertEqual(snap["summary"]["weakTopics"], ["Historical Background of the Constitution"])  # scored 45 at R3
        prelims = snap["questionPlan"]["prelims"]
        counts = {t["topicId"]: t["count"] for t in prelims["perTopic"]}
        # At least 30 MCQs per topic; the weak (and high-weight) topic gets the 45 cap.
        # Sociology is Mains-only: no MCQs. Only one subject is left for Prelims, so no cross-topic MCQs.
        self.assertEqual(counts, {"polity-1-1": 45, "polity-1-2": 30})
        self.assertEqual(prelims["crossTopic"]["count"], 0)
        self.assertEqual(prelims["total"], 75)
        mains = snap["questionPlan"]["mains"]
        self.assertEqual(mains["total"], 6)                              # 2 per topic
        self.assertEqual(sorted(i["topicIds"][0] for i in mains["items"]),
                         ["polity-1-1", "polity-1-1", "polity-1-2", "polity-1-2", "sociology-1-1-1", "sociology-1-1-1"])
        self.assertTrue(all(i["marks"] == 10 for i in mains["items"]))   # new topics get 10-markers
        time = snap["questionPlan"]["time"]
        self.assertEqual(time["fixNotesMinutes"], 45)
        self.assertEqual(time["sitMinutes"], round(75 * 1.2 + 6 * 7))

    def test_mains_only_topics_get_no_mcqs(self):
        card = lambda i, sub, exam: {"id": f"{sub}-{i}", "name": f"T{i}", "subjectId": sub, "subjectName": sub, "learnedOn": "2026-12-01",
                                     "weak": False, "tier": "new", "examType": exam, "paper": "GS2", "pyq": {}, "relatedTopicIds": []}
        cards = [card(1, "polity", "both"), card(2, "economy", "both"), card(3, "sociology-1", "mains")]
        for cycle in ("weekly", "biweekly", "monthly", "quarterly"):
            plan = review.question_plan(cycle, "both", cards, [])
            ids = {x["topicId"] for x in plan["prelims"]["perTopic"]}
            self.assertNotIn("sociology-1-3", ids)
            for pair in plan["prelims"]["crossTopic"]["pairs"]:
                self.assertNotIn("sociology-1-3", pair["topics"])
            self.assertIn("sociology-1-3", {t for i in plan["mains"]["items"] for t in i["topicIds"]})
        weekly = review.question_plan("weekly", "both", cards, [])
        self.assertEqual((weekly["prelims"]["total"], weekly["mains"]["total"]), (66, 6))   # 30 + 30 + 10% cross; 2 Mains each
        self.assertIsNone(review.question_plan("weekly", "both", [cards[2]], [])["prelims"])

    def test_monthly_keeps_its_totals(self):
        cards = [{"id": f"t{i}", "name": f"T{i}", "subjectId": "polity", "subjectName": "Polity", "learnedOn": "2026-12-01",
                  "weak": False, "tier": "new", "examType": "both", "paper": "GS2", "pyq": {}, "relatedTopicIds": []}
                 for i in range(3)]
        plan = review.question_plan("monthly", "both", cards, [])
        self.assertEqual(plan["prelims"]["total"], 30)                   # 3 x 10, the monthly rule
        self.assertEqual(plan["mains"]["total"], 6)

    def test_quarterly_uses_everything_learned(self):
        self.data["settings"]["reviewMinWeeks"] = 0
        snap = review.snapshot(self.data, "2026-12-26")
        self.assertEqual((snap["cycle"], snap["part"]), ("quarterly", "prelims"))
        prelims = snap["questionPlan"]["prelims"]
        self.assertEqual(prelims["total"], 50)                           # quarterly minimum
        self.assertIsNone(snap["questionPlan"]["mains"])                 # Saturday is the Prelims paper
        sunday = review.snapshot(self.data, "2026-12-27")
        self.assertIsNone(sunday["questionPlan"]["prelims"])
        self.assertEqual(sunday["questionPlan"]["mains"]["total"], 8)    # 4 learned topics x 2

    def test_empty_week_gets_pyq_warmup(self):
        snap = review.snapshot(seed(), "2026-12-13")
        self.assertEqual(snap["topics"], [])
        self.assertTrue(snap["summary"]["noProgress"])
        plan = snap["questionPlan"]
        self.assertEqual(plan["mode"], "pyq-warmup")
        self.assertEqual(plan["prelims"]["total"], 15)
        self.assertEqual(len(set(plan["prelims"]["pyqIds"])), 15)
        streams = {c["stream"] for c in snap["fallbackTopics"]}
        self.assertEqual(streams, {"gs", "s2"})
        self.assertTrue(all(i["pyqId"] for i in plan["mains"]["items"]))
        self.assertGreater(plan["time"]["totalMinutes"], 0)

    def test_no_progress_with_earlier_topics_revises_them(self):
        data = seed()
        topic = learn(data, "polity", 0, "2026-12-08", [("2026-12-09", 80)])
        snap = review.snapshot(data, "2027-01-10")                   # weekly, nothing touched since
        self.assertTrue(snap["summary"]["noProgress"])
        plan = snap["questionPlan"]
        self.assertEqual(plan["mode"], "maintenance")
        self.assertEqual(plan["prelims"]["total"], 5)              # no 15-question floor for one old topic
        self.assertEqual(plan["prelims"]["perTopic"][0]["topicId"], topic["id"])

    def test_no_review_day(self):
        self.assertIsNone(review.snapshot(self.data, "2026-12-15")["cycle"])

    def test_cli(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(self.data, handle)
        try:
            out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "review_snapshot.py"), "--data", handle.name,
                                  "--date", "2026-12-13"], capture_output=True, text=True, check=True).stdout
            self.assertEqual(json.loads(out)["cycle"], "weekly")
            out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "review_snapshot.py"), "--data", handle.name,
                                  "--date", "2026-12-15", "--cycle", "weekly"], capture_output=True, text=True, check=True).stdout
            self.assertEqual(json.loads(out)["cycle"], "weekly")
        finally:
            os.unlink(handle.name)


    def test_cli_skips_idle_week(self):
        # kishore wants papers only on topics he is studying: an idle week gives no paper from the CLI.
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as handle:
            json.dump(seed(), handle)
        try:
            cmd = [sys.executable, os.path.join(HERE, "tools", "review_snapshot.py"), "--data", handle.name, "--date", "2026-12-13"]
            out = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
            self.assertIsNone(out["cycle"])
            self.assertEqual(out["skippedCycle"], "weekly")
            out = json.loads(subprocess.run(cmd + ["--allow-idle"], capture_output=True, text=True, check=True).stdout)
            self.assertEqual(out["questionPlan"]["mode"], "pyq-warmup")
        finally:
            os.unlink(handle.name)


class CalendarTests(unittest.TestCase):
    def test_review_saturday_and_sunday(self):
        data = seed()
        plan = engine.build_plan(data, "2026-12-07", until="2027-02-01")
        sat = plan["days"]["2027-01-30"]
        self.assertEqual(sat["reservedMinutes"], 180)                   # monthly: 3 h from the last Saturday
        self.assertEqual(engine.day_lanes(data, "2027-01-30")["lanes"], {"learn": 120, "rev": 180})
        self.assertEqual(engine.day_lanes(data, "2026-12-26")["lanes"], {"learn": 300, "rev": 180})  # too early: normal
        self.assertEqual(engine.day_lanes(data, "2027-03-27")["lanes"], {"learn": 60, "rev": 180})   # quarterly: 4 h
        reserved = next(i for i in sat["items"] if i["lane"] == "reserved")
        self.assertEqual(reserved["title"], "Monthly review: Prelims paper")
        sunday = plan["days"]["2026-12-13"]
        test = next(i for i in sunday["items"] if i["lane"] == "test" and i["type"] == "fixed")
        self.assertEqual(test["title"], "Weekly review paper")
        self.assertEqual(test["review"], "weekly")
        self.assertIn("fix your OneNote pages", next(i for i in sunday["items"] if i["lane"] == "reserved")["steps"][0])
        self.assertEqual(next(i for i in plan["days"]["2027-01-31"]["items"] if i["lane"] == "test" and i["type"] == "fixed")["title"],
                         "Monthly review: Mains paper")
        # Turning the Saturday hours off restores the normal Saturday.
        data["settings"]["monthlyReviewHours"] = 0
        self.assertEqual(engine.day_lanes(data, "2027-01-30")["lanes"], {"learn": 300, "rev": 180})


class RenderTests(unittest.TestCase):
    def test_example_paper_renders(self):
        try:
            import reportlab  # noqa: F401
        except ImportError:
            self.skipTest("reportlab not installed")
        skill = os.path.join(HERE, ".claude", "skills", "upsc-question-framer")
        with tempfile.TemporaryDirectory() as out:
            result = subprocess.run([sys.executable, os.path.join(skill, "scripts", "render_pdf.py"),
                                     os.path.join(skill, "examples", "weekly-paper.json"), "--out-dir", out],
                                    capture_output=True, text=True, check=True)
            paths = result.stdout.splitlines()
            self.assertEqual([os.path.basename(x) for x in paths[:2]], ["2026-12-13-weekly-paper.pdf", "2026-12-13-weekly-answer-key.pdf"])
            for path in paths[:-1]:
                with open(path, "rb") as handle:
                    self.assertEqual(handle.read(5), b"%PDF-")
            # The tracker's answer sheet key: every MCQ with its topic, format and answer.
            with open(os.path.join(out, "answer-key.json"), encoding="utf-8") as handle:
                key = json.load(handle)
            self.assertEqual(len(key["questions"]), 12)
            self.assertTrue(all(x["topicIds"] and x["answer"] in "abcd" and x["format"] for x in key["questions"]))
            # A weekly paper is also split: date folder > subject > topic, plus one cross-topic folder.
            with open(os.path.join(out, "manifest.json"), encoding="utf-8") as handle:
                manifest = json.load(handle)
            self.assertEqual(manifest["dateFolder"], "2026-12-13 Weekly review")
            folders = {tuple(f["folder"]): f for f in manifest["folders"]}
            self.assertEqual(list(folders), [("Polity and Governance", "Historical Background of the Constitution"),
                                             ("Polity and Governance", "Preamble of the Constitution"),
                                             ("Sociology Paper I", "Modernity & the Emergence of Sociology"),
                                             ("Cross-topic and cross-subject",)])
            preamble = folders[("Polity and Governance", "Preamble of the Constitution")]
            self.assertEqual((preamble["group"], preamble["topicIds"], preamble["prelims"], preamble["mains"]),
                             ("topic", ["polity-1-2"], 3, 1))
            cross = folders[("Cross-topic and cross-subject",)]
            self.assertEqual((cross["group"], cross["prelims"], cross["mains"]), ("cross", 2, 0))
            sociology = folders[("Sociology Paper I", "Modernity & the Emergence of Sociology")]
            self.assertEqual((sociology["prelims"], sociology["mains"]), (0, 1))   # Mains-only subject
            # Every question lands in exactly one folder.
            self.assertEqual(sum(f["prelims"] for f in manifest["folders"]), 12)
            self.assertEqual(sum(f["mains"] for f in manifest["folders"]), 3)
            for folder in manifest["folders"]:
                self.assertEqual([f["title"] for f in folder["files"]], ["Question paper", "Answer key"])
                for item in folder["files"]:
                    self.assertTrue(os.path.exists(item["path"]))
                    self.assertTrue(item["driveName"].startswith("2026-12-13 Weekly review - "))

    def test_monthly_paper_is_not_split(self):
        try:
            import reportlab  # noqa: F401
        except ImportError:
            self.skipTest("reportlab not installed")
        skill = os.path.join(HERE, ".claude", "skills", "upsc-question-framer")
        with open(os.path.join(skill, "examples", "weekly-paper.json"), encoding="utf-8") as handle:
            paper = json.load(handle)
        with tempfile.TemporaryDirectory() as out:
            source = os.path.join(out, "monthly.json")
            with open(source, "w", encoding="utf-8") as handle:
                json.dump(dict(paper, cycle="monthly"), handle)
            result = subprocess.run([sys.executable, os.path.join(skill, "scripts", "render_pdf.py"), source, "--out-dir", out],
                                    capture_output=True, text=True, check=True)
            self.assertEqual(len(result.stdout.split()), 2)
            self.assertFalse(os.path.exists(os.path.join(out, "manifest.json")))

    def test_example_paper_is_balanced(self):
        with open(os.path.join(HERE, ".claude", "skills", "upsc-question-framer", "examples", "weekly-paper.json"), encoding="utf-8") as handle:
            paper = json.load(handle)
        answers = [q["answer"] for q in paper["prelims"]]
        self.assertTrue(all(answers.count(letter) <= 0.35 * len(answers) for letter in "abcd"))


    def test_warmup_paper_skips_the_format_mix_check(self):
        sys.path.insert(0, os.path.join(HERE, ".claude", "skills", "upsc-question-framer", "scripts"))
        try:
            import render_pdf
        except ImportError:
            self.skipTest("reportlab not installed")
        finally:
            sys.path.pop(0)
        mcq = {"options": ["w", "x", "y", "z"], "answer": "a", "format": "direct"}
        paper = {"prelims": [dict(mcq, n=i) for i in range(1, 13)]}
        self.assertTrue(any("40%" in p for p in render_pdf.validate(paper)))
        self.assertEqual(render_pdf.validate(dict(paper, mode="pyq-warmup")), [])


def plan_card(i, tier, subject="polity", paper="GS2", weak=False):
    return {"id": f"t{i}", "name": f"T{i}", "subjectId": subject, "subjectName": subject, "learnedOn": "2026-12-01",
            "weak": weak, "tier": tier, "examType": "both", "paper": paper, "pyq": {}, "relatedTopicIds": []}


class FormatAndDirectiveTests(unittest.TestCase):
    def setUp(self):
        self.cards = [plan_card(1, "new"), plan_card(2, "consolidating"),
                      plan_card(3, "mature", "economy", "GS3"), plan_card(4, "mature", "economy", "GS3", weak=True)]

    def test_every_mcq_gets_an_allowed_format_and_the_paper_varies(self):
        for seed_value in range(4):
            pre = review.question_plan("monthly", "prelims", self.cards, [], seed=seed_value)["prelims"]
            slots = sum(len(x["formatSlots"]) for x in pre["perTopic"]) + len(pre["crossTopic"]["formatSlots"])
            self.assertEqual(slots, pre["total"])
            self.assertEqual(sum(pre["formatMix"].values()), pre["total"])
            for x in pre["perTopic"]:
                self.assertEqual(len(x["formatSlots"]), x["count"])
                self.assertTrue(set(x["formatSlots"]) <= set(x["formats"]))
                if x["count"] >= 3:
                    self.assertGreaterEqual(len(set(x["formatSlots"])), 3)   # no topic gets one format only
            # 40 MCQs with a mature topic: every current UPSC format appears at least once.
            self.assertEqual(set(pre["formatMix"]), set(review.FORMAT_SHARE))
            self.assertLessEqual(max(pre["formatMix"].values()), 0.35 * pre["total"])

    def test_short_paper_rotates_rare_formats(self):
        mixes = [set(review._format_targets(6, set(review.FORMAT_SHARE), s)) for s in range(6)]
        self.assertEqual(set().union(*mixes), set(review.FORMAT_SHARE))

    def test_mains_items_rotate_directive_shapes(self):
        seen_words = set()
        for seed_value in range(8):
            items = review.question_plan("weekly", "mains", self.cards, [], seed=seed_value)["mains"]["items"]
            self.assertEqual({i["directiveGroup"] for i in items}, set(review.DIRECTIVE_GROUPS))
            for item in items:
                self.assertIn(item["directiveGroup"], review.TIER_DIRECTIVE_GROUPS[item["tier"]])
                self.assertIn(item["frame"], review.TIER_FRAMES[item["tier"]])
                self.assertIn(item["lens"], review.MAINS_LENSES)
                if item["frame"] == "no-directive":
                    self.assertIsNone(item["directive"])
                    self.assertEqual(item["directiveGroup"], "judge")
                else:
                    self.assertIn(item["directive"], review.DIRECTIVE_GROUPS[item["directiveGroup"]]["words"])
                    seen_words.add(item["directive"])
        self.assertGreaterEqual(len(seen_words), 12)    # words rotate week to week


if __name__ == "__main__":
    unittest.main()
