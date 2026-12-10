"""Revision fixes (Dec 2026): review papers count as revisions, R15's CA step waits for the CA lane,
Mains-only maintenance, layer reviews and subject tests, and spread-out maintenance gaps."""

import json
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp()
os.environ.setdefault("TRACKER_DATA_FILE", os.path.join(TMP, "tracker_data.json"))
os.environ.setdefault("TRACKER_USERNAME", "tester")
os.environ.setdefault("TRACKER_PASSWORD", "correct horse")
os.environ.pop("GITHUB_TOKEN", None)

import app as tracker  # noqa: E402
import engine  # noqa: E402


def topic(topic_id="t1", exam_type="both", completed="2027-01-01", retrievals=(), layer=None):
    item = {"id": topic_id, "name": topic_id, "examType": exam_type, "status": "learned", "completionDate": completed,
            "retrievals": [{"id": str(i), "date": day, "score": score, "seq": i} for i, (day, score) in enumerate(retrievals)]}
    if layer:
        item["source"] = {"layerName": layer}
    return item


class StageTaskTests(unittest.TestCase):
    def test_r15_asks_for_current_affairs_only_when_ca_is_open(self):
        both = {"examType": "both"}
        self.assertIn(engine.CA_STEP, engine.stage_task(both, {}, "R15")["steps"])
        self.assertNotIn(engine.CA_STEP, engine.stage_task(both, {}, "R15", ca_open=False)["steps"])

    def test_mains_only_maintenance_has_no_mcqs(self):
        task = engine.stage_task({"examType": "mains"}, {}, "M3")
        self.assertEqual(task["practice"], "mains")
        self.assertFalse(any("MCQ" in step for step in task["steps"]))
        self.assertIn("MCQs", " ".join(engine.stage_task({"examType": "both"}, {}, "M3")["steps"]))

    def test_ca_backfill_after_an_early_r15(self):
        # R1 01-02, R3 01-04, R7 01-08, R15 01-16, R30 01-31; CA opens 01-20
        early = topic(retrievals=[("2027-01-02", 75), ("2027-01-04", 75), ("2027-01-08", 75), ("2027-01-16", 75),
                                  ("2027-01-31", 75)])
        self.assertTrue(engine.needs_ca_backfill(early, "2027-01-20"))
        self.assertFalse(engine.needs_ca_backfill(early, "2027-01-10"))  # R15 came after CA opened
        task = engine.stage_task(early, {}, "M1", ca_backfill=True)
        self.assertIn(engine.CA_BACKFILL_STEP, task["steps"])


class ConsolidationTests(unittest.TestCase):
    def data(self, learned):
        topics = [topic("s-1-1", layer="ONE"), topic("s-1-2", layer="ONE", completed="2027-01-05"),
                  topic("s-2-1", layer="TWO"), topic("s-2-2", layer="TWO")]
        for item in topics[learned:]:
            item.update(status="not-started", completionDate=None)
        return {"subjects": [{"id": "s", "name": "Subject", "topics": topics}]}

    def test_layer_review_a_week_after_the_layer_is_learned(self):
        due = engine.consolidations_due(self.data(2))
        self.assertEqual([(c["kind"], c["due"]) for c in due], [("layer", "2027-01-12")])

    def test_subject_test_replaces_the_last_layer_review(self):
        data = self.data(4)
        data["subjects"][0]["topics"][3]["completionDate"] = "2027-02-01"
        kinds = [(c["kind"], c["due"]) for c in engine.consolidations_due(data)]
        self.assertEqual(kinds, [("layer", "2027-01-12"), ("subject", "2027-02-08")])
        data["consolidations"] = [{"key": "layer:s:ONE"}]
        self.assertEqual([c["kind"] for c in engine.consolidations_due(data)], ["subject"])

    def test_due_consolidation_is_planned(self):
        data = self.data(2)
        data["settings"] = {"startDate": "2027-01-01"}
        plan = engine.build_plan(data, today="2027-01-12", until="2027-01-12")
        items = [i for i in plan["days"]["2027-01-12"]["items"] if i["type"] == "consolidation"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["minutes"], engine.CONSOLIDATION_MINUTES["layer"])


class ApiTests(unittest.TestCase):
    def setUp(self):
        shutil.copy(os.path.join(HERE, "data", "upsc_subjects_seed.json"), os.environ["TRACKER_DATA_FILE"])
        tracker.app.config.update(TESTING=True, LOGIN_DISABLED=True, TODAY="2026-12-07")
        self.client = tracker.app.test_client()
        self.batches, engine.SUBJECT_BATCH_FILES = engine.SUBJECT_BATCH_FILES, ()
        self.links, engine.TOPIC_LINK_FILES = engine.TOPIC_LINK_FILES, ()

    def tearDown(self):
        engine.SUBJECT_BATCH_FILES = self.batches
        engine.TOPIC_LINK_FILES = self.links
        tracker.app.config.update(TODAY="2026-12-07")

    def call(self, method, url, payload=None, status=200):
        response = getattr(self.client, method)(url, json=payload)
        self.assertEqual(response.status_code, status, response.get_data(as_text=True))
        return response.get_json()

    def data(self):
        with open(os.environ["TRACKER_DATA_FILE"], encoding="utf-8") as handle:
            return json.load(handle)

    def learn(self, topic_id):
        self.call("post", f"/api/topics/{topic_id}/start")
        self.call("post", f"/api/topics/{topic_id}/finish", {"blurtPct": 60, "notesWritten": True, "hours": 2})

    def test_review_results_count_as_due_revisions(self):
        self.learn("polity-1-1")
        tracker.app.config.update(TODAY="2026-12-08")
        result = self.call("post", "/api/reviews/results", {"date": "2026-12-08", "label": "Weekly review", "results": [
            {"topicId": "polity-1-1", "prelims": {"attempted": 5, "correct": 4, "wrong": 1}},
            {"topicId": "polity-1-2", "prelims": {"attempted": 5, "correct": 1, "wrong": 4}},
        ]})
        self.assertEqual(result["counted"], 1)
        by_id = {r["topicId"]: r for r in result["results"]}
        self.assertEqual(by_id["polity-1-1"]["stage"], "R1")
        self.assertFalse(by_id["polity-1-2"]["counted"])
        data = self.data()
        first = next(t for s in data["subjects"] for t in s["topics"] if t["id"] == "polity-1-1")
        self.assertEqual(len(first["retrievals"]), 1)
        self.assertIn("Weekly review", first["retrievals"][0]["note"])
        # Logging the same day again does not count twice.
        again = self.call("post", "/api/reviews/results", {"date": "2026-12-08", "results": [
            {"topicId": "polity-1-1", "prelims": {"attempted": 5, "correct": 5, "wrong": 0}}]})
        self.assertEqual(again["counted"], 0)
        self.call("post", "/api/reviews/results", {"date": "2026-12-08", "results": []}, status=400)

    def test_layer_review_shows_up_and_can_be_done(self):
        for n in range(1, 6):
            self.learn(f"polity-1-{n}")
        tracker.app.config.update(TODAY="2026-12-14")
        today = self.call("get", "/api/today")
        waiting = today["plan"]["items"] + today["plan"]["overdue"]  # overdue R1s go first, so it may wait
        reviews = [i for i in waiting if i["type"] == "consolidation"]
        self.assertEqual([i["key"] for i in reviews], ["layer:polity:FOUNDATION BLOCK"])
        done = self.call("post", "/api/consolidations", {"key": reviews[0]["key"], "minutes": 40,
                                                        "prelims": {"attempted": 15, "correct": 4, "wrong": 9}})
        self.assertTrue(done["repairCreated"])  # weak result
        plan = self.call("get", "/api/today")["plan"]
        self.assertFalse([i for i in plan["items"] + plan["overdue"] if i["type"] == "consolidation"])
        self.call("post", "/api/consolidations", {"key": reviews[0]["key"]}, status=400)  # already done
        self.call("delete", f"/api/consolidations/{done['id']}")
        self.assertFalse(self.data()["consolidations"])


if __name__ == "__main__":
    unittest.main()
