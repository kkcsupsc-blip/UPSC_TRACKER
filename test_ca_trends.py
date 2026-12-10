"""Current-affairs tags on the PYQ database and the CA Trends data."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools", "ca_tagging"))

import apply_ca_tags  # noqa: E402
import pyq  # noqa: E402


class CaTagTests(unittest.TestCase):
    def test_spec_lines_parse_and_reject_bad_values(self):
        self.assertEqual(apply_ca_tags.parse_line("P2016-003 | static"), ("P2016-003", {"caLevel": "static"}))
        qid, tag = apply_ca_tags.parse_line("P2025-068 | pure-ca | UPI abroad | 2024 | scheme")
        self.assertEqual(tag, {"caLevel": "pure-ca", "hook": "UPI abroad", "hookYear": 2024, "hookType": "scheme"})
        with self.assertRaises(ValueError):
            apply_ca_tags.parse_line("P2025-068 | recent")
        with self.assertRaises(ValueError):
            apply_ca_tags.parse_line("P2025-068 | pure-ca | UPI abroad | 2024 | gossip")
        with self.assertRaises(ValueError):
            apply_ca_tags.parse_line("P2025-068 | pure-ca")

    def test_every_spec_line_is_valid(self):
        specs = os.path.join(HERE, "tools", "ca_tagging", "specs")
        ids = {q["id"] for q in pyq.load()["questions"]}
        for name in os.listdir(specs):
            for line in open(os.path.join(specs, name), encoding="utf-8"):
                line = line.strip()
                if line and not line.startswith("#"):
                    qid, _ = apply_ca_tags.parse_line(line)
                    self.assertIn(qid, ids, name)

    def test_trend_shape(self):
        subjects = [{"id": "polity", "name": "Polity", "topics": [{"id": "polity-2-1", "name": "Fundamental Rights"}]}]
        trend = pyq.ca_trend(subjects, {"polity-2-1": 2})
        self.assertGreater(trend["coverage"]["tagged"], 0)
        self.assertEqual({r["year"] for r in trend["byYear"]["prelims"]}, set(trend["years"]))
        for row in trend["byYear"]["prelims"]:
            self.assertEqual(row["tagged"], sum(row[level] for level in pyq.CA_LEVELS))
        if trend["topics"]:
            self.assertEqual(trend["topics"][0]["notes"], 2)
        self.assertIn(pyq.ca_weight("polity-2-1"), (None, "high", "medium", "low"))


if __name__ == "__main__":
    unittest.main()
