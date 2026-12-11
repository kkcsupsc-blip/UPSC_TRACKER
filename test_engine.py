import copy
import json
import os
import unittest

import engine

HERE = os.path.dirname(os.path.abspath(__file__))


def seed():
    with open(os.path.join(HERE, "data", "upsc_subjects_seed.json"), encoding="utf-8") as handle:
        data = json.load(handle)
    engine.migrate(data)
    data["settings"]["examDates"] = {"prelims": "2028-05-28", "mains": "2028-08-25"}
    return data


def learned_topic(completed="2027-01-01", retrievals=(), exam_type="both"):
    topic = {"id": "t1", "name": "Topic", "examType": exam_type, "status": "learned", "completionDate": completed,
             "retrievals": []}
    for index, (day, score) in enumerate(retrievals):
        topic["retrievals"].append({"id": str(index), "date": day, "score": score, "seq": index})
    return topic


class LifecycleTests(unittest.TestCase):
    def test_ladder_follows_scores(self):
        topic = learned_topic(retrievals=[("2027-01-02", 90), ("2027-01-05", 75)])
        state = engine.lifecycle(topic)
        # R1 on day 1 scored 90 -> R3 gap 2 x 1.5 = 3 days; R3 scored 75 -> R7 gap 4
        self.assertEqual([h["stage"] for h in state["history"]], ["R1", "R3"])
        self.assertEqual(state["history"][0]["gap"], 3)
        self.assertEqual(state["stage"], "R7")
        self.assertEqual(state["due"], "2027-01-09")

    def test_low_score_resets_through_recovery_then_retries_failed_stage(self):
        topic = learned_topic(retrievals=[("2027-01-02", 80), ("2027-01-04", 80), ("2027-01-08", 40),
                                          ("2027-01-11", 80), ("2027-01-18", 80)])
        state = engine.lifecycle(topic)
        self.assertEqual([h["stage"] for h in state["history"]], ["R1", "R3", "R7", "RC1", "RC2"])
        self.assertEqual(state["history"][2]["outcome"], "reset")
        self.assertEqual(state["stage"], "R7")
        self.assertEqual(state["due"], "2027-01-25")

    def test_mid_score_shortens_gap(self):
        topic = learned_topic(retrievals=[("2027-01-02", 60)])
        state = engine.lifecycle(topic)
        self.assertEqual(state["history"][0]["gap"], 1)  # 2 x 0.6 rounds to 1
        self.assertEqual(state["history"][0]["outcome"], "shortened")

    def test_late_retrieval_is_not_extended(self):
        topic = learned_topic(retrievals=[("2027-01-08", 95)])  # due 01-02, 6 days late
        state = engine.lifecycle(topic)
        self.assertEqual(state["history"][0]["late"], 6)
        self.assertEqual(state["history"][0]["gap"], 2)

    def test_very_late_retrieval_needs_seventy_percent(self):
        topic = learned_topic(retrievals=[("2027-01-20", 65)])  # 18 days late
        self.assertEqual(engine.lifecycle(topic)["stage"], "RC1")
        topic = learned_topic(retrievals=[("2027-01-20", 72)])
        self.assertEqual(engine.lifecycle(topic)["stage"], "R3")

    def test_off_days_do_not_count_as_late(self):
        off = frozenset(["2027-01-03", "2027-01-04", "2027-01-05", "2027-01-06"])
        topic = learned_topic(retrievals=[("2027-01-06", 90)])
        state = engine.lifecycle(topic, off)
        self.assertEqual(state["history"][0]["late"], 0)
        self.assertEqual(state["history"][0]["gap"], 3)

    def test_maintenance_gap_is_capped(self):
        topic = learned_topic()
        topic["id"] = "x1"  # a topic whose spread nudge is positive (135 + 20 would pass the cap)
        for score in [75] * 8 + [95]:  # each revision done on its due day
            due = engine.lifecycle(topic)["due"]
            topic["retrievals"].append({"id": str(len(topic["retrievals"])), "date": due, "score": score,
                                        "seq": len(topic["retrievals"])})
        state = engine.lifecycle(topic)
        self.assertEqual(state["history"][-1]["stage"], "M4")  # 90 x 1.5 = 135 (+/- spread), capped
        self.assertEqual(state["history"][-1]["gap"], 120)
        self.assertEqual(state["stage"], "M5")

    def test_long_gaps_are_spread_per_topic(self):
        # Same history, different topics: the M gaps differ by a fixed nudge of at most 15%.
        gaps = set()
        for n in range(12):
            topic = learned_topic()
            topic["id"] = f"polity-3-{n}"
            for _ in range(7):
                due = engine.lifecycle(topic)["due"]
                topic["retrievals"].append({"id": str(len(topic["retrievals"])), "date": due, "score": 75,
                                            "seq": len(topic["retrievals"])})
            gap = engine.lifecycle(topic)["history"][-1]["gap"]  # the gap after M2 (base 90)
            self.assertTrue(76 <= gap <= 104, gap)
            gaps.add(gap)
        self.assertGreater(len(gaps), 4)
        # Short ladder gaps are never nudged.
        self.assertEqual(engine.spread_days("polity-3-1", "R7", 8), 0)

    def test_stage_minutes_scale_with_actual_learning(self):
        self.assertEqual(engine.stage_minutes("R1", 2), 20)
        self.assertEqual(engine.stage_minutes("R1", 10), 45)
        self.assertEqual(engine.stage_minutes("M3", 4), 12)

    def test_stage_tasks_integrate_mains(self):
        both = {"examType": "both"}
        prelims_only = {"examType": "prelims"}
        self.assertTrue(engine.stage_task(both, {}, "R7")["answer"])
        self.assertEqual(engine.stage_task(prelims_only, {}, "R7")["practice"], "prelims")
        self.assertEqual(engine.stage_task(both, {}, "R7")["practice"], "mains")
        self.assertEqual(engine.stage_task(both, {}, "R30")["practice"], "both")
        self.assertTrue(engine.stage_task(both, {}, "M2")["answer"])
        self.assertFalse(engine.stage_task(both, {}, "M1")["answer"])
        self.assertIn("Paper I thinker", " ".join(engine.stage_task({"examType": "mains"}, {"id": "sociology-2"}, "R15")["steps"]))

    def test_normalize_score(self):
        self.assertEqual(engine.normalize_score({"percent": 80}), (80.0, "recall"))
        self.assertEqual(engine.normalize_score({"correct": 9, "total": 12}), (75.0, "recall"))
        self.assertEqual(engine.normalize_score({"rubric": 7}), (80, "rubric"))
        self.assertEqual(engine.score_multiplier(engine.normalize_score({"rubric": 8})[0]), 1.5)
        self.assertEqual(engine.score_multiplier(engine.normalize_score({"rubric": 5})[0]), 0.6)
        self.assertLess(engine.normalize_score({"rubric": 3})[0], 50)
        self.assertEqual(engine.normalize_score({"rating": "hard"}), (55, "self"))
        with self.assertRaises(ValueError):
            engine.normalize_score({})
        with self.assertRaises(ValueError):
            engine.normalize_score({"correct": 5, "total": 3})

    def test_health(self):
        green = learned_topic(retrievals=[("2027-01-02", 90)])
        self.assertEqual(engine.topic_health(green, "2027-01-03", frozenset()), "green")
        self.assertEqual(engine.topic_health(green, "2027-01-08", frozenset()), "amber")
        self.assertEqual(engine.topic_health(green, "2027-01-30", frozenset()), "red")
        self.assertEqual(engine.topic_health(green, "2027-01-03", frozenset(), open_repairs=3), "red")


class PracticeTests(unittest.TestCase):
    def test_prelims_net_uses_upsc_marking(self):
        self.assertEqual(engine.prelims_net(10, 7, 3), 60.0)   # (14 - 2) / 20
        self.assertEqual(engine.prelims_net(10, 10, 0), 100.0)

    def test_practice_score_drives_the_gap(self):
        self.assertEqual(engine.practice_score({"attempted": 10, "correct": 9, "wrong": 1}), 88)   # strong
        self.assertEqual(engine.practice_score({"attempted": 10, "correct": 7, "wrong": 3}), 75)   # good
        self.assertEqual(engine.practice_score({"attempted": 10, "correct": 3, "wrong": 7}), 40)   # weak -> reset
        self.assertEqual(engine.practice_score(mains={"marks": 6, "maxMarks": 10}), 88)
        self.assertEqual(engine.practice_score(mains={"marks": 2, "maxMarks": 10}), 40)
        self.assertEqual(engine.practice_score({"attempted": 10, "correct": 9, "wrong": 1}, {"marks": 3, "maxMarks": 10}), 74.0)
        self.assertIsNone(engine.practice_score())

    def test_validate_practice(self):
        prelims, mains = engine.validate_practice({"prelims": {"attempted": "10", "correct": "6", "wrong": "3"},
                                                   "mains": {"question": "Discuss…", "marks": "4", "maxMarks": "10"}})
        self.assertEqual(prelims, {"attempted": 10, "correct": 6, "wrong": 3})
        self.assertEqual((mains["marks"], mains["maxMarks"]), (4.0, 10.0))
        self.assertEqual(engine.validate_practice({}), (None, None))
        for bad in ({"prelims": {"attempted": 5, "correct": 4, "wrong": 3}}, {"prelims": {"correct": 2}},
                    {"mains": {"question": "x", "marks": 12, "maxMarks": 10}}, {"mains": {"question": "x"}}):
            with self.assertRaises(ValueError):
                engine.validate_practice(bad)

    def test_summary_grip_band_advice_and_recency(self):
        topic = learned_topic(retrievals=[("2027-01-02", 80)])
        topic["practice"] = [
            {"id": "a", "date": "2027-01-02", "kind": "prelims", "attempted": 10, "correct": 3, "wrong": 6},
            {"id": "b", "date": "2027-03-01", "kind": "prelims", "attempted": 10, "correct": 9, "wrong": 1},
            {"id": "c", "date": "2027-01-10", "kind": "mains", "question": "Q1", "marks": 3, "maxMarks": 10, "comment": ""},
            {"id": "d", "date": "2027-02-20", "kind": "mains", "question": "Q2", "marks": 5, "maxMarks": 10, "comment": ""},
        ]
        summary = engine.practice_summary(topic, "2027-03-02")
        prelims, mains = summary["prelims"], summary["mains"]
        self.assertEqual((prelims["attempted"], prelims["correct"], prelims["wrong"], prelims["skipped"]), (20, 12, 7, 1))
        self.assertGreater(prelims["grip"], prelims["net"])  # the recent strong set counts more
        self.assertEqual(prelims["band"], "good")
        self.assertEqual(len(prelims["trend"]), 2)
        self.assertTrue(any("wrong" in tip.lower() for tip in prelims["advice"]))
        self.assertEqual(mains["answers"], 2)
        self.assertEqual(mains["change"], 20.0)
        self.assertIn(mains["band"], ("good", "strong"))

    def test_mains_entries_count_as_answers(self):
        data = seed()
        polity = next(s for s in data["subjects"] if s["id"] == "polity")
        polity["topics"][0]["practice"] = [{"id": "m", "date": "2027-01-01", "kind": "mains", "marks": 4, "maxMarks": 10}]
        self.assertEqual(engine.answers_by_paper(data)["answers"]["GS2"], 1)


class LaneTests(unittest.TestCase):
    def setUp(self):
        self.data = seed()

    def lanes(self, day):
        return engine.day_lanes(self.data, day)

    def test_week_template_before_current_affairs_opens(self):
        # Until Polity + Economy are learned (or the cap date), CA time goes to learning.
        self.assertEqual(self.lanes("2026-12-07")["lanes"], {"rev": 30, "learn": 210})
        self.assertEqual(self.lanes("2026-12-12")["lanes"], {"learn": 300, "rev": 180})
        # Sunday: 1.5 of the 8 hours are reserved (taken from the buffer); learning, test and error log stay.
        sunday = self.lanes("2026-12-13")
        self.assertEqual(sunday["lanes"], {"learn": 120, "test": 180, "errlog": 60, "buffer": 30})
        self.assertEqual((sunday["budget"], sunday["reservedMinutes"]), (390, 90))

    def test_sunday_reserved_block(self):
        # With no reserve, Sunday keeps its full template.
        self.data["settings"]["sundayReservedHours"] = 0
        sunday = self.lanes("2026-12-13")
        self.assertEqual(sunday["lanes"], {"learn": 120, "test": 180, "errlog": 60, "buffer": 120})
        self.assertNotIn("reservedMinutes", sunday)
        # 2 hours reserved: the buffer goes first, then learning.
        self.data["settings"]["sundayReservedHours"] = 2
        self.assertEqual(self.lanes("2026-12-13")["lanes"], {"learn": 120, "test": 180, "errlog": 60})
        self.data["settings"]["sundayReservedHours"] = 5
        # Saturdays and weekdays are untouched.
        self.assertEqual(self.lanes("2026-12-12")["lanes"], {"learn": 300, "rev": 180})
        self.assertNotIn("reservedMinutes", self.lanes("2026-12-12"))
        # Later phases keep the test or mock longest.
        self.assertEqual(self.lanes("2028-04-30")["lanes"], {"mock": 120, "review": 60})
        self.assertEqual(self.lanes("2028-06-04")["lanes"], {"essay": 180})
        # Interview phase: the short day already leaves the hours free.
        self.assertEqual(self.lanes("2028-09-10")["lanes"], {"ca": 30, "interview": 90})
        # Never more than the day has; off days stay off.
        self.data["settings"]["sundayReservedHours"] = 12
        self.assertEqual(self.lanes("2026-12-13")["lanes"], {})
        self.data["offDays"] = ["2026-12-13"]
        self.assertEqual(self.lanes("2026-12-13")["mode"], "off")

    def test_saturday_reserved_block(self):
        self.data["settings"]["saturdayReservedHours"] = 2
        saturday = self.lanes("2026-12-12")
        self.assertEqual(saturday["lanes"], {"learn": 180, "rev": 180})    # taken from learning first
        self.assertEqual(saturday["reservedMinutes"], 120)
        self.assertNotIn("review", saturday)
        self.assertEqual(self.lanes("2026-12-13")["reservedMinutes"], 90)   # Sunday keeps its own setting

    def test_reserved_block_has_no_tracker_work(self):
        plan = engine.build_plan(self.data, "2026-12-07")
        for day in ("2026-12-13", "2027-03-07", "2027-07-04"):
            info = plan["days"][day]
            reserved = [i for i in info["items"] if i["lane"] == "reserved"]
            self.assertEqual([(i["type"], i["minutes"]) for i in reserved], [("reserved", 90)])
            self.assertEqual(info["lanesPlanned"]["reserved"], 90)
            others = sum(i["minutes"] for i in info["items"] if i["lane"] != "reserved")
            self.assertLessEqual(others, 390, day)

    def test_week_template_with_current_affairs_open(self):
        lanes = lambda day, state: engine.day_lanes(self.data, day, ca_state=state)["lanes"]
        self.assertEqual(lanes("2026-12-07", "open"), {"rev": 30, "learn": 165, "ca": 45})
        self.assertEqual(lanes("2026-12-12", "open"), {"learn": 240, "rev": 180, "ca": 60})
        self.assertEqual(lanes("2026-12-12", "catchup"), {"learn": 180, "rev": 180, "ca": 120})
        self.assertEqual(lanes("2026-12-07", "catchup"), {"rev": 30, "learn": 165, "ca": 45})

    def test_streams_by_weekday_and_split_switch(self):
        settings = engine.settings_of(self.data)
        self.assertEqual([engine.learning_stream(day, settings) for day in
                          ("2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13")],
                         ["gs", "gs", "s2", "gs", "s2", "gs", "s2"])
        saturdays = [engine.learning_stream(day, settings) for day in ("2027-09-04", "2027-09-11")]
        self.assertEqual(sorted(saturdays), ["gs", "s2"])

    def test_reset_week_lightens_weekdays_only(self):
        # Week 10 from the Monday of the start week (7 Dec 2026) begins 8 Feb 2027.
        self.assertEqual(self.lanes("2027-02-08")["mode"], "reset")
        self.assertEqual(self.lanes("2027-02-08")["lanes"], {"rev": 75})  # CA not open yet: its time goes to revision
        self.assertEqual(engine.day_lanes(self.data, "2027-02-08", ca_state="open")["lanes"], {"rev": 30, "ca": 45})
        self.assertEqual(self.lanes("2027-02-13")["mode"], "normal")

    def test_off_day_and_phases(self):
        self.data["offDays"] = ["2026-12-08"]
        self.assertEqual(self.lanes("2026-12-08")["mode"], "off")
        kd = engine.key_dates(engine.settings_of(self.data))
        self.assertEqual((kd["lock"], kd["cutoff"]), ("2028-04-27", "2028-03-28"))
        self.assertEqual(self.lanes("2028-03-28")["mode"], "sweep")
        self.assertIn("sweep", self.lanes("2028-03-28")["lanes"])
        self.assertEqual(self.lanes("2028-04-27")["mode"], "lock")
        self.assertEqual(self.lanes("2028-06-05")["mode"], "mains")
        self.assertEqual(self.lanes("2028-09-10")["mode"], "interview")

    def test_sunday_rotation(self):
        kd = engine.key_dates(engine.settings_of(self.data))
        titles = [engine.sunday_test(day, kd)["title"] for day in ("2027-07-04", "2027-07-11", "2027-07-18", "2027-07-25")]
        self.assertEqual(titles[0], "Prelims sectional + answers")
        self.assertEqual(titles[1], "Full Mains paper · GS1")
        self.assertEqual(titles[2], "Essay + Sociology answers")
        self.assertTrue(titles[3].startswith("Full Sociology paper"))
        self.assertEqual(engine.sunday_test("2028-04-02", kd)["title"], "Full Prelims mock")


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.data = seed()

    def test_fresh_plan_suggests_first_topic_in_each_stream(self):
        plan = engine.build_plan(self.data, "2026-12-07")
        monday = plan["days"]["2026-12-07"]["items"]
        start = [item for item in monday if item["type"] == "start"]
        self.assertEqual(len(start), 1)
        self.assertEqual(start[0]["subjectId"], "polity")
        wednesday = plan["days"]["2026-12-09"]["items"]
        self.assertTrue(any(item.get("subjectId") == "sociology-1" for item in wednesday if item["lane"] == "learn"))

    def test_projection_meets_blueprint_targets(self):
        # The blueprint targets were set before the Sunday reserved block existed.
        self.data["settings"]["sundayReservedHours"] = 0
        projection = engine.build_plan(self.data, "2026-12-07")["projection"]
        by_id = {subject["id"]: subject for subject in projection["subjects"]}
        for subject_id in ("polity", "economy", "geography", "environment", "sociology-1", "sociology-2"):
            self.assertIsNotNone(by_id[subject_id]["projectedDate"])
            self.assertGreater(by_id[subject_id]["slackDays"], -10, subject_id)
        self.assertTrue(projection["pool"]["fits"])
        gate = next(g for g in projection["gates"] if g["id"] == "mains-ready")
        self.assertEqual(gate["status"], "on-track")

    def test_projection_with_sunday_reserved_block(self):
        # The Sunday reserve and the monthly-review Saturdays slow learning; the early subjects and both gates stay on track.
        projection = engine.build_plan(self.data, "2026-12-07")["projection"]
        by_id = {subject["id"]: subject for subject in projection["subjects"]}
        for subject_id in ("polity", "economy"):
            self.assertGreaterEqual(by_id[subject_id]["slackDays"], 0, subject_id)
        self.assertTrue(projection["pool"]["fits"])
        self.assertTrue(all(g["status"] == "on-track" for g in projection["gates"]))

    def test_active_topic_is_planned_but_never_auto_finished_today(self):
        topic = self.data["subjects"][4]["topics"][0]  # polity first topic
        topic["status"] = "learning"
        plan = engine.build_plan(self.data, "2026-12-07")
        learn = [i for i in plan["days"]["2026-12-07"]["items"] if i["type"] == "learning"]
        self.assertEqual(learn[0]["topicId"], topic["id"])
        self.assertEqual(len(learn), 1)

    def test_due_retrieval_and_overdue_backlog_guard(self):
        polity = next(s for s in self.data["subjects"] if s["id"] == "polity")
        for index, topic in enumerate(polity["topics"][:20]):
            topic.update({"status": "learned", "completionDate": "2026-11-01", "retrievals": []})
        plan = engine.build_plan(self.data, "2026-12-07")
        today = plan["days"]["2026-12-07"]
        self.assertTrue(today["guard"]["gs"])
        retrievals = [i for i in today["items"] if i["type"] == "retrieval"]
        self.assertTrue(retrievals)
        self.assertTrue(all(i["stage"] == "R1" for i in retrievals))
        self.assertFalse(any(i["type"] in ("learning", "start") and i["stream"] == "gs" for i in today["items"]))
        self.assertGreater(today["backlogCount"], 0)

    def test_repairs_are_scheduled_in_revision(self):
        self.data["repairs"] = [{"id": "r1", "topicId": "polity-1-1", "category": "concept", "note": "fix",
                                 "created": "2026-12-05", "due": "2026-12-07", "done": False}]
        today = engine.build_plan(self.data, "2026-12-07")["days"]["2026-12-07"]
        self.assertTrue(any(i["type"] == "repair" and i["repairId"] == "r1" for i in today["items"]))

    def test_lock_month_has_no_learning(self):
        plan = engine.build_plan(self.data, "2026-12-07")
        for day in ("2028-04-28", "2028-05-06", "2028-05-20"):
            if day in plan["days"]:
                self.assertFalse(any(i["type"] in ("learning", "start") for i in plan["days"][day]["items"]))
        lock = engine.build_plan(self.data, "2028-04-28")["days"]["2028-04-28"]
        self.assertEqual(lock["mode"], "lock")
        self.assertTrue(any(i["lane"] == "sweep" for i in lock["items"]))

    def test_answers_by_paper(self):
        polity = next(s for s in self.data["subjects"] if s["id"] == "polity")
        polity["topics"][0]["retrievals"] = [{"date": "2027-01-01", "answer": True}]
        self.data["tests"] = [{"kind": "mains-gs2", "paper": "GS2", "answers": 20}]
        counts = engine.answers_by_paper(self.data)
        self.assertEqual(counts["answers"]["GS2"], 21)
        self.assertEqual(counts["fullPapers"]["GS2"], 1)


class MigrationTests(unittest.TestCase):
    def test_review_hours_resize(self):
        data = engine.default_data()
        settings = data["settings"]
        del settings["reviewMinWeeks"]
        settings.update(sundayReservedHours=5, monthlyReviewHours=4, quarterlyReviewHours=6)
        self.assertTrue(engine.migrate(data))
        # Old defaults move to the new sizes; a value the user chose (quarterly 6 h) is kept.
        self.assertEqual((settings["sundayReservedHours"], settings["monthlyReviewHours"], settings["quarterlyReviewHours"]), (1.5, 3, 6))
        self.assertEqual(settings["reviewMinWeeks"], 6)
        settings["sundayReservedHours"] = 5          # changed again later by the user: left alone
        self.assertFalse(engine.migrate(data))
        self.assertEqual(settings["sundayReservedHours"], 5)

    def test_v3_progress_is_preserved(self):
        v3 = {"version": 3, "settings": {"weekdayHours": 6, "examDates": {"prelims": "2028-05-20", "mains": ""},
                                         "planner": {}, "intervals": {}},
              "subjects": [{"id": "polity", "name": "Polity", "studyStream": "gs", "topics": [
                  {"id": "p1", "name": "A", "status": "pipeline-complete", "completionDate": "2026-11-01",
                   "estimatedHours": 4, "roi": "high"},
                  {"id": "p2", "name": "B", "status": "learning", "startDate": "2026-11-20"},
                  {"id": "p3", "name": "C", "status": "not-started"}]},
                  {"id": "x", "name": "Optional Extra", "studyStream": "optional", "topics": []}],
              "completedRevisions": {"p1_R1": {"completedAt": "2026-11-02", "confidence": 3}},
              "studyLogs": [{"id": "l", "topicId": "p1", "date": "2026-11-01", "hours": 3, "stage": "learning"}],
              "holidays": ["2026-12-25"], "assessmentAttempts": [{"id": "a", "voided": True}], "repairItems": []}
        self.assertTrue(engine.migrate(v3))
        self.assertFalse(engine.migrate(v3))
        topics = {t["id"]: t for t in v3["subjects"][0]["topics"]}
        self.assertEqual(topics["p1"]["status"], "learned")
        self.assertEqual(topics["p1"]["retrievals"][0]["score"], 88)
        self.assertNotIn("estimatedHours", topics["p1"])
        self.assertEqual(topics["p2"]["status"], "learning")
        self.assertEqual(v3["subjects"][0]["budgetHours"], 120)
        self.assertEqual(v3["subjects"][1]["stream"], "s2")
        self.assertEqual(v3["settings"]["examDates"]["prelims"], "2028-05-20")
        self.assertEqual(v3["settings"]["weekdayHours"], 4)
        self.assertEqual(v3["offDays"], ["2026-12-25"])
        self.assertEqual(v3["tests"], [])
        self.assertNotIn("completedRevisions", v3)
        self.assertEqual(v3["studyLogs"][0]["kind"], "learning")


class CurrentAffairsGateTests(unittest.TestCase):
    def setUp(self):
        self.data = seed()
        self.settings = engine.settings_of(self.data)

    def learn_subject(self, subject_id, day):
        subject = next(s for s in self.data["subjects"] if s["id"] == subject_id)
        for topic in subject["topics"]:
            topic.update(status="learned", completionDate=day)

    def test_locked_until_cap_when_gate_subjects_unfinished(self):
        status = engine.ca_status(self.data, "2026-12-07")
        self.assertEqual((status["state"], status["unlockDate"]), ("locked", "2027-07-01"))

    def test_opens_day_after_polity_and_economy_are_learned(self):
        self.learn_subject("polity", "2027-02-10")
        self.assertEqual(engine.ca_unlock_date(self.data, self.settings), "2027-07-01")  # economy still pending
        self.learn_subject("economy", "2027-04-20")
        self.assertEqual(engine.ca_unlock_date(self.data, self.settings), "2027-04-21")
        status = engine.ca_status(self.data, "2027-04-21")
        self.assertEqual(status["state"], "catchup")
        self.assertEqual(status["backlog"], ["2026-12", "2027-01", "2027-02", "2027-03", "2027-04"])

    def test_ticking_magazines_clears_catch_up(self):
        self.learn_subject("polity", "2027-02-10")
        self.learn_subject("economy", "2027-03-15")
        self.data["caMonthsDone"] = ["2026-12", "2027-01", "2027-02", "2027-03"]
        self.assertEqual(engine.ca_status(self.data, "2027-03-20")["state"], "open")

    def test_plan_opens_ca_when_projection_finishes_gate_subjects(self):
        plan = engine.build_plan(self.data, "2026-12-07")
        unlock = plan["projection"]["ca"]["projectedUnlock"]
        economy = next(s for s in plan["projection"]["subjects"] if s["id"] == "economy")
        self.assertEqual(unlock, engine.add_days(economy["projectedDate"], 1))
        before = plan["days"][engine.add_days(unlock, -3)]
        self.assertFalse(any(i["lane"] == "ca" for i in before["items"]))
        saturdays = [day for day, p in plan["days"].items() if day >= unlock and engine.d(day).weekday() == 5][:2]
        first = plan["days"][saturdays[0]]
        catchup = next(i for i in first["items"] if i["lane"] == "ca")
        self.assertTrue(catchup["title"].startswith("Monthly magazine catch-up"))
        self.assertEqual(catchup["minutes"], 120)
        weekday = next(day for day, p in plan["days"].items() if day >= unlock and engine.d(day).weekday() < 5
                       and p["mode"] == "normal")
        self.assertTrue(any(i["lane"] == "ca" and "UPSC Key" in i["title"] for i in plan["days"][weekday]["items"]))

    def test_locked_period_gives_more_learning_than_open_ca(self):
        open_data = seed()
        open_data["settings"]["caCapDate"] = "2026-12-01"
        early = engine.build_plan(self.data, "2026-12-07")["projection"]["subjects"]
        late = engine.build_plan(open_data, "2026-12-07")["projection"]["subjects"]
        polity_locked = next(s for s in early if s["id"] == "polity")["projectedDate"]
        polity_open = next(s for s in late if s["id"] == "polity")["projectedDate"]
        self.assertLess(polity_locked, polity_open)


class SingleActiveTests(unittest.TestCase):
    def test_extra_learning_topics_in_a_stream_are_parked_with_reason(self):
        data = seed()
        economy = next(s for s in data["subjects"] if s["id"] == "economy")
        environment = next(s for s in data["subjects"] if s["id"] == "environment")
        sociology = next(s for s in data["subjects"] if s["id"] == "sociology-1")
        for topic in (economy["topics"][0], economy["topics"][1], environment["topics"][0], sociology["topics"][0]):
            topic["status"] = "learning"
        data["studyLogs"] = [{"topicId": economy["topics"][1]["id"], "hours": 1.0, "kind": "learning", "date": "2026-12-02"}]
        self.assertTrue(engine.migrate(data))
        self.assertEqual(economy["topics"][1]["status"], "learning")  # most logged time stays active
        self.assertEqual(economy["topics"][0]["status"], "parked")
        self.assertEqual(environment["topics"][0]["status"], "parked")
        self.assertIn("one active topic", environment["topics"][0]["parkedReason"])
        self.assertEqual(sociology["topics"][0]["status"], "learning")  # other stream untouched
        self.assertFalse(engine.migrate(data))

    def test_parked_topics_still_count_in_projection(self):
        data = seed()
        economy = next(s for s in data["subjects"] if s["id"] == "economy")
        economy["topics"][0]["status"] = "learning"
        economy["topics"][1].update(status="parked", parkedReason="waiting for book")
        plan = engine.build_plan(data, "2026-12-07")
        by_id = {s["id"]: s for s in plan["projection"]["subjects"]}
        self.assertIsNotNone(by_id["economy"]["projectedDate"])
        self.assertTrue(all(g["projected"] for g in plan["projection"]["gates"]))

    def test_today_suggests_unparked_topic_first(self):
        data = seed()
        polity = next(s for s in data["subjects"] if s["id"] == "polity")
        polity["topics"][0].update(status="parked", parkedReason="later")
        items = engine.build_plan(data, "2026-12-07")["days"]["2026-12-07"]["items"]
        start = next(i for i in items if i["type"] == "start")
        self.assertEqual(start["topicId"], polity["topics"][1]["id"])
        self.assertTrue(start["title"].startswith("Start next"))

    def test_running_timer_wins(self):
        data = seed()
        economy = next(s for s in data["subjects"] if s["id"] == "economy")
        economy["topics"][0]["status"] = "learning"
        economy["topics"][2].update(status="learning", timerStartedAt="2026-12-02T03:00:00+00:00")
        engine.migrate(data)
        self.assertEqual(economy["topics"][2]["status"], "learning")
        self.assertEqual(economy["topics"][0]["status"], "parked")


if __name__ == "__main__":
    unittest.main()
