import copy
import json
import os
import unittest

import engine

HERE = os.path.dirname(os.path.abspath(__file__))
# The only fields an update may change.
SUBJECT_FIELDS = {"sourceDocument", "resources", "topics"}
TOPIC_FIELDS = {"source", "notes"}


def load(name):
    with open(os.path.join(HERE, "data", name), encoding="utf-8") as handle:
        return json.load(handle)


def tracker():
    data = load("upsc_subjects_seed.json")
    engine.migrate(data)
    engine.add_subject_batches(data)
    engine.add_topic_links(data)
    return data


def by_id(data):
    return {s["id"]: s for s in data["subjects"]}


def topic(data, topic_id):
    return next(t for _, t in engine.all_topics(data) if t["id"] == topic_id)


class ContentUpdateTests(unittest.TestCase):
    def test_file_covers_every_subject_and_topic(self):
        batch, data = load("alignment_2028.json")["subjects"], tracker()
        self.assertEqual(set(batch), {s["id"] for s in data["subjects"]})
        for subject in data["subjects"]:
            update = batch[subject["id"]]
            self.assertEqual(set(update["topics"]), {t["id"] for t in subject["topics"]})
            self.assertEqual(engine._resource_key(update["replacesResources"]), engine._resource_key(subject["resources"]))
            self.assertEqual({r["tier"] for r in update["resources"]}, {"foundation", "spine", "depth"})
            for item in update["resources"]:
                # The edit form's limits; it also splits a line on an em dash.
                self.assertTrue(len(item["title"]) <= 200 and len(item["scope"]) <= 300 and len(item["reason"]) <= 300)
                self.assertNotIn("\u2014", item["title"] + item["scope"])
            pages = [update["topics"][t["id"]]["page"] for t in subject["topics"]]
            self.assertEqual(pages, sorted(pages))

    def test_only_books_and_notes_change(self):
        data = tracker()
        learned = topic(data, "polity-3-3")
        learned.update(status="learned", startDate="2026-12-10", completionDate="2026-12-12", learningSeconds=7200,
                       retrievals=[{"id": "r1", "date": "2026-12-13", "stage": "R1", "score": 70}],
                       noteUrl="https://example.com", practice=[{"id": "p1"}])
        data["studyLogs"] = [{"id": "l1", "topicId": "polity-3-3", "date": "2026-12-10", "hours": 2, "kind": "learning"}]
        before = copy.deepcopy(data)
        self.assertTrue(engine.apply_content_updates(data))
        self.assertEqual({k: v for k, v in data.items() if k not in ("subjects", "contentUpdates")},
                         {k: v for k, v in before.items() if k not in ("subjects", "contentUpdates")})
        self.assertEqual([s["id"] for s in data["subjects"]], [s["id"] for s in before["subjects"]])
        for old, new in zip(before["subjects"], data["subjects"]):
            self.assertEqual({k: v for k, v in old.items() if k not in SUBJECT_FIELDS},
                             {k: v for k, v in new.items() if k not in SUBJECT_FIELDS})
            for old_topic, new_topic in zip(old["topics"], new["topics"], strict=True):
                self.assertEqual({k: v for k, v in old_topic.items() if k not in TOPIC_FIELDS},
                                 {k: v for k, v in new_topic.items() if k not in TOPIC_FIELDS})
                for key in ("code", "name", "layerNumber", "layerName"):
                    self.assertEqual(old_topic["source"][key], new_topic["source"][key])
        self.assertIn("2028 addition: Attorney General", topic(data, "polity-3-3")["notes"])

    def test_books_follow_the_final_map(self):
        data = tracker()
        engine.apply_content_updates(data)
        spine = {s["id"]: " ".join(r["title"] for r in s["resources"] if r["tier"] == "spine") for s in data["subjects"]}
        self.assertIn("Governance in India", spine["polity"])
        self.assertIn("Vol 2", spine["sociology-2"])
        self.assertIn("Leong", spine["geography"])
        self.assertNotIn("PMF", spine["environment"])
        titles = " ".join(r["title"] for s in data["subjects"] for r in s["resources"])
        for dropped in ("Vikash Ranjan", "PMF", "Subba Rao", "NIOS", "MSO-001"):
            self.assertNotIn(dropped, titles)

    def test_applies_once_and_keeps_later_edits(self):
        data = tracker()
        engine.apply_content_updates(data)
        by_id(data)["economy"]["resources"] = [{"tier": "spine", "title": "My book", "scope": "", "reason": ""}]
        topic(data, "polity-3-3")["notes"] = "Mine"
        before = copy.deepcopy(data)
        self.assertFalse(engine.apply_content_updates(data))
        self.assertEqual(data, before)

    def test_users_own_books_and_notes_are_kept(self):
        data = tracker()
        mine = [{"tier": "spine", "title": "My book", "scope": "", "reason": ""}]
        by_id(data)["economy"]["resources"] = copy.deepcopy(mine)
        topic(data, "polity-3-3")["notes"] = "My own line"
        engine.apply_content_updates(data)
        self.assertEqual(by_id(data)["economy"]["resources"], mine)
        self.assertTrue(topic(data, "polity-3-3")["notes"].startswith("My own line\n2028 addition: "))

    def test_note_page_matches_source_page(self):
        data = tracker()
        engine.apply_content_updates(data)
        for _, item in engine.all_topics(data):
            self.assertTrue(item["notes"].split("\n")[0].endswith(f"| PDF page {item['source']['page']}"), item["id"])
            self.assertIn("_2028.pdf", item["source"]["document"])

    def test_deleted_and_own_subjects_are_left_alone(self):
        data = tracker()
        data["subjects"] = [s for s in data["subjects"] if s["id"] != "ethics"]
        own = {"id": "essay", "name": "Essay", "topics": []}
        engine._subject_shape(own, 20)
        data["subjects"].append(copy.deepcopy(own))
        engine.apply_content_updates(data)
        self.assertNotIn("ethics", by_id(data))
        self.assertEqual(by_id(data)["essay"], own)

    def test_empty_tracker_is_left_alone(self):
        data = engine.default_data()
        self.assertFalse(engine.apply_content_updates(data))
        self.assertNotIn("contentUpdates", data)


class DateUpdateTests(unittest.TestCase):
    def live(self):
        data = tracker()
        data["settings"] = {**data.get("settings", {}), "startDate": "2026-12-14", "splitSwitchDate": "2027-09-01"}
        targets = load("start_dates_2027_01.json")["targets"]
        for subject in data["subjects"]:
            subject["targetDate"] = targets[subject["id"]]["from"]
        return data

    def test_every_subject_moves_and_nothing_is_planned_before_the_start(self):
        data, targets = self.live(), load("start_dates_2027_01.json")["targets"]
        self.assertTrue(engine.apply_date_updates(data))
        for key in ("startDate", "extraGsFrom", "dailyPracticeFrom"):
            self.assertEqual(data["settings"][key], "2027-01-03")
        final = {k: v["to"] for k, v in targets.items()}
        for name in ("extra_hours_2027_01.json", "saturday_split_2027_09.json", "start_dates_2027_01_03.json"):
            later = load(name)["targets"]
            self.assertEqual({k: v["from"] for k, v in later.items()}, {k: final[k] for k in later})
            final.update({k: v["to"] for k, v in later.items()})
        self.assertEqual({s["id"]: s["targetDate"] for s in data["subjects"]}, final)
        self.assertEqual(data["settings"]["splitSwitchDate"], "2027-02-01")
        self.assertEqual((data["settings"]["focusSubject"], data["settings"]["focusUntil"]), ("polity", "2027-01-31"))
        days = engine.build_plan(data, "2026-12-27", until="2027-01-04")["days"]
        self.assertTrue(all(not plan["items"] for day, plan in days.items() if day < "2027-01-03"))
        self.assertTrue(days["2027-01-03"]["items"])

    def test_runs_once_and_keeps_the_users_dates(self):
        data = self.live()
        by_id(data)["economy"]["targetDate"] = "2027-06-01"
        engine.apply_date_updates(data)
        self.assertEqual(by_id(data)["economy"]["targetDate"], "2027-06-01")
        data["settings"]["startDate"] = "2027-01-05"
        self.assertFalse(engine.apply_date_updates(data))
        self.assertEqual(data["settings"]["startDate"], "2027-01-05")

    def test_extra_gs_block_adds_to_wednesday_and_friday(self):
        data = self.live()
        plain = engine.build_plan(copy.deepcopy(data), "2027-01-01", until="2027-01-20")["days"]
        engine.apply_date_updates(data)
        self.assertEqual((data["settings"]["extraGsHours"], data["settings"]["dailyPracticeMinutes"]), (3, 20))
        data["settings"]["focusUntil"] = ""
        built = engine.build_plan(data, "2026-12-31", until="2028-05-10")
        days, dates = built["days"], built["keyDates"]
        wednesday = days["2027-01-06"]
        self.assertEqual(wednesday["lanesPlanned"], {**plain["2027-01-06"]["lanesPlanned"], "extra": 180, "practice": 20})
        self.assertEqual(wednesday["budget"], 440)
        extra = [i for i in wednesday["items"] if i["lane"] == "extra"]
        self.assertTrue(extra and all(i["stream"] == "gs" for i in extra))
        self.assertLessEqual(sum(i["minutes"] for i in extra), 181)
        self.assertTrue(all(i["stream"] == "s2" for i in wednesday["items"] if i["lane"] == "learn"))
        self.assertNotIn("extra", days["2027-01-07"]["lanesPlanned"])
        self.assertIn("practice", days["2027-01-07"]["lanesPlanned"])
        for day, plan in days.items():
            if day >= dates["cutoff"]:
                self.assertNotIn("extra", plan["lanesPlanned"])
            if day >= dates["lock"]:
                self.assertNotIn("practice", plan["lanesPlanned"])

    def test_gs_time_logged_on_an_extra_day_fills_the_extra_block_only(self):
        data = self.live()
        engine.apply_date_updates(data)
        data["settings"]["focusUntil"] = ""
        topic(data, "polity-1-1")["status"] = "learning"
        data["studyLogs"] = [{"id": "l", "topicId": "polity-1-1", "date": "2027-01-06", "hours": 1, "kind": "learning"}]
        plan = engine.build_plan(data, "2027-01-06", until="2027-01-07")["days"]["2027-01-06"]
        minutes = lambda lane: sum(i["minutes"] for i in plan["items"] if i["lane"] == lane)
        self.assertEqual(minutes("learn"), 210)
        self.assertLessEqual(minutes("extra"), 120)

    def test_one_subject_period_gives_every_learning_block_to_polity(self):
        data = self.live()
        engine.apply_date_updates(data)
        days = engine.build_plan(data, "2027-01-02", until="2027-02-28")["days"]
        learned = lambda day: {(i["subjectId"]) for i in days[day]["items"] if i["type"] == "learning"}
        january = [day for day in days if "2027-01-03" <= day <= "2027-01-31"]
        self.assertEqual(set().union(*map(learned, january)), {"polity"})
        self.assertTrue(all(days[day]["stream"] == "gs" for day in january))
        self.assertEqual(days["2027-02-03"]["stream"], "s2")
        self.assertIn("sociology-1", learned("2027-02-03"))

    def test_one_subject_period_ends_when_the_subject_is_finished(self):
        data = self.live()
        engine.apply_date_updates(data)
        for item in by_id(data)["polity"]["topics"]:
            item.update(status="learned", completionDate="2027-01-04")
        self.assertIsNone(engine.focus_subject(data, "2027-01-06"))
        self.assertEqual(engine.day_lanes(data, "2027-01-06")["stream"], "s2")

    def test_time_logged_in_a_one_subject_period_fills_the_normal_block_then_the_extra_one(self):
        data = self.live()
        engine.apply_date_updates(data)
        topic(data, "polity-1-1")["status"] = "learning"
        for hours, learn, extra in ((1, 150, 180), (5, 0, 90)):
            data["studyLogs"] = [{"id": "l", "topicId": "polity-1-1", "date": "2027-01-06", "hours": hours, "kind": "learning"}]
            lanes = engine.build_plan(data, "2027-01-06", until="2027-01-07")["days"]["2027-01-06"]
            used = engine._split_extra(data, {"learn": hours * 60}, lanes["lanesPlanned"], "2027-01-06",
                                       {"polity": "gs"}, lanes["stream"])
            left = {k: max(0, lanes["lanesPlanned"][k] - used[k]) for k in ("learn", "extra")}
            self.assertEqual(left, {"learn": learn, "extra": extra})

    def test_another_start_date_skips_the_update(self):
        data = self.live()
        data["settings"]["startDate"] = "2027-02-01"
        before = copy.deepcopy(data)
        self.assertFalse(engine.apply_date_updates(data))
        self.assertEqual(data, before)


if __name__ == "__main__":
    unittest.main()
