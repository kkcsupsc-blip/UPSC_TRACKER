import copy
import json
import os
import unittest

import engine
import pyq

HERE = os.path.dirname(os.path.abspath(__file__))
BATCH = os.path.join(HERE, "data", "subject_additions_2026_12.json")


def seed():
    with open(os.path.join(HERE, "data", "upsc_subjects_seed.json"), encoding="utf-8") as handle:
        data = json.load(handle)
    engine.migrate(data)
    return data


class SubjectBatchTests(unittest.TestCase):
    def test_batch_file_is_well_formed(self):
        with open(BATCH, encoding="utf-8") as handle:
            batch = json.load(handle)
        existing = {s["id"] for s in seed()["subjects"]}
        ids = set()
        for subject in batch["subjects"]:
            self.assertNotIn(subject["id"], existing)
            self.assertIn(subject["stream"], engine.STREAMS)
            self.assertIn(subject["paper"], engine.PAPERS)
            self.assertTrue(subject["budgetHours"] > 0 and subject["topics"])
            for topic in subject["topics"]:
                self.assertNotIn(topic["id"], ids)
                ids.add(topic["id"])
                self.assertEqual(pyq.subject_of(topic["id"]), subject["id"])
                self.assertEqual(topic["status"], "not-started")
                self.assertIsInstance(topic["source"]["page"], int)
                self.assertFalse(topic["relatedTopicIds"] or topic["retrievals"])
        self.assertEqual(len(batch["subjects"]), 7)
        self.assertEqual(len(ids), 100)

    def test_adds_once_and_keeps_progress(self):
        data = seed()
        data["subjects"][0]["topics"][0].update(status="learned", completionDate="2026-12-01")
        before = copy.deepcopy(data["subjects"])
        self.assertTrue(engine.add_subject_batches(data))
        self.assertEqual(data["subjects"][:len(before)], before)
        self.assertEqual(sum(len(s["topics"]) for s in data["subjects"]), 311)
        self.assertEqual(data["subjectBatches"], ["2026-12-new-subjects"])
        self.assertFalse(engine.add_subject_batches(data))
        self.assertEqual(len(data["subjects"]), 14)

    def test_deleted_subject_is_not_added_back(self):
        data = seed()
        engine.add_subject_batches(data)
        data["subjects"] = [s for s in data["subjects"] if s["id"] != "ethics"]
        self.assertFalse(engine.add_subject_batches(data))
        self.assertNotIn("ethics", {s["id"] for s in data["subjects"]})

    def test_existing_subject_with_same_id_is_untouched(self):
        data = seed()
        mine = {"id": "ethics", "name": "My Ethics", "topics": []}
        engine._subject_shape(mine, len(data["subjects"]))
        data["subjects"].append(mine)
        engine.add_subject_batches(data)
        ethics = [s for s in data["subjects"] if s["id"] == "ethics"]
        self.assertEqual(len(ethics), 1)
        self.assertEqual(ethics[0]["name"], "My Ethics")

    def test_empty_tracker_is_left_alone(self):
        data = engine.default_data()
        self.assertFalse(engine.add_subject_batches(data))
        self.assertEqual(data["subjects"], [])

    def test_plan_builds_with_all_subjects(self):
        data = seed()
        engine.add_subject_batches(data)
        engine.migrate(data)
        plan = engine.build_plan(data, today="2026-12-07")
        self.assertTrue(plan)


if __name__ == "__main__":
    unittest.main()
