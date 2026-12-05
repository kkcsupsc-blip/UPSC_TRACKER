import json
import os
import shutil
import tempfile
import unittest

os.environ.setdefault("TRACKER_DATA_FILE", os.path.join(tempfile.mkdtemp(), "tracker.json"))
import app as tracker  # noqa: E402
import engine  # noqa: E402
import pyq  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LINKS = os.path.join(HERE, "data", "topic_links_2026_12.json")
BATCH = os.path.join(HERE, "data", "subject_additions_2026_12.json")


def full_tracker():
    with open(os.path.join(HERE, "data", "upsc_subjects_seed.json"), encoding="utf-8") as handle:
        data = json.load(handle)
    engine.migrate(data)
    engine.add_subject_batches(data, files=(BATCH,))
    return data


class TopicLinkTests(unittest.TestCase):
    def test_link_file_covers_every_topic_symmetrically(self):
        with open(LINKS, encoding="utf-8") as handle:
            batch = json.load(handle)
        topics = {t["id"] for _, t in engine.all_topics(full_tracker())}
        links = batch["links"]
        self.assertEqual(set(links), topics)
        for topic_id, others in links.items():
            self.assertGreaterEqual(len(others), 3, topic_id)
            self.assertTrue(any(pyq.subject_of(o) != pyq.subject_of(topic_id) for o in others), topic_id)
            for other, reason in others.items():
                self.assertIn(other, topics)
                self.assertNotEqual(other, topic_id)
                self.assertIn(topic_id, links[other])
                self.assertTrue(reason in ("architecture", "pyq") or reason.startswith("theme:"), reason)
        for theme in batch["themes"]:
            self.assertTrue(set(theme["topicIds"]) <= topics, theme["name"])
            self.assertGreater(len({pyq.subject_of(t) for t in theme["topicIds"]}), 1, theme["name"])

    def test_links_are_added_once_and_keep_user_links(self):
        data = full_tracker()
        topics = {t["id"]: t for _, t in engine.all_topics(data)}
        topics["polity-2-1"]["relatedTopicIds"] = ["economy-1-1"]
        self.assertTrue(engine.add_topic_links(data, files=(LINKS,)))
        self.assertEqual(topics["polity-2-1"]["relatedTopicIds"][0], "economy-1-1")
        self.assertIn("ethics-4-2", topics["polity-2-1"]["relatedTopicIds"])
        # a link removed afterwards is not added back
        topics["polity-2-1"]["relatedTopicIds"].remove("ethics-4-2")
        self.assertFalse(engine.add_topic_links(data, files=(LINKS,)))
        self.assertNotIn("ethics-4-2", topics["polity-2-1"]["relatedTopicIds"])
        self.assertEqual(data["linkBatches"], ["2026-12-topic-links"])

    def test_empty_tracker_is_left_alone(self):
        data = {"subjects": []}
        self.assertFalse(engine.add_topic_links(data, files=(LINKS,)))

    def test_reason_words(self):
        self.assertEqual(engine.link_reason("theme:Health"), "Theme: Health")
        self.assertEqual(engine.link_reason(None), "Added by you")
        self.assertEqual(engine.link_reason("pyq"), "Asked together in a UPSC question")


class TopicLinkApiTests(unittest.TestCase):
    def setUp(self):
        shutil.copy(os.path.join(HERE, "data", "upsc_subjects_seed.json"), os.environ["TRACKER_DATA_FILE"])
        tracker.app.config.update(TESTING=True, LOGIN_DISABLED=True, TODAY="2026-12-07")
        self.client = tracker.app.test_client()

    def get(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.get_json()

    def test_topic_page_and_eagle_view(self):
        topic = self.get("/api/topics/geography-6-1")
        names = {r["id"]: r for r in topic["related"]}
        self.assertIn("internal-security-2-2", names)
        self.assertTrue(topic["related"][0]["crossSubject"])
        self.assertTrue(names["internal-security-2-2"]["why"].startswith("Theme: "))
        view = self.get("/api/links")
        self.assertEqual(len(view["subjects"]), 14)
        self.assertGreater(view["pairs"], 1500)
        self.assertEqual(view["matrix"]["geography"]["internal-security"], view["matrix"]["internal-security"]["geography"])
        self.assertTrue(any(t["name"] == "The North-East" for t in view["themes"]))

    def test_add_and_remove_related(self):
        response = self.client.put("/api/topics/polity-3-2", json={"addRelated": "ethics-1-1"})
        self.assertEqual(response.status_code, 200)
        related = {r["id"]: r for r in self.get("/api/topics/ethics-1-1")["related"]}
        self.assertEqual(related["polity-3-2"]["why"], "Added by you")
        self.client.put("/api/topics/polity-3-2", json={"removeRelated": "ethics-1-1"})
        self.assertNotIn("polity-3-2", {r["id"] for r in self.get("/api/topics/ethics-1-1")["related"]})
        self.assertEqual(self.client.put("/api/topics/polity-3-2", json={"addRelated": "nope"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
