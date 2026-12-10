import unittest

import review
from test_engine import seed
from test_review import learn, plan_card


class CaShareTests(unittest.TestCase):
    def setUp(self):
        self.data = seed()

    def test_phases_follow_the_calendar(self):
        self.data.setdefault("settings", {})["caCapDate"] = "2027-04-01"   # gate subjects unfinished: the cap applies
        unlock = review.ca_share("2027-01-01", self.data)["unlock"]
        self.assertEqual(unlock, "2027-04-01")
        self.assertEqual(review.ca_share("2026-12-13", self.data)["phase"], "locked")
        self.assertEqual(review.ca_share("2026-12-13", self.data)["prelimsShare"], 0)
        early = review.ca_share(unlock, self.data)
        self.assertEqual((early["phase"], early["prelimsShare"], early["mainsShare"], early["matureOnly"]),
                         ("early", 0.10, 0.15, True))
        build = review.ca_share("2027-09-05", self.data)
        self.assertEqual((build["phase"], build["prelimsShare"], build["mainsShare"]), ("build", 0.20, 0.30))
        exam = review.ca_share("2028-02-06", self.data)
        self.assertEqual((exam["phase"], exam["mainsShare"]), ("exam-year", 0.40))
        self.assertTrue(0.10 < exam["prelimsShare"] < 0.45)
        self.assertEqual(review.ca_share("2028-07-02", self.data)["mainsShare"], 0.50)

    def test_ca_questions_go_to_eligible_topics_by_ca_weight(self):
        cards = [plan_card(1, "new"), plan_card(2, "mature"), plan_card(3, "mature", "economy", "GS3"),
                 plan_card(4, "consolidating", "economy", "GS3")]
        cards[1]["caWeight"], cards[2]["caWeight"] = "low", "high"
        plan = review.question_plan("monthly", "both", cards, [], seed=1)
        ca = {"phase": "early", "label": "", "unlock": "2027-04-01", "prelimsShare": 0.10, "mainsShare": 0.15, "matureOnly": True}
        review.apply_ca_share(plan, cards, ca)
        pre = plan["prelims"]
        want = round(pre["total"] * 0.10)
        self.assertEqual(plan["ca"]["prelimsCount"], want)
        flagged = {x["topicId"]: x.get("caCount", 0) for x in pre["perTopic"]}
        self.assertEqual(flagged.get("t1", 0) + flagged.get("t4", 0), 0)          # only mature topics in the early phase
        self.assertGreaterEqual(flagged.get("t3", 0), flagged.get("t2", 0))        # high CA weight first
        ca_items = [i for i in plan["mains"]["items"] if i.get("caIntegrated")]
        self.assertEqual(len(ca_items), plan["ca"]["mainsCount"])
        self.assertTrue(all(i["tier"] == "mature" for i in ca_items))

    def test_snapshot_has_no_ca_before_unlock(self):
        learn(self.data, "polity", 0, "2026-12-08", [("2026-12-09", 80)])
        snap = review.snapshot(self.data, "2026-12-13")
        ca = snap["questionPlan"]["ca"]
        self.assertEqual((ca["phase"], ca["prelimsCount"], ca["mainsCount"]), ("locked", 0, 0))


if __name__ == "__main__":
    unittest.main()
