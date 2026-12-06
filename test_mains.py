import unittest

import mains


class MainsCardTest(unittest.TestCase):
    def test_paper_codes(self):
        self.assertEqual(mains.paper_code("GS Paper II"), "GS2")
        self.assertEqual(mains.paper_code("GS Paper III"), "GS3")
        self.assertEqual(mains.paper_code("Sociology Paper I"), "OPT1")
        self.assertEqual(mains.paper_code("Sociology Paper II"), "OPT2")
        self.assertEqual(mains.paper_code("GS4"), "GS4")
        self.assertIsNone(mains.paper_code("History optional"))

    def test_rubric_names_and_limits(self):
        rubric = mains.normalize_rubric([{"parameter": "Examples & data", "score": 1, "out_of": 3},
                                         {"parameter": "Analysis", "score": "2.5", "out_of": 3}])
        self.assertEqual(rubric["examples"], {"score": 1.0, "outOf": 3.0})
        self.assertEqual(mains.weakest_key(rubric), "examples")
        with self.assertRaises(ValueError):
            mains.normalize_rubric({"structure": 3})

    def test_streak_skips_off_days(self):
        days = {"2026-12-01", "2026-12-02", "2026-12-04"}
        self.assertEqual(mains.streak(days, "2026-12-05", frozenset({"2026-12-03"}))["current"], 3)
        self.assertEqual(mains.streak(days, "2026-12-05")["current"], 1)  # 4th only; 3rd breaks it
        self.assertEqual(mains.streak(days, "2026-12-07")["current"], 0)
        self.assertEqual(mains.streak(days, "2026-12-05")["best"], 2)

    def test_parse_rejects_other_json(self):
        with self.assertRaises(ValueError):
            mains.parse_evaluation({"hello": 1})
        entry, hints = mains.parse_evaluation({"meta": {"max_marks": 10, "topic": "Karl Marx", "paper": "Sociology Paper I"},
                                               "score": {"awarded": 4}})
        self.assertEqual(entry["maxMarks"], 10)
        self.assertEqual(hints["paper"], "OPT1")

    def test_directive_check_is_kept_and_slips_counted(self):
        entry, _ = mains.parse_evaluation({"meta": {"max_marks": 15}, "score": {"awarded": 6},
                                           "directive_check": {"asked": "Discuss", "answer_reads_like": "Enumerate"}})
        self.assertEqual(entry["card"]["directiveAsked"], "Discuss")
        self.assertEqual(entry["card"]["directiveWritten"], "Enumerate")
        rows = [{"card": {"directiveAsked": "Discuss", "directiveWritten": "Enumerate"}},
                {"card": {"directiveAsked": "Discuss", "directiveWritten": "Enumerate"}},
                {"card": {"directiveAsked": "Critically examine", "directiveWritten": "critically examine"}},
                {"card": {"rubric": {}}}]
        result = mains.directive_slips(rows)
        self.assertEqual((result["checked"], result["followed"]), (3, 1))
        self.assertEqual(result["slips"], [{"asked": "Discuss", "wrote": "Enumerate", "answers": 2}])


    def test_long_band_kept(self):
        band = "Average (pass-level answer, not a scoring one)"
        entry, _ = mains.parse_evaluation({"meta": {"max_marks": 15}, "score": {"awarded": 6, "band": band}})
        self.assertEqual(entry["card"]["band"], band)


if __name__ == "__main__":
    unittest.main()
