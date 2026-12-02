import json
import os
import shutil
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp()
os.environ["TRACKER_DATA_FILE"] = os.path.join(TMP, "tracker_data.json")
os.environ["TRACKER_USERNAME"] = "tester"
os.environ["TRACKER_PASSWORD"] = "correct horse"
os.environ.pop("GITHUB_TOKEN", None)

import app as tracker  # noqa: E402


class ApiTests(unittest.TestCase):
    def setUp(self):
        shutil.copy(os.path.join(HERE, "data", "upsc_subjects_seed.json"), os.environ["TRACKER_DATA_FILE"])
        tracker.app.config.update(TESTING=True, LOGIN_DISABLED=True, TODAY="2026-12-07")
        self.client = tracker.app.test_client()

    def call(self, method, url, payload=None, status=200):
        response = getattr(self.client, method)(url, json=payload)
        self.assertEqual(response.status_code, status, response.get_data(as_text=True))
        return response.get_json()

    def data(self):
        with open(os.environ["TRACKER_DATA_FILE"], encoding="utf-8") as handle:
            return json.load(handle)

    def learn(self, topic_id, hours=2):
        self.call("post", f"/api/topics/{topic_id}/start")
        self.call("post", f"/api/topics/{topic_id}/finish", {"blurtPct": 60, "sheetFront": True, "sheetBack": True, "hours": hours})

    def test_seed_is_migrated_on_first_load(self):
        dashboard = self.call("get", "/api/dashboard")
        self.assertEqual(dashboard["phase"]["id"], "P1")
        self.assertEqual(self.data()["version"], 4)
        self.assertEqual(dashboard["todayPlan"]["items"][0]["type"], "start")

    def test_one_active_topic_per_stream(self):
        self.call("post", "/api/topics/polity-1-1/start")
        error = self.call("post", "/api/topics/polity-1-2/start", status=409)
        self.assertIn("One active topic per stream", error["error"])
        self.call("post", "/api/topics/sociology-1-1-1/start")  # the other stream is free
        self.call("post", "/api/topics/polity-1-1/park", {"reason": "waiting for book"})
        self.call("post", "/api/topics/polity-1-2/start")

    def test_finish_requires_sheet_and_blurt(self):
        self.call("post", "/api/topics/polity-1-1/start")
        self.call("post", "/api/topics/polity-1-1/finish", {"blurtPct": 60, "sheetFront": True, "hours": 2}, status=400)
        self.call("post", "/api/topics/polity-1-1/finish", {"sheetFront": True, "sheetBack": True, "hours": 2}, status=400)
        result = self.call("post", "/api/topics/polity-1-1/finish", {"blurtPct": 60, "sheetFront": True, "sheetBack": True, "hours": 2})
        self.assertEqual(result["nextDue"], "2026-12-08")

    def test_retrieval_ladder_and_reset_creates_repair(self):
        self.learn("polity-1-1")
        tracker.app.config["TODAY"] = "2026-12-08"
        result = self.call("post", "/api/topics/polity-1-1/retrieval", {"percent": 90, "minutes": 20})
        self.assertEqual((result["stage"], result["next"]["stage"], result["next"]["due"]), ("R1", "R3", "2026-12-11"))
        tracker.app.config["TODAY"] = "2026-12-11"
        result = self.call("post", "/api/topics/polity-1-1/retrieval", {"percent": 30, "minutes": 10})
        self.assertEqual(result["next"]["stage"], "RC1")
        self.assertTrue(result["repairCreated"])
        today = self.call("get", "/api/today")
        self.assertEqual(self.data()["repairs"][0]["due"], "2026-12-13")
        self.call("delete", "/api/topics/polity-1-1/retrieval/last")
        self.assertEqual(self.data()["repairs"], [])
        detail = self.call("get", "/api/topics/polity-1-1")
        self.assertEqual(detail["next"]["stage"], "R3")
        self.assertTrue(today["plan"]["items"])

    def test_answer_counting_by_paper(self):
        self.learn("polity-1-1")
        for day, score in (("2026-12-08", 80), ("2026-12-10", 80), ("2026-12-14", 80)):
            tracker.app.config["TODAY"] = day
            self.call("post", "/api/topics/polity-1-1/retrieval", {"rubric": 7} if day == "2026-12-14" else {"percent": score})
        roadmap = self.call("get", "/api/roadmap")
        self.assertEqual(roadmap["answers"]["answers"]["GS2"], 1)

    def test_tests_create_repairs_and_count_answers(self):
        result = self.call("post", "/api/tests", {"kind": "mains-gs2", "score": 80, "maxScore": 250, "minutes": 180,
                                                  "errors": [{"category": "structure", "topicId": "polity-1-1", "note": "weak intro"}]})
        self.assertEqual(result["repairs"], 1)
        tests = self.call("get", "/api/tests")
        self.assertEqual(tests["answers"]["answers"]["GS2"], 20)
        self.call("post", f"/api/repairs/{tests['repairs'][0]['id']}/done", {"minutes": 15})
        self.assertTrue(self.data()["repairs"][0]["done"])

    def test_subject_add_reorder_and_budget(self):
        result = self.call("post", "/api/subjects", {"name": "Ethics GS4", "stream": "s2", "budgetHours": 60, "paper": "GS4",
                                                     "topics": "Ethics and human interface\nAttitude\nAptitude"})
        subjects = self.call("get", "/api/subjects")["subjects"]
        ethics = next(s for s in subjects if s["id"] == result["id"])
        self.assertEqual(len(ethics["topics"]), 3)
        self.assertEqual(ethics["guideHours"], 20)
        self.call("post", "/api/subjects/geography/move", {"direction": "down"})
        order = [s["id"] for s in self.call("get", "/api/subjects")["subjects"] if s["stream"] == "gs"]
        self.assertEqual(order[:4], ["polity", "economy", "environment", "geography"])

    def test_settings_validation_and_reflow(self):
        self.call("put", "/api/settings", {"examDates": {"prelims": "2028-05-20", "mains": "2028-08-20"}})
        settings = self.call("get", "/api/settings")
        self.assertEqual(settings["keyDates"]["lock"], "2028-04-19")
        self.call("put", "/api/settings", {"examDates": {"prelims": "2028-05-20", "mains": "2028-05-01"}}, status=400)
        self.call("put", "/api/settings", {"weekdayHours": 30}, status=400)

    def test_off_day_and_calendar(self):
        self.call("post", "/api/offdays/toggle", {"date": "2026-12-09"})
        calendar = self.call("get", "/api/calendar/2026/12")
        wednesday = next(day for day in calendar["days"] if day["date"] == "2026-12-09")
        self.assertEqual(wednesday["mode"], "off")
        day = self.call("get", "/api/calendar/day/2026-12-12")
        self.assertTrue(day["items"])

    def test_far_calendar_months_are_planned(self):
        for year, month, mode in ((2028, 5, "lock"), (2028, 7, "mains")):
            calendar = self.call("get", f"/api/calendar/{year}/{month}")
            self.assertTrue(calendar["days"])
            self.assertTrue(any(day.get("mode") == mode for day in calendar["days"]), (year, month))

    def test_wrong_learning_log_can_be_deleted(self):
        self.call("post", "/api/topics/polity-1-1/start")
        self.call("post", "/api/topics/polity-1-1/log", {"hours": 9, "date": "2026-12-07"})
        detail = self.call("get", "/api/topics/polity-1-1")
        log = next(l for l in detail["logs"] if l["hours"] == 9)
        self.call("delete", f"/api/study-logs/{log['id']}")
        self.assertFalse(any(l["hours"] == 9 for l in self.call("get", "/api/topics/polity-1-1")["logs"]))
        self.call("delete", "/api/study-logs/nope", status=404)

    def test_guide_documents_are_served(self):
        guide = self.call("get", "/api/docs/guide")
        self.assertIn("Complete Guide", guide["markdown"])
        self.assertIn("strategy", guide["documents"])
        self.assertIn("Strategy Blueprint", self.call("get", "/api/docs/strategy")["markdown"])
        self.call("get", "/api/docs/..%2Fapp.py", status=404)

    def test_current_affairs_gate_links_and_magazines(self):
        status = self.call("get", "/api/ca")["status"]
        self.assertEqual(status["state"], "locked")
        self.assertTrue(status["projectedMonths"])
        self.assertFalse(any(i["lane"] == "ca" for i in self.call("get", "/api/today")["plan"]["items"]))
        self.call("post", "/api/ca", {"url": "https://indianexpress.com/upsc-key", "topicIds": ["polity-1-1"]})
        self.call("post", "/api/ca", {"url": "javascript:alert(1)", "topicIds": []}, status=400)
        self.call("post", "/api/ca", {"topicIds": []}, status=400)
        detail = self.call("get", "/api/topics/polity-1-1")
        self.assertEqual(detail["caNotes"][0]["url"], "https://indianexpress.com/upsc-key")
        self.assertTrue(self.call("post", "/api/ca/months/2026-12/toggle")["done"])
        self.assertIn("2026-12", self.call("get", "/api/ca")["status"]["doneMonths"])
        self.call("post", "/api/ca/months/bad/toggle", status=400)
        self.call("put", "/api/settings", {"caCapDate": "2026-12-01"})  # cap before the start: open, nothing to catch up
        self.assertEqual(self.call("get", "/api/ca")["status"]["state"], "open")
        self.assertTrue(any(i["lane"] == "ca" for i in self.call("get", "/api/today")["plan"]["items"]))
        self.call("put", "/api/settings", {"caGateSubjects": ["nope"]}, status=400)

    def test_calendar_shows_only_started_topics(self):
        calendar = self.call("get", "/api/calendar/2026/12")
        future = [day for day in calendar["days"] if not day["past"] and day.get("mode") == "normal"]
        self.assertTrue(future)
        self.assertTrue(all(day["retrievals"] == 0 for day in future))
        self.assertTrue(all(all(name.endswith("learning slot") for name in day["learning"]) for day in future))
        detail = self.call("get", "/api/calendar/day/2026-12-08")
        self.assertFalse(any(i.get("projected") for i in detail["items"]))
        self.assertTrue(any(i["type"] == "slot" for i in detail["items"]))
        self.call("post", "/api/topics/polity-1-1/start")
        tuesday = self.call("get", "/api/calendar/day/2026-12-08")
        names = [i.get("topicName") for i in tuesday["items"] if i["type"] == "learning"]
        self.assertIn("Historical Background of the Constitution", names)
        self.assertTrue(all(i["minutes"] > 0 for i in tuesday["items"]))

    def test_ca_notes_tag_topics(self):
        self.call("post", "/api/ca", {"text": "SC judgment on governor's assent", "topicIds": ["polity-1-1"]})
        detail = self.call("get", "/api/topics/polity-1-1")
        self.assertEqual(len(detail["caNotes"]), 1)
        self.call("post", "/api/ca", {"text": "x", "topicIds": ["nope"]}, status=400)

    def test_fresh_start_keeps_topics(self):
        self.learn("polity-1-1")
        self.call("post", "/api/topics/economy-1-1/start")
        self.call("post", "/api/ca/months/2026-12/toggle")
        self.call("post", "/api/fresh-start", {"confirm": "nope"}, status=400)
        self.call("post", "/api/fresh-start", {"confirm": "FRESH START"})
        data = self.data()
        self.assertEqual(sum(len(s["topics"]) for s in data["subjects"]), 211)
        self.assertEqual(data["studyLogs"], [])
        self.assertEqual(data["caMonthsDone"], [])
        self.assertTrue(all(t["status"] == "not-started" for s in data["subjects"] for t in s["topics"]))

    def test_login_required(self):
        tracker.app.config["LOGIN_DISABLED"] = False
        self.assertEqual(self.client.get("/api/dashboard").status_code, 401)
        self.assertEqual(self.client.get("/").status_code, 302)
        bad = self.client.post("/login", data={"username": "tester", "password": "wrong"})
        self.assertIn(b"Invalid", bad.data)
        good = self.client.post("/login", data={"username": "tester", "password": "correct horse"})
        self.assertEqual(good.status_code, 302)
        self.assertEqual(self.client.get("/api/dashboard").status_code, 200)

    def test_no_secret_in_source(self):
        with open(os.path.join(HERE, "app.py"), encoding="utf-8") as handle:
            source = handle.read()
        self.assertNotIn("sha256(", source)
        self.assertNotIn('AUTH_USERNAME = "', source)


if __name__ == "__main__":
    unittest.main()
