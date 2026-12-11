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
import engine  # noqa: E402


class ApiTests(unittest.TestCase):
    def setUp(self):
        shutil.copy(os.path.join(HERE, "data", "upsc_subjects_seed.json"), os.environ["TRACKER_DATA_FILE"])
        tracker.app.config.update(TESTING=True, LOGIN_DISABLED=True, TODAY="2026-12-07")
        self.client = tracker.app.test_client()
        # The seed is the original 211-topic tracker; batch additions have their own tests.
        self.batches = engine.SUBJECT_BATCH_FILES
        engine.SUBJECT_BATCH_FILES = ()
        self.link_files = engine.TOPIC_LINK_FILES
        engine.TOPIC_LINK_FILES = ()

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

    def learn(self, topic_id, hours=2):
        self.call("post", f"/api/topics/{topic_id}/start")
        self.call("post", f"/api/topics/{topic_id}/finish", {"blurtPct": 60, "notesWritten": True, "hours": hours})

    def test_pyq_map_search_and_topic(self):
        result = self.call("get", "/api/pyq")
        self.assertGreater(result["stats"]["questions"], 2000)
        polity = next(m for m in result["map"] if m["subjectId"] == "polity")
        self.assertTrue(polity["tagged"])
        self.assertTrue(any(row["total"] for row in polity["rows"]))
        found = self.call("get", "/api/pyq/search?q=money+bill&exam=prelims")
        self.assertTrue(found["total"] >= 1)
        self.assertTrue(all(q["exam"] == "prelims" for q in found["questions"]))
        self.call("get", "/api/pyq/search?exam=other", status=400)
        topic = self.call("get", "/api/topics/polity-3-5")
        self.assertIn(topic["pyq"]["weight"], ("high", "medium", "low"))
        self.assertIn(topic["pyqWeight"], ("high", "medium", "low"))

    def test_mains_score_card_import_and_overview(self):
        evaluation = {
            "meta": {"paper": "GS Paper II", "topic": "Preamble", "date": "5 Dec 2026", "max_marks": 15,
                     "word_limit": 250, "words_written": 231, "question": "Discuss the Preamble as the key to the Constitution.",
                     "directive": "Discuss: explain with examples"},
            "score": {"awarded": 5.5, "band": "Below average", "verdict": "Thin on examples."},
            "rubric": [{"parameter": "Demand of the question", "score": 3, "out_of": 4},
                       {"parameter": "Structure", "score": 1.5, "out_of": 2},
                       {"parameter": "Content coverage", "score": 3, "out_of": 5},
                       {"parameter": "Examples and data", "score": 0.5, "out_of": 3},
                       {"parameter": "Analysis", "score": 1.5, "out_of": 3},
                       {"parameter": "Conclusion", "score": 1, "out_of": 2},
                       {"parameter": "Presentation and word limit", "score": 1, "out_of": 1}],
            "gaps": [{"issue": "No case law", "why": "...", "fix": "Cite Kesavananda Bharati and Berubari"}],
        }
        parsed = self.call("post", "/api/mains/parse", {"evaluation": json.dumps(evaluation)})
        self.assertEqual(parsed["entry"]["card"]["paper"], "GS2")
        self.assertEqual(parsed["entry"]["card"]["weakest"], "examples")
        self.assertTrue(parsed["suggestions"])
        self.assertEqual(parsed["suggestions"][0]["subjectId"], "polity")
        self.call("post", "/api/mains/parse", {"evaluation": "{not json"}, status=400)
        self.call("post", "/api/mains/import", {"evaluation": evaluation}, status=400)  # no topic picked
        topic_id = parsed["suggestions"][0]["topicId"]
        saved = self.call("post", "/api/mains/import", {"evaluation": evaluation, "topicId": topic_id})
        self.assertEqual(saved["streak"]["current"], 1)
        self.assertEqual(saved["practice"]["mains"]["answers"], 1)
        self.assertTrue(any("examples" in note for note in saved["repairs"]))
        overview = self.call("get", "/api/mains")
        self.assertEqual(overview["total"], 1)
        self.assertEqual(overview["carded"], 1)
        self.assertEqual(overview["latest"][0]["card"]["rubric"]["examples"]["score"], 0.5)
        self.assertEqual(overview["topics"][0]["usualGap"], "examples")
        # A manual entry with a rubric from the practice form counts too.
        self.call("post", f"/api/topics/{topic_id}/practice", {"mains": {"question": "Q", "marks": 7, "maxMarks": 15,
                  "card": {"rubric": {"demand": 3, "structure": 2}, "source": "manual"}}})
        self.assertEqual(self.call("get", "/api/mains")["carded"], 2)
        self.call("post", f"/api/topics/{topic_id}/practice", {"mains": {"marks": 7, "maxMarks": 15,
                  "card": {"rubric": {"demand": 9}}}}, status=400)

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

    def test_finish_requires_notes_and_blurt_only(self):
        self.call("post", "/api/topics/polity-1-1/start")
        self.call("post", "/api/topics/polity-1-1/finish", {"blurtPct": 60, "hours": 2}, status=400)  # notes not written
        self.call("post", "/api/topics/polity-1-1/finish", {"notesWritten": True, "hours": 2}, status=400)  # no blurt %
        result = self.call("post", "/api/topics/polity-1-1/finish", {"blurtPct": 60, "notesWritten": True, "hours": 2})
        self.assertEqual(result["nextDue"], "2026-12-08")  # no Mains section needed at finish

    def test_revision_scored_from_practice(self):
        self.learn("polity-1-1")
        tracker.app.config["TODAY"] = "2026-12-08"
        self.assertEqual(self.call("get", "/api/topics/polity-1-1")["task"]["practice"], "prelims")
        self.call("post", "/api/topics/polity-1-1/retrieval", {"prelims": {"attempted": 5, "correct": 4, "wrong": 3}}, status=400)
        result = self.call("post", "/api/topics/polity-1-1/retrieval", {"prelims": {"attempted": 10, "correct": 9, "wrong": 1}, "minutes": 20})
        self.assertEqual((result["score"], result["outcome"], result["next"]["stage"]), (88, "extended", "R3"))
        self.assertEqual(result["practice"]["prelims"]["attempted"], 10)
        tracker.app.config["TODAY"] = "2026-12-11"
        weak = self.call("post", "/api/topics/polity-1-1/retrieval", {"prelims": {"attempted": 10, "correct": 3, "wrong": 7}})
        self.assertEqual(weak["outcome"], "reset")
        self.call("delete", "/api/topics/polity-1-1/retrieval/last")
        detail = self.call("get", "/api/topics/polity-1-1")
        self.assertEqual(len(detail["practiceEntries"]), 1)  # undo removed the weak set
        done = self.call("post", "/api/topics/polity-1-1/retrieval", {})  # nothing practised: normal gap
        self.assertEqual((done["score"], done["scoreType"]), (75.0, "done"))

    def test_log_practice_any_time(self):
        self.learn("polity-1-1")
        self.call("post", "/api/topics/polity-1-1/practice", {}, status=400)
        result = self.call("post", "/api/topics/polity-1-1/practice", {
            "prelims": {"attempted": 15, "correct": 12, "wrong": 2},
            "mains": {"question": "Discuss the significance of the Preamble.", "marks": 4.5, "maxMarks": 10, "comment": "weak conclusion"}})
        self.assertEqual(result["practice"]["prelims"]["attempted"], 15)
        self.assertEqual(result["practice"]["mains"]["answers"], 1)
        detail = self.call("get", "/api/topics/polity-1-1")
        self.assertEqual(detail["next"]["stage"], "R1")  # practice does not move the revision schedule
        self.assertEqual([e["kind"] for e in detail["practiceEntries"]], ["mains", "prelims"])  # newest first
        weak = self.call("post", "/api/topics/polity-1-1/practice", {"prelims": {"attempted": 10, "correct": 2, "wrong": 8}})
        self.assertIn("re-read", weak["repairs"][0])
        entry = self.call("get", "/api/topics/polity-1-1")["practiceEntries"][0]
        self.assertEqual((entry["kind"], entry["correct"]), ("prelims", 2))  # the weak set just logged
        self.call("delete", f"/api/topics/polity-1-1/practice/{entry['id']}")
        self.assertEqual(len(self.call("get", "/api/topics/polity-1-1")["practiceEntries"]), 2)
        subjects = self.call("get", "/api/subjects")["subjects"]
        polity = next(s for s in subjects if s["id"] == "polity")
        self.assertIsNotNone(polity["prelimsGrip"])
        self.assertEqual(self.call("get", "/api/roadmap")["answers"]["answers"]["GS2"], 1)

    def walk_to_r7(self, topic_id="polity-1-1"):
        self.learn(topic_id)
        for day in ("2026-12-08", "2026-12-10"):
            tracker.app.config["TODAY"] = day
            self.call("post", f"/api/topics/{topic_id}/retrieval", {"percent": 80})
        tracker.app.config["TODAY"] = "2026-12-14"

    def test_mains_check_marks_topic_ready_or_creates_repair(self):
        self.walk_to_r7()
        task = self.call("get", "/api/topics/polity-1-1")["task"]
        self.assertTrue(task["mainsCheck"])
        result = self.call("post", "/api/topics/polity-1-1/retrieval", {"mains": {"question": "Q", "marks": 4, "maxMarks": 10}, "mainsCheck": ["pyqs", "angles"]})
        self.assertFalse(result["mainsReady"])
        self.assertIn("Complete the Mains part of your notes", result["repairs"][0])
        self.call("delete", "/api/topics/polity-1-1/retrieval/last")
        result = self.call("post", "/api/topics/polity-1-1/retrieval",
                           {"mains": {"question": "Q", "marks": 5, "maxMarks": 10}, "mainsCheck": ["pyqs", "angles", "evidence", "wayforward", "structure", "updated"]})
        self.assertTrue(result["mainsReady"])
        detail = self.call("get", "/api/topics/polity-1-1")
        self.assertEqual(detail["mainsReady"], "2026-12-14")
        self.assertFalse(detail["task"].get("mainsCheck"))  # not asked again once ready
        self.assertEqual(self.call("get", "/api/roadmap")["mainsReady"]["ready"], 1)
        self.call("delete", "/api/topics/polity-1-1/retrieval/last")
        self.assertIsNone(self.call("get", "/api/topics/polity-1-1")["mainsReady"])  # undo reverts it

    def test_mains_check_can_be_redone_any_time(self):
        self.walk_to_r7()
        self.call("post", "/api/topics/polity-1-1/retrieval", {"mains": {"question": "Q", "marks": 5, "maxMarks": 10}, "mainsCheck": ["pyqs", "angles", "evidence"]})
        detail = self.call("get", "/api/topics/polity-1-1")
        self.assertEqual(detail["mainsLast"]["ticked"], ["pyqs", "angles", "evidence"])
        self.assertEqual(sum(1 for r in detail["repairs"] if not r["done"]), 1)
        tracker.app.config["TODAY"] = "2026-12-15"
        partial = self.call("post", "/api/topics/polity-1-1/mains-check", {"mainsCheck": ["pyqs", "angles", "evidence", "wayforward"]})
        self.assertFalse(partial["mainsReady"])
        repairs = [r for r in self.call("get", "/api/topics/polity-1-1")["repairs"] if not r["done"]]
        self.assertEqual(len(repairs), 1)  # the same task, now listing only what's left
        self.assertNotIn("way-forward", repairs[0]["note"])
        done = self.call("post", "/api/topics/polity-1-1/mains-check", {"mainsCheck": ["pyqs", "angles", "evidence", "wayforward", "structure", "updated"]})
        self.assertTrue(done["mainsReady"])
        detail = self.call("get", "/api/topics/polity-1-1")
        self.assertEqual(detail["mainsReady"], "2026-12-15")
        self.assertFalse(any(not r["done"] for r in detail["repairs"]))
        day = self.call("get", "/api/calendar/day/2026-12-15")
        self.assertTrue(any(i["type"] == "done-check" for i in day["done"]))

    def test_reset_clears_practice_and_mains_state(self):
        self.walk_to_r7()
        self.call("post", "/api/topics/polity-1-1/retrieval", {"mains": {"question": "Q", "marks": 5, "maxMarks": 10},
                                                              "mainsCheck": list(tracker.engine.MAINS_CHECK_KEYS)})
        self.call("post", "/api/topics/polity-1-1/reset")
        detail = self.call("get", "/api/topics/polity-1-1")
        self.assertEqual((detail["practiceEntries"], detail["mainsReady"], detail["mainsLast"]), ([], None, None))

    def test_calendar_keeps_done_work(self):
        self.learn("polity-1-1")
        tracker.app.config["TODAY"] = "2026-12-08"
        self.call("post", "/api/topics/polity-1-1/retrieval", {"prelims": {"attempted": 10, "correct": 8, "wrong": 1}})
        today = self.call("get", "/api/calendar/day/2026-12-08")
        done = [i for i in today["done"] if i["type"] == "done-retrieval"]
        self.assertEqual(len(done), 1)
        self.assertIn("Prelims 8/10", done[0]["detail"])
        month = self.call("get", "/api/calendar/2026/12")
        self.assertGreaterEqual(next(d for d in month["days"] if d["date"] == "2026-12-08")["done"], 1)
        tracker.app.config["TODAY"] = "2026-12-09"
        past = self.call("get", "/api/calendar/day/2026-12-08")
        self.assertTrue(any("Prelims 8/10" in (i.get("detail") or "") for i in past["items"]))

    def test_second_failure_asks_for_a_reread(self):
        self.learn("polity-1-1")
        tracker.app.config["TODAY"] = "2026-12-08"
        first = self.call("post", "/api/topics/polity-1-1/retrieval", {"percent": 30})
        self.assertIn("fix the gaps in your notes", first["repairs"][0])
        for day, score in (("2026-12-11", 80), ("2026-12-18", 80)):
            tracker.app.config["TODAY"] = day
            self.call("post", "/api/topics/polity-1-1/retrieval", {"percent": score})
        tracker.app.config["TODAY"] = "2026-12-25"
        second = self.call("post", "/api/topics/polity-1-1/retrieval", {"percent": 20})
        self.assertIn("re-read its section in the book", second["repairs"][0])

    def test_note_link_accepts_onenote_and_https(self):
        self.call("put", "/api/topics/polity-1-1", {"noteUrl": "onenote:https://d.docs.live.net/x/UPSC/Polity.one#Preamble"})
        self.assertTrue(self.call("get", "/api/topics/polity-1-1")["noteUrl"].startswith("onenote:"))
        self.call("put", "/api/topics/polity-1-1", {"noteUrl": "javascript:alert(1)"}, status=400)
        self.call("put", "/api/topics/polity-1-1", {"noteUrl": ""})
        self.assertIsNone(self.call("get", "/api/topics/polity-1-1")["noteUrl"])

    def test_learning_steps_include_subject_kickoff(self):
        start = next(i for i in self.call("get", "/api/today")["plan"]["items"] if i["type"] == "start")
        self.assertTrue(any("kick-off" in step for step in start["steps"]))
        self.assertTrue(any("blurt" in step for step in start["steps"]))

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
        self.assertEqual(settings["settings"]["sundayReservedHours"], 1.5)
        self.call("put", "/api/settings", {"sundayReservedHours": 3})
        self.assertEqual(self.call("get", "/api/settings")["settings"]["sundayReservedHours"], 3)
        self.call("put", "/api/settings", {"sundayReservedHours": 20}, status=400)
        self.call("put", "/api/settings", {"reviewsFolderUrl": "ftp://nope"}, status=400)
        self.call("put", "/api/settings", {"reviewsFolderUrl": "https://drive.google.com/drive/folders/x"})
        reviews = self.call("get", "/api/reviews")
        self.assertEqual(reviews["folderUrl"], "https://drive.google.com/drive/folders/x")
        self.assertIn(reviews["snapshot"]["cycle"], (None, "weekly", "biweekly", "monthly", "quarterly"))

    def test_review_index_keeps_topic_folders(self):
        index = tracker.parse_review_index({
            "folderUrl": "https://drive.google.com/drive/folders/root",
            "dateFolders": {"2026-12-20": "https://drive.google.com/drive/folders/d", "2026-12-27": "javascript:x"},
            "papers": [
                {"date": "2026-12-13", "cycle": "weekly", "title": "Question paper", "url": "https://drive.google.com/file/d/old"},
                {"date": "2026-12-20", "cycle": "biweekly", "group": "topic", "subject": "Polity and Governance",
                 "topic": "Preamble of the Constitution", "topicIds": ["polity-1-2"],
                 "folderUrl": "https://drive.google.com/drive/folders/t", "title": "Answer key", "url": "https://drive.google.com/file/d/k"},
                {"date": "2026-12-20", "cycle": "biweekly", "group": "cross", "topicIds": ["polity-1-2", "economy-1-1"],
                 "folderUrl": "ftp://bad", "title": "Question paper", "url": "https://drive.google.com/file/d/c"},
                {"date": "2026-12-20", "title": "No link", "url": "http://insecure"}]})
        self.assertEqual(index["dateFolders"], {"2026-12-20": "https://drive.google.com/drive/folders/d"})
        old, topic, cross = index["papers"]
        self.assertNotIn("group", old)
        self.assertEqual((topic["group"], topic["subject"], topic["topic"], topic["topicIds"], topic["folderUrl"]),
                         ("topic", "Polity and Governance", "Preamble of the Constitution", ["polity-1-2"],
                          "https://drive.google.com/drive/folders/t"))
        self.assertEqual((cross["group"], cross["subject"], cross["folderUrl"]), ("cross", None, None))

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
        cheats = self.call("get", "/api/docs/cheatsheets")["markdown"]
        for needle in ("Critically examine", "Bring out the relationship", "no directive", "Statement-I / II / III"):
            self.assertIn(needle, cheats)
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
