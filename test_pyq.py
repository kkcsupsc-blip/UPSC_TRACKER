import json
import os
import shutil
import tempfile
import unittest

import pyq
import review

HERE = os.path.dirname(os.path.abspath(__file__))


def question(qid, year, exam, topics, text="Q", **extra):
    return {"id": qid, "year": year, "exam": exam, "paper": "GS1" if exam == "prelims" else "GS2", "n": 1,
            "text": text, "options": ["a", "b", "c", "d"] if exam == "prelims" else None,
            "format": "single" if exam == "prelims" else "descriptive",
            "subjectId": topics[0].split("-")[0] if topics else None, "topicIds": topics, "themes": [], **extra}


class FakeDatabase(unittest.TestCase):
    """Point pyq at a small temporary database."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.old = pyq.PYQ_FILE
        pyq.PYQ_FILE = os.path.join(self.dir, "pyq.json")
        pyq._cache.update(mtime=None, data=None, index=None, weights={})
        questions = [question(f"P{y}-{i:03d}", y, "prelims", ["polity-3-5"], text=f"money bill {y}") for i, y in enumerate(range(2016, 2027), 1)]
        questions += [question("M2025-GS2-01", 2025, "mains", ["polity-3-5"], marks=15, words=250, directive="Discuss"),
                      question("P2018-050", 2018, "prelims", ["polity-1-2"], text="preamble"),
                      question("P2024-010", 2024, "prelims", ["economy-2-3"], text="repo rate", format="assertion"),
                      question("P2024-011", 2024, "prelims", [], text="untagged history")]
        with open(pyq.PYQ_FILE, "w", encoding="utf-8") as handle:
            json.dump({"years": list(range(2016, 2027)), "subjectsTagged": ["polity", "economy"], "questions": questions}, handle)

    def tearDown(self):
        pyq.PYQ_FILE = self.old
        pyq._cache.update(mtime=None, data=None, index=None, weights={})
        shutil.rmtree(self.dir)

    def test_weights_and_summary(self):
        weights = pyq.weights("polity")
        self.assertEqual(weights["polity-3-5"], "high")
        self.assertEqual(weights["polity-1-2"], "medium")
        self.assertEqual(pyq.weight_of("polity-9-9"), "low")          # tagged subject, never asked
        self.assertIsNone(pyq.weight_of("sociology-1-1-1"))          # subject not tagged
        summary = pyq.topic_summary("polity-3-5")
        self.assertEqual(summary["total"], 12)
        self.assertEqual(summary["mains"], {"2025": 1})
        self.assertEqual(summary["latestPrelims"][0]["year"], 2026)

    def test_search_and_brief(self):
        self.assertEqual(pyq.search("money bill 2019")["total"], 1)
        self.assertEqual(pyq.search("", exam="mains")["total"], 1)
        self.assertEqual(pyq.search("", subject_id="economy")["total"], 1)
        self.assertEqual(pyq.search("", topic_id="polity-1-2")["questions"][0]["id"], "P2018-050")
        brief = pyq.brief_for_plan("polity-3-5")
        self.assertEqual((brief["weight"], brief["total"], brief["years"][0]), ("high", 12, 2026))
        self.assertIsNone(pyq.brief_for_plan("sociology-1-1-1"))

    def test_trend_map_and_patterns(self):
        subjects = [{"id": "polity", "name": "Polity", "topics": [{"id": "polity-3-5", "name": "Legislative"}, {"id": "polity-1-2", "name": "Preamble"}]},
                    {"id": "geography", "name": "Geography", "topics": [{"id": "geography-1-1", "name": "X"}]}]
        grid = pyq.trend_map(subjects)
        self.assertTrue(grid[0]["tagged"])
        self.assertEqual(grid[0]["rows"][0]["prelims"]["2020"], 1)
        self.assertFalse(grid[1]["tagged"])
        pattern = pyq.patterns("economy")
        self.assertEqual(pattern["prelimsFormats"], {"assertion": 1})
        self.assertEqual(pyq.patterns("polity")["mainsDirectives"], {"Discuss": 1})

    def test_review_gives_high_weight_topics_more_questions(self):
        cards = [{"id": t, "name": t, "subjectId": "polity", "subjectName": "Polity", "paper": "gs2", "examType": "both",
                  "learnedOn": "2026-12-08", "weak": False, "tier": "new", "pyq": pyq.brief_for_plan(t)}
                 for t in ("polity-3-5", "polity-9-9")]
        plan = review.question_plan("weekly", "both", cards, [])
        counts = {row["topicId"]: row["count"] for row in plan["prelims"]["perTopic"]}
        self.assertGreater(counts["polity-3-5"], counts["polity-9-9"])
        self.assertEqual(plan["prelims"]["perTopic"][0]["pyqWeight"], "high")


class RealDatabaseTests(unittest.TestCase):
    def test_database_shape(self):
        data = pyq.load()
        self.assertGreater(len(data["questions"]), 2000)
        seed = json.load(open(os.path.join(HERE, "data", "upsc_subjects_seed.json"), encoding="utf-8"))
        added = json.load(open(os.path.join(HERE, "data", "subject_additions_2026_12.json"), encoding="utf-8"))
        subjects = seed["subjects"] + added["subjects"]
        known = {t["id"] for s in subjects for t in s.get("topics", [])}
        # every GS subject and both sociology papers have a heatmap
        self.assertEqual(set(data["subjectsTagged"]), {s["id"] for s in subjects})
        ids = set()
        for q in data["questions"]:
            self.assertNotIn(q["id"], ids)
            ids.add(q["id"])
            self.assertIn(q["exam"], ("prelims", "mains"))
            for topic_id in q["topicIds"]:
                self.assertIn(topic_id, known)
            if q["topicIds"]:
                self.assertIn(q["subjectId"], {pyq.subject_of(t) for t in q["topicIds"]})
        for subject in data["subjectsTagged"]:
            self.assertTrue(any(q["topicIds"] for q in data["questions"] if q["subjectId"] == subject), subject)
        for subject in ("polity", "economy", "sociology-1"):
            self.assertTrue(any(w == "high" for w in pyq.weights(subject).values()), subject)

    def test_lookup_script(self):
        import subprocess
        import sys
        out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "pyq_lookup.py"), "polity-3-5", "nope-1-1",
                              "--limit", "2"], capture_output=True, text=True, check=True, cwd=tempfile.gettempdir())
        result = json.loads(out.stdout)
        self.assertGreater(result["polity-3-5"]["total"], 0)
        self.assertLessEqual(len(result["polity-3-5"]["latestPrelims"]), 2)
        self.assertIsNone(result["nope-1-1"])


if __name__ == "__main__":
    unittest.main()
