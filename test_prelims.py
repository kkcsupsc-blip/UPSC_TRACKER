"""Prelims answer sheets: the key, scoring, strengths and weaknesses, the Strengthen plan and the API."""

import json
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp()
KEYS = tempfile.mkdtemp()
os.environ.setdefault("TRACKER_DATA_FILE", os.path.join(TMP, "tracker_data.json"))
os.environ.setdefault("TRACKER_USERNAME", "tester")
os.environ.setdefault("TRACKER_PASSWORD", "correct horse")
os.environ.pop("GITHUB_TOKEN", None)
os.environ["REVIEW_KEYS_DIR"] = KEYS

import app as tracker  # noqa: E402
import engine  # noqa: E402
import prelims  # noqa: E402
import review  # noqa: E402


def q(n, topic_ids, fmt="direct", answer="a", **extra):
    return {"n": n, "topicIds": topic_ids, "format": fmt, "answer": answer, **extra}


KEY = {"date": "2026-12-13", "cycle": "weekly", "title": "Weekly review", "questions": [
    q(1, ["polity-1-1"], "direct", "a", trap="1773 vs 1833"),
    q(2, ["polity-1-1"], "direct", "b"),
    q(3, ["polity-1-1"], "how-many-statements", "c", trap="Counted an 'only' statement as true"),
    q(4, ["polity-1-1"], "how-many-statements", "d", trap="Missed the 1919 change"),
    q(5, ["polity-1-1"], "how-many-statements", "a"),
    q(6, ["polity-1-2"], "two-statement", "b", difficulty="hard", ca=True),
    q(7, ["polity-1-2"], "two-statement", "c", stem="Which one of the following is NOT correct?"),
    q(8, ["polity-1-1", "polity-1-2"], "pair-matching", "d"),
]}
# Right on 1, 2, 6, 7; wrong on 3, 4, 8; 5 left blank.
MARKED = {"1": "a", "2": "b", "3": "a", "4": "b", "5": "", "6": "b", "7": "c", "8": "a"}


class KeyAndScoreTests(unittest.TestCase):
    def test_key_from_paper_json_and_checks(self):
        paper = {"date": "2026-12-13", "cycle": "weekly", "prelims": [
            {"n": 1, "topicIds": ["polity-1-1"], "format": "match-list", "answer": "(B)", "stem": "Which is incorrect?",
             "difficulty": "hard", "explanation": "not kept"}]}
        key = prelims.clean_key(paper)
        self.assertEqual(key["questions"][0]["answer"], "b")
        self.assertTrue(key["questions"][0]["negative"])
        self.assertNotIn("explanation", key["questions"][0])
        with self.assertRaises(ValueError):
            prelims.clean_key({"questions": [q(1, ["x"], answer="e")]})
        with self.assertRaises(ValueError):
            prelims.clean_key({"questions": [q(1, ["x"]), q(1, ["x"])]})
        with self.assertRaises(ValueError):
            prelims.clean_key({"hello": 1})

    def test_score_and_topic_results_leave_cross_topic_out(self):
        scored = prelims.score_sheet(prelims.clean_key(KEY), MARKED)
        self.assertEqual([x["result"] for x in scored],
                         ["correct", "correct", "wrong", "wrong", "skipped", "correct", "correct", "wrong"])
        rows = prelims.topic_results(scored)
        self.assertEqual(rows["polity-1-1"], {"attempted": 5, "correct": 2, "wrong": 2})
        self.assertEqual(rows["polity-1-2"], {"attempted": 2, "correct": 2, "wrong": 0})
        self.assertEqual(prelims.sheet_marks(scored), (round(8 - 2, 2), 16))
        with self.assertRaises(ValueError):
            prelims.score_sheet(prelims.clean_key(KEY), {"1": "z"})
        with self.assertRaises(ValueError):
            prelims.score_sheet(prelims.clean_key(KEY), {"1": ""})


    def test_negative_net_is_the_lowest_band(self):
        self.assertEqual(engine.band_of(-20, engine.PRELIMS_BANDS), "weak")


class ApiTests(unittest.TestCase):
    def setUp(self):
        shutil.copy(os.path.join(HERE, "data", "upsc_subjects_seed.json"), os.environ["TRACKER_DATA_FILE"])
        tracker.app.config.update(TESTING=True, LOGIN_DISABLED=True, TODAY="2026-12-07")
        tracker._review_keys_cache.update(at=0.0, value=None, files={})
        for name in os.listdir(KEYS):
            os.remove(os.path.join(KEYS, name))
        with open(os.path.join(KEYS, "2026-12-13-weekly.json"), "w", encoding="utf-8") as handle:
            json.dump(KEY, handle)
        self.client = tracker.app.test_client()
        self.batches, engine.SUBJECT_BATCH_FILES = engine.SUBJECT_BATCH_FILES, ()
        self.link_files, engine.TOPIC_LINK_FILES = engine.TOPIC_LINK_FILES, ()

    def tearDown(self):
        engine.SUBJECT_BATCH_FILES = self.batches
        engine.TOPIC_LINK_FILES = self.link_files

    def call(self, method, url, payload=None, status=200):
        response = getattr(self.client, method)(url, json=payload)
        self.assertEqual(response.status_code, status, response.get_data(as_text=True))
        return response.get_json()

    def data(self):
        with open(os.environ["TRACKER_DATA_FILE"], encoding="utf-8") as handle:
            return json.load(handle)

    def topic(self, data, topic_id):
        return next(t for s in data["subjects"] for t in s["topics"] if t["id"] == topic_id)

    def learn(self, topic_id):
        self.call("post", f"/api/topics/{topic_id}/start")
        self.call("post", f"/api/topics/{topic_id}/finish", {"blurtPct": 60, "notesWritten": True, "hours": 2})

    def test_mark_a_paper_counts_topics_and_builds_the_analysis(self):
        self.learn("polity-1-1")
        self.learn("polity-1-2")
        tracker.app.config.update(TODAY="2026-12-13")
        page = self.call("get", "/api/prelims")
        self.assertIsNone(page["overall"])
        self.assertEqual(page["keys"], [{"id": "2026-12-13-weekly", "marked": False}])
        grid = self.call("get", "/api/prelims/keys/2026-12-13-weekly")
        self.assertEqual(len(grid["questions"]), 8)
        self.assertNotIn("answer", grid["questions"][0])           # the grid never shows the answers
        self.assertEqual(grid["questions"][0]["topicNames"], ["Historical Background of the Constitution"])
        saved = self.call("post", "/api/prelims/sheets", {"keyId": "2026-12-13-weekly", "marked": MARKED})
        self.assertEqual((saved["correct"], saved["wrong"], saved["skipped"]), (4, 3, 1))
        self.assertEqual(len(saved["results"]), 2)
        self.call("post", "/api/prelims/sheets", {"keyId": "2026-12-13-weekly", "marked": MARKED}, status=409)

        data = self.data()
        practice = [p for p in self.topic(data, "polity-1-1")["practice"] if p["kind"] == "prelims"]
        self.assertEqual([(p["attempted"], p["correct"], p["wrong"]) for p in practice], [(5, 2, 2)])

        page = self.call("get", "/api/prelims")
        self.assertEqual(page["overall"]["questions"], 8)
        self.assertEqual(page["keys"][0]["marked"], True)
        first = next(t for t in page["topics"] if t["topicId"] == "polity-1-1")
        self.assertEqual(first["questions"], 6)                     # 5 own + the cross-topic one
        self.assertIn("How many statements", first["weaknesses"])
        self.assertIn("Single answer", first["strengths"])
        self.assertTrue(any(s["topicId"] == "polity-1-1" and s["format"] == "how-many-statements" for s in page["weakSpots"]))
        self.assertIn("Missed the 1919 change", first["traps"])
        self.assertEqual(page["misses"][0]["n"], 8)
        neg = {r["key"]: r for r in page["negative"]}
        self.assertEqual(neg["NOT / incorrect stem"]["questions"], 1)
        # The Strengthen plan aims at the weak spot, with its traps.
        extra = page["strengthen"]
        self.assertEqual(extra["items"][0]["topicId"], "polity-1-1")
        self.assertEqual(extra["items"][0]["format"], "how-many-statements")
        self.assertTrue(extra["items"][0]["traps"])

        # The answers can be gone through, and the sheet taken back.
        view = self.call("get", f"/api/prelims/sheets/{saved['id']}")
        self.assertEqual(view["questions"][2]["marked"], "a")
        removed = self.call("delete", f"/api/prelims/sheets/{saved['id']}")
        self.assertEqual(removed["keptRevisions"], [])
        data = self.data()
        self.assertFalse(data["prelimsSheets"])
        self.assertFalse([p for p in self.topic(data, "polity-1-1").get("practice", []) if p["kind"] == "prelims"])

    def test_counted_revision_is_undone_with_the_sheet(self):
        self.learn("polity-1-1")
        tracker.app.config.update(TODAY="2026-12-08")
        key = {**KEY, "date": "2026-12-08"}
        saved = self.call("post", "/api/prelims/sheets", {"key": json.dumps(key), "marked": MARKED})
        self.assertEqual(saved["counted"], 1)
        self.assertEqual(len(self.topic(self.data(), "polity-1-1")["retrievals"]), 1)
        self.call("delete", f"/api/prelims/sheets/{saved['id']}")
        topic = self.topic(self.data(), "polity-1-1")
        self.assertEqual(topic["retrievals"], [])
        self.assertFalse(topic.get("practice"))

    def test_paste_parse_and_unknown_topics(self):
        bad = {"questions": [q(1, ["no-such-topic"]), q(2, ["polity-1-1"])]}
        grid = self.call("post", "/api/prelims/parse", {"key": json.dumps(bad)})
        self.assertEqual(grid["questions"][0]["unknownTopics"], ["no-such-topic"])
        self.call("post", "/api/prelims/parse", {"key": "not json"}, status=400)
        self.call("get", "/api/prelims/keys/..%2Fsecret", status=404)

    def test_review_plan_gets_a_strengthen_section(self):
        self.learn("polity-1-1")
        self.learn("polity-1-2")
        tracker.app.config.update(TODAY="2026-12-13")
        self.call("post", "/api/prelims/sheets", {"keyId": "2026-12-13-weekly", "marked": MARKED})
        data = self.data()
        engine.migrate(data)
        snap = review.snapshot(data, "2026-12-13", today="2026-12-13")
        pre = snap["questionPlan"]["prelims"]
        self.assertTrue(pre["strengthen"]["count"])
        self.assertEqual(pre["strengthen"]["items"][0]["format"], "how-many-statements")
        card = next(c for c in snap["topics"] if c["id"] == "polity-1-1")
        self.assertIn("how-many-statements", card["prelimsProfile"]["weakFormats"])
        reviews = self.call("get", "/api/reviews?date=2026-12-13")
        self.assertEqual(reviews["prelimsKey"], "2026-12-13-weekly")
        self.assertTrue(reviews["prelimsSheet"])


if __name__ == "__main__":
    unittest.main()
