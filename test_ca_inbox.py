import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp()
os.environ.setdefault("TRACKER_DATA_FILE", os.path.join(TMP, "tracker_data.json"))
os.environ.pop("GITHUB_TOKEN", None)
INBOX_FILE = os.path.join(TMP, "ca_inbox.json")

import app as tracker  # noqa: E402
import ca_inbox  # noqa: E402
import engine  # noqa: E402

# The shape of indianexpress.com/section/upsc-current-affairs/feed/ (WordPress RSS; no article text).
FEED = """<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:dc="http://purl.org/dc/elements/1.1/">
<channel><title>UPSC Current Affairs</title>
<item><title>Knowledge Nugget | Over 100 years after BCG, a new TB vaccine enters the spotlight: What is MTBVac?</title>
 <link>https://indianexpress.com/article/upsc-current-affairs/upsc-essentials/knowledge-nugget-new-tb-vaccine-mtbvac-india-upsc-10999463/</link>
 <pubDate>Thu, 10 Dec 2026 02:08:59 +0000</pubDate><category><![CDATA[UPSC Essentials]]></category>
 <description><![CDATA[]]></description><post-id xmlns="com-wordpress:feed-additions:1">10999463</post-id></item>
<item><title>UPSC Key: Ganga Water Treaty, Greenfield Projects and UN Secretary-General</title>
 <link>https://indianexpress.com/article/upsc-current-affairs/upsc-key-ganga-water-treaty-greenfield-projects-and-un-secretary-general-11000288/?ref=x</link>
 <pubDate>Thu, 10 Dec 2026 19:27:45 +0000</pubDate><post-id xmlns="com-wordpress:feed-additions:1">11000288</post-id></item>
<item><title>UPSC Prelims 2027 Polity Quiz (Week 192): MCQs on Parliamentary procedures, Delimitation Commission, and more</title>
 <link>https://indianexpress.com/article/upsc-current-affairs/upsc-essentials/upsc-prelims-2027-polity-quiz-week-192-10997275/</link>
 <pubDate>Tue, 08 Dec 2026 14:49:50 +0000</pubDate></item>
<item><title>Top 20 UPSC Current Affairs Pointers of the past week | November 16 to 22, 2026</title>
 <link>https://indianexpress.com/article/upsc-current-affairs/upsc-essentials/top-20-upsc-current-affairs-pointers-november-16-22-2026-10969467/</link>
 <pubDate>Mon, 23 Nov 2026 01:29:45 +0000</pubDate></item>
<item><title>Some cricket story</title><link>https://indianexpress.com/article/sports/cricket/some-story-11001768/</link>
 <pubDate>Thu, 10 Dec 2026 10:00:00 +0000</pubDate></item>
<item><title>No date</title><link>https://indianexpress.com/article/upsc-current-affairs/upsc-essentials/no-date-11001769/</link></item>
</channel></rss>"""


class ParseTests(unittest.TestCase):
    def test_feed_items_series_and_india_dates(self):
        items = ca_inbox.parse_feed(FEED)
        self.assertEqual([i["id"] for i in items], ["11000288", "10999463", "10997275", "10969467"])
        key = items[0]
        self.assertEqual(key["series"], "key")
        self.assertEqual(key["published"], "2026-12-11")          # 19:27 UTC is past midnight in India
        self.assertTrue(key["url"].endswith("-11000288/"))          # query string dropped
        self.assertEqual(items[1]["published"], "2026-12-10")
        self.assertEqual([i["series"] for i in items[1:]], ["nugget", "quiz-polity", "top20"])

    def test_series_names(self):
        cases = {
            "UPSC Mains Answer Practice — GS 3: Monetary policy (Week 184)": "mains-practice",
            "UPSC Weekly Current Affairs Quiz (November 29 – December 05): 10 key questions": "weekly-quiz",
            "UPSC Essentials | Daily subject-wise quiz : Economy MCQs on inflation (Week 192)": "quiz-economy",
            "UPSC Essentials daily subject quiz : Environment and Geography MCQs (Week 191)": "quiz-envgeo",
            "UPSC Essentials daily subject quiz : International Relations MCQs (Week 191)": "quiz-ir",
            "UPSC Essentials | Daily subject-wise quiz : Science and Technology MCQs (Week 192)": "quiz-st",
            "UPSC Essentials History Quiz: Test your knowledge": "quiz-history",
            "Art and Culture with Devdutt | Why yoga is not science": "art-culture",
            "Beyond Trending: What is anarchy?": "beyond-trending",
            "UPSC Issue at a Glance | Nobel Prize 2026": "issue-glance",
            "UPSC Ethics Answer Practice: Media Ethics | Question and Case Study": "ethics-practice",
            "The Bisleri Question: Why the green bottle offers ethics case study you can't miss": "ethics",
            "Cells as 'Factories': How India is scaling synthetic biology": "special",
            "UPSC KEY: Sheikh Hasina eyes return to Bangladesh": "key",
        }
        for title, want in cases.items():
            self.assertEqual(ca_inbox.series_of(title), want, title)
        self.assertFalse(ca_inbox.taggable("quiz-polity"))
        self.assertTrue(ca_inbox.taggable("mains-practice"))

    def test_clean_index_trusts_nothing(self):
        stored = {"items": [
            {"id": "1", "url": "https://indianexpress.com/article/upsc-current-affairs/x-10000001/", "title": "A",
             "published": "2026-12-01"},                                              # id must match a post id
            {"id": "10000002", "url": "https://evil.example/article/upsc-current-affairs/x-10000002/", "title": "B",
             "published": "2026-12-01"},
            {"id": "10000003", "url": "https://indianexpress.com/article/upsc-current-affairs/k-10000003/",
             "title": "UPSC Key: C", "published": "2026-12-02", "topicIds": ["polity-1-1", "nope", "polity-1-1"]},
            {"id": "10000003", "url": "https://indianexpress.com/article/upsc-current-affairs/k-10000003/",
             "title": "dup", "published": "2026-12-02"},
            "junk"]}
        clean = ca_inbox.clean_index(stored, known_topics={"polity-1-1"})
        self.assertEqual([(i["id"], i["series"], i["topicIds"]) for i in clean["items"]],
                         [("10000003", "key", ["polity-1-1"]), ("1", "special", [])])   # newest first
        self.assertEqual(ca_inbox.clean_index(None)["items"], [])

    def test_merge_keeps_existing_and_validates_topics(self):
        index = {"items": [{"id": "10969467", "url": "https://indianexpress.com/article/upsc-current-affairs/t-10969467/",
                            "title": "Top 20", "published": "2026-11-23", "topicIds": []}]}
        items = ca_inbox.new_items(ca_inbox.parse_feed(FEED), ca_inbox.clean_index(index))
        self.assertEqual(len(items), 3)
        suggestions = {"11000288": ["a", "b", "c", "d", "e", "f", "ghost"], "10997275": ["a"], "10999463": ["b"]}
        merged, added = ca_inbox.merge(index, items, suggestions, known_topics={"a", "b", "c", "d", "e", "f"})
        self.assertEqual(added, 3)
        by_id = {i["id"]: i for i in merged["items"]}
        self.assertEqual(by_id["11000288"]["topicIds"], ["a", "b", "c", "d", "e"])   # at most five, unknown dropped
        self.assertEqual(by_id["10997275"]["topicIds"], [])                          # quizzes get no topics
        self.assertEqual(by_id["10999463"]["topicIds"], ["b"])
        self.assertEqual(merged["items"][0]["id"], "11000288")                        # newest first
        self.assertTrue(merged["updatedAt"])


class CliTests(unittest.TestCase):
    def test_new_then_merge(self):
        work = tempfile.mkdtemp()
        feed = os.path.join(work, "feed.xml")
        with open(feed, "w", encoding="utf-8") as handle:
            handle.write(FEED)
        index = os.path.join(work, "index.json")
        with open(index, "w", encoding="utf-8") as handle:
            json.dump(ca_inbox.empty_index(), handle)
        data = os.path.join(HERE, "data", "upsc_subjects_seed.json")
        tool = os.path.join(HERE, "tools", "ca_inbox.py")
        out = subprocess.run([sys.executable, tool, "new", "--feed-file", feed, "--index", index, "--data", data,
                              "--out", os.path.join(work, "new.json")], capture_output=True, text=True, check=True).stdout
        self.assertIn("New: 4, 2 need topic suggestions", out)
        topics = open(os.path.join(work, "topics.txt"), encoding="utf-8").read().splitlines()
        self.assertTrue(any(line.startswith("polity-") for line in topics))
        polity_topic = next(line.split(" | ")[0] for line in topics if line.startswith("polity-"))
        with open(os.path.join(work, "suggestions.json"), "w", encoding="utf-8") as handle:
            json.dump({"11000288": [polity_topic, "made-up"]}, handle)
        out = subprocess.run([sys.executable, tool, "merge", "--new", os.path.join(work, "new.json"), "--index", index,
                              "--data", data, "--suggestions", os.path.join(work, "suggestions.json"),
                              "--out", os.path.join(work, "out.json")], capture_output=True, text=True, check=True).stdout
        self.assertIn("Added 4 articles (1 with topics)", out)
        self.assertIn("Dropped unknown topic ids: made-up", out)
        merged = json.load(open(os.path.join(work, "out.json"), encoding="utf-8"))
        self.assertEqual(merged["items"][0]["topicIds"], [polity_topic])

    def test_unreadable_feed_writes_nothing(self):
        work = tempfile.mkdtemp()
        feed = os.path.join(work, "feed.xml")
        with open(feed, "w", encoding="utf-8") as handle:
            handle.write("<html>Access denied</")
        result = subprocess.run([sys.executable, os.path.join(HERE, "tools", "ca_inbox.py"), "new", "--feed-file", feed,
                                 "--out", os.path.join(work, "new.json")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("FEED UNREADABLE", result.stdout)
        self.assertFalse(os.path.exists(os.path.join(work, "new.json")))


class ApiTests(unittest.TestCase):
    def setUp(self):
        os.environ["CA_INBOX_FILE"] = INBOX_FILE
        shutil.copy(os.path.join(HERE, "data", "upsc_subjects_seed.json"), tracker.DATA_FILE)
        tracker.app.config.update(TESTING=True, LOGIN_DISABLED=True, TODAY="2026-12-09")   # a Wednesday
        self.client = tracker.app.test_client()
        self.batches, engine.SUBJECT_BATCH_FILES = engine.SUBJECT_BATCH_FILES, ()
        self.links, engine.TOPIC_LINK_FILES = engine.TOPIC_LINK_FILES, ()
        data = self.data()
        polity = next(s for s in data["subjects"] if s["id"] == "polity")
        self.p1, self.p2 = polity["topics"][0]["id"], polity["topics"][1]["id"]
        items = ca_inbox.parse_feed(FEED)
        merged, _ = ca_inbox.merge(None, items, {"11000288": [self.p1, self.p2], "10999463": [self.p1]},
                                   known_topics={self.p1, self.p2})
        with open(INBOX_FILE, "w", encoding="utf-8") as handle:
            json.dump(merged, handle)
        tracker._ca_inbox_cache.update(at=0.0, value=None)

    def tearDown(self):
        engine.SUBJECT_BATCH_FILES = self.batches
        engine.TOPIC_LINK_FILES = self.links
        os.environ.pop("CA_INBOX_FILE", None)
        tracker._ca_inbox_cache.update(at=0.0, value=None)

    def call(self, method, url, payload=None, status=200):
        response = getattr(self.client, method)(url, json=payload)
        self.assertEqual(response.status_code, status, response.get_data(as_text=True))
        return response.get_json()

    def data(self):
        with open(tracker.DATA_FILE, encoding="utf-8") as handle:
            return json.load(handle)

    def manual(self):
        data = self.data()
        data["settings"]["caAutoAdd"] = False
        with open(tracker.DATA_FILE, "w", encoding="utf-8") as handle:
            json.dump(data, handle)

    def test_auto_add_turns_suggestions_into_notes(self):
        r = self.call("get", "/api/ca/inbox")
        self.assertTrue(r["autoAdd"])
        states = {i["id"]: i["state"] for i in r["items"]}
        self.assertEqual((states["11000288"], states["10999463"], states["10997275"]), ("added", "added", "pending"))
        notes = {n["inboxId"]: n for n in self.data()["caNotes"]}
        self.assertEqual(set(notes), {"11000288", "10999463"})          # the quiz and Top 20 stay links
        self.assertEqual((notes["11000288"]["date"], notes["11000288"]["topicIds"]), ("2026-12-11", [self.p1, self.p2]))
        self.assertTrue(notes["11000288"]["auto"])
        self.call("get", "/api/ca/inbox")                                         # never twice
        self.assertEqual(len(self.data()["caNotes"]), 2)
        self.assertEqual(self.call("get", f"/api/topics/{self.p1}")["inbox"], [])
        self.assertEqual(len(self.call("get", f"/api/topics/{self.p1}")["caNotes"]), 2)

        # Deleting an automatic link dismisses the article so it doesn't come back.
        self.call("delete", f"/api/ca/{notes['10999463']['id']}")
        self.call("get", "/api/ca/inbox")
        self.assertEqual(self.data()["caInbox"]["10999463"]["state"], "dismissed")
        self.assertEqual([n["inboxId"] for n in self.data()["caNotes"]], ["11000288"])

    def test_auto_add_files_untagged_news_under_miscellaneous(self):
        items = ca_inbox.parse_feed(FEED)
        merged, _ = ca_inbox.merge(None, items, {"11000288": [self.p1]}, known_topics={self.p1})
        with open(INBOX_FILE, "w", encoding="utf-8") as handle:
            json.dump(merged, handle)
        tracker._ca_inbox_cache.update(at=0.0, value=None)
        self.call("get", "/api/ca/inbox")
        notes = {n["inboxId"]: n for n in self.data()["caNotes"]}
        self.assertEqual(set(notes), {"11000288", "10999463"})
        self.assertEqual((notes["10999463"]["topicIds"], notes["10999463"]["misc"]), ([], True))
        self.assertNotIn("misc", notes["11000288"])

    def test_ca_links_carry_series_and_tick_read(self):
        notes = self.call("get", "/api/ca")
        guide = {g["key"]: g for g in notes["seriesGuide"]}
        self.assertIn("Knowledge Nugget", guide["nugget"]["label"])
        nugget = next(n for n in notes["notes"] if n["inboxId"] == "10999463")
        self.assertEqual((nugget["series"], nugget["seriesLabel"]), ("nugget", "Knowledge Nugget"))
        self.assertTrue(nugget["seriesHint"])
        self.assertNotIn("read", nugget)
        self.call("post", f"/api/ca/{nugget['id']}/read", {"read": True})
        topic = self.call("get", f"/api/topics/{self.p1}")
        self.assertEqual(next(n for n in topic["caNotes"] if n["id"] == nugget["id"])["read"], "2026-12-09")
        self.call("post", f"/api/ca/{nugget['id']}/read", {"read": False})
        self.assertNotIn("read", next(n for n in self.data()["caNotes"] if n["id"] == nugget["id"]))
        self.call("post", "/api/ca/nope/read", {}, status=404)

    def test_auto_add_off_leaves_suggestions(self):
        self.call("put", "/api/settings", {"caAutoAdd": False})
        r = self.call("get", "/api/ca/inbox")
        self.assertFalse(r["autoAdd"])
        self.assertEqual(self.data()["caNotes"], [])

    def test_inbox_add_dismiss_restore(self):
        self.manual()
        r = self.call("get", "/api/ca/inbox")
        self.assertEqual(len(r["items"]), 4)
        self.assertEqual(r["months"][0], {"month": "2026-12", "total": 3, "pending": 2})   # the quiz isn't reading
        key = next(i for i in r["items"] if i["id"] == "11000288")
        self.assertEqual((key["state"], key["group"], key["seriesLabel"]), ("pending", "reading", "UPSC Key"))
        self.assertEqual(len(key["topicNames"]), 2)
        self.assertEqual(r["status"]["state"], "locked")

        self.call("post", "/api/ca/inbox/11000288/add", {})
        note = self.data()["caNotes"][0]
        self.assertEqual((note["date"], note["inboxId"], note["topicIds"]), ("2026-12-11", "11000288", [self.p1, self.p2]))
        self.assertIn("Ganga Water Treaty", note["text"])
        self.call("post", "/api/ca/inbox/11000288/add", {}, status=400)            # not twice
        self.call("post", "/api/ca/inbox/11000288/dismiss", status=400)
        self.call("post", "/api/ca/inbox/10997275/add", {}, status=400)            # no topics → must choose
        self.call("post", "/api/ca/inbox/10997275/add", {"topicIds": ["ghost"]}, status=400)
        self.call("post", "/api/ca/inbox/123/add", {}, status=404)

        self.call("post", "/api/ca/inbox/10999463/dismiss")
        states = {i["id"]: i["state"] for i in self.call("get", "/api/ca/inbox")["items"]}
        self.assertEqual((states["11000288"], states["10999463"]), ("added", "dismissed"))
        self.call("post", "/api/ca/inbox/10999463/restore")
        self.assertNotIn("10999463", self.data()["caInbox"])

        # Deleting the note puts the article back in the inbox.
        self.call("delete", f"/api/ca/{note['id']}")
        self.assertNotIn("11000288", self.data()["caInbox"])

    def test_manual_add_with_inbox_id_marks_it_added(self):
        self.manual()
        self.call("post", "/api/ca", {"url": "https://indianexpress.com/x", "text": "mine", "topicIds": [self.p2],
                                      "inboxId": "10999463"})
        self.assertEqual(self.data()["caInbox"]["10999463"]["state"], "added")
        self.call("post", "/api/ca", {"url": "https://indianexpress.com/y", "topicIds": [self.p2], "inboxId": "999"})
        self.assertNotIn("999", self.data()["caInbox"])

    def test_topic_page_and_today(self):
        self.manual()
        topic = self.call("get", f"/api/topics/{self.p1}")
        self.assertEqual({i["id"] for i in topic["inbox"]}, {"11000288", "10999463"})
        self.call("post", "/api/ca/inbox/10999463/dismiss")
        self.assertEqual([i["id"] for i in self.call("get", f"/api/topics/{self.p1}")["inbox"]], ["11000288"])

        # Polity not started yet: no quiz on Wednesday.
        self.assertEqual(self.call("get", "/api/today")["extras"], [])
        self.call("post", f"/api/topics/{self.p1}/start")
        today = self.call("get", "/api/today")
        self.assertEqual(today["active"][0]["ieCount"], 1)
        quiz = today["extras"][0]
        self.assertEqual((quiz["type"], quiz["subjectId"]), ("ie-quiz", "polity"))
        self.assertTrue(quiz["url"].endswith("-10997275/"))        # Tuesday evening's Polity quiz from the inbox
        self.call("put", "/api/settings", {"ieQuizzes": False})
        self.assertEqual(self.call("get", "/api/today")["extras"], [])
        self.call("put", "/api/settings", {"ieQuizzes": True})
        tracker.app.config["TODAY"] = "2026-12-10"                  # Thursday: nothing
        self.assertEqual(self.call("get", "/api/today")["extras"], [])
        tracker.app.config["TODAY"] = "2026-12-16"                  # next Wednesday: quiz not in the inbox yet
        self.assertEqual(self.call("get", "/api/today")["extras"][0]["url"], tracker.IE_QUIZ_URL)

    def test_revisions_show_suggestions_only_once_ca_is_open(self):
        self.manual()
        self.call("post", f"/api/topics/{self.p1}/start")
        self.call("post", f"/api/topics/{self.p1}/finish", {"blurtPct": 60, "notesWritten": True, "hours": 2})
        tracker.app.config["TODAY"] = "2026-12-10"
        item = next(i for i in self.call("get", "/api/today")["plan"]["items"] if i.get("topicId") == self.p1)
        self.assertEqual(item["type"], "retrieval")
        self.assertNotIn("ieCount", item)
        data = self.data()
        data["settings"]["caCapDate"] = "2026-12-01"                 # current affairs open
        data["caMonthsDone"] = ["2026-12"]
        with open(tracker.DATA_FILE, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        item = next(i for i in self.call("get", "/api/today")["plan"]["items"] if i.get("topicId") == self.p1)
        self.assertEqual(item["ieCount"], 2)

    def test_empty_or_missing_index(self):
        os.remove(INBOX_FILE)
        tracker._ca_inbox_cache.update(at=0.0, value=None)
        r = self.call("get", "/api/ca/inbox")
        self.assertEqual((r["items"], r["months"]), ([], []))
        self.assertEqual(self.call("get", f"/api/topics/{self.p1}")["inbox"], [])


if __name__ == "__main__":
    unittest.main()
