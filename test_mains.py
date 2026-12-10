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


    def test_ca_overlay_from_the_advanced_evaluator(self):
        entry, _ = mains.parse_evaluation({"meta": {"max_marks": 15}, "score": {"awarded": 7},
                                           "ca_overlay": {"score": 3.5, "out_of": 5, "currency": "dated", "outdated": 2,
                                                          "verdict": "Uses 2021 data; cite the 2025 report."}})
        self.assertEqual(entry["card"]["ca"], {"score": 3.5, "outOf": 5, "currency": "dated", "outdated": 2,
                                               "verdict": "Uses 2021 data; cite the 2025 report."})
        plain, _ = mains.parse_evaluation({"meta": {"max_marks": 15}, "score": {"awarded": 7}})
        self.assertNotIn("ca", plain["card"] or {})
        with self.assertRaises(ValueError):
            mains.parse_evaluation({"meta": {"max_marks": 15}, "score": {"awarded": 7}, "ca_overlay": {"score": 6, "out_of": 5}})

    def test_long_band_kept(self):
        band = "Average (pass-level answer, not a scoring one)"
        entry, _ = mains.parse_evaluation({"meta": {"max_marks": 15}, "score": {"awarded": 6, "band": band}})
        self.assertEqual(entry["card"]["band"], band)


if __name__ == "__main__":
    unittest.main()


class MainsOverviewTest(unittest.TestCase):
    def data(self):
        def answer(day, marks, asked="Discuss", wrote="Enumerate", report=None):
            return {"id": f"{day}-{marks}", "kind": "mains", "date": day, "marks": marks, "maxMarks": 10, "question": "Q",
                    "card": {"paper": "GS2", "directiveAsked": asked, "directiveWritten": wrote, "reportUrl": report,
                             "rubric": {"analysis": {"score": 1, "outOf": 3}}, "weakest": "analysis"}}
        return {"offDays": [], "subjects": [
            {"id": "polity", "name": "Polity", "paper": "GS2", "topics": [
                {"id": "p1", "name": "Preamble", "practice": [answer("2026-11-24", 4, report="https://x/r.pdf"), answer("2026-12-02", 5, "Explain", "Explain")]},
                {"id": "p2", "name": "Citizenship", "practice": [answer("2026-12-03", 3)]}]},
            {"id": "geo", "name": "Geography", "paper": "GS1", "topics": [
                {"id": "g1", "name": "Interior", "practice": [answer("2026-12-01", 6)]}]}]}

    def test_subjects_group_topics_with_their_cards(self):
        r = mains.overview(self.data(), "2026-12-06")
        self.assertEqual([g["subjectId"] for g in r["subjects"]], ["polity", "geo"])  # weakest subject first
        polity = r["subjects"][0]
        self.assertEqual(polity["answers"], 3)
        preamble = next(t for t in polity["topics"] if t["topicId"] == "p1")
        self.assertEqual([c["date"] for c in preamble["cards"]], ["2026-12-02", "2026-11-24"])
        self.assertEqual(preamble["cards"][1]["card"]["reportUrl"], "https://x/r.pdf")

    def test_week_picker(self):
        r = mains.overview(self.data(), "2026-12-06", week="2026-12-03")   # any day picks its Monday
        self.assertEqual([w["start"] for w in r["weeks"]], ["2026-11-30", "2026-11-23"])
        week = r["week"]
        self.assertEqual((week["start"], week["end"], week["answers"]), ("2026-11-30", "2026-12-06", 3))
        self.assertEqual(week["directives"], {"checked": 3, "followed": 1, "slips": [{"asked": "Discuss", "wrote": "Enumerate", "answers": 2}]})
        self.assertEqual(len(week["cards"]), 3)
        self.assertIsNone(mains.overview(self.data(), "2026-12-06")["week"])
