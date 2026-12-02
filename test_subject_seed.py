import json
import unittest
from pathlib import Path

import engine
from subject_seed import DOCUMENTS, build_seed, clean_text, validate_seed

ROOT = Path(__file__).parent
PDFS_PRESENT = all((ROOT / document[2]).exists() for document in DOCUMENTS)


def extracted_from_seed():
    """Rebuild the extractor's output from the committed seed (the PDFs are not in the repo)."""
    seed = json.loads((ROOT / "data" / "upsc_subjects_seed.json").read_text(encoding="utf-8"))
    by_id = {subject["id"]: subject for subject in seed["subjects"]}
    result = []
    for subject_id, name, filename, _, profile, exam_type, color in DOCUMENTS:
        topics = [{key: topic["source"][key] for key in ("code", "name", "page", "layerNumber", "layerName")}
                  for topic in by_id[subject_id]["topics"]]
        result.append({"id": subject_id, "name": name, "document": filename, "profile": profile,
                       "examType": exam_type, "color": color, "topics": topics})
    return result


class SubjectSeedTests(unittest.TestCase):
    def seed(self):
        return build_seed(ROOT, engine.default_data(), extracted_from_seed(), "2026-12-02")

    def test_normalization_keeps_topic_words(self):
        self.assertEqual(clean_text("  State–Society’s   Links  "), "State-Society's Links")

    def test_seed_is_current_version_and_progress_free(self):
        seed = self.seed()
        self.assertEqual(validate_seed(seed), seed)
        self.assertEqual(seed["seedMetadata"]["topicCount"], 211)
        self.assertEqual(seed["version"], engine.DATA_VERSION)

    def test_seed_carries_streams_budgets_and_bounded_resources(self):
        subjects = {subject["id"]: subject for subject in self.seed()["subjects"]}
        self.assertEqual(subjects["polity"]["stream"], "gs")
        self.assertEqual(subjects["sociology-1"]["stream"], "s2")
        self.assertEqual(subjects["polity"]["budgetHours"], 120)
        self.assertEqual([r["tier"] for r in subjects["polity"]["resources"]], ["foundation", "spine", "depth"])
        self.assertFalse(engine.migrate(self.seed()))

    def test_committed_seed_matches_builder(self):
        committed = json.loads((ROOT / "data" / "upsc_subjects_seed.json").read_text(encoding="utf-8"))
        self.assertEqual(committed["version"], engine.DATA_VERSION)
        built = self.seed()
        self.assertEqual([s["id"] for s in committed["subjects"]], [s["id"] for s in built["subjects"]])
        self.assertEqual(sum(len(s["topics"]) for s in committed["subjects"]), 211)

    def test_sociology_is_mains_only(self):
        for subject in self.seed()["subjects"][-2:]:
            self.assertTrue(all(topic["examType"] == "mains" for topic in subject["topics"]))

    def test_validator_rejects_subtopics_or_progress(self):
        seed = self.seed()
        seed["subjects"][0]["topics"][0]["source"]["code"] = "1.1.1"
        with self.assertRaises(ValueError):
            validate_seed(seed)
        seed = self.seed()
        seed["studyLogs"] = [{"topicId": "x"}]
        with self.assertRaises(ValueError):
            validate_seed(seed)

    @unittest.skipUnless(PDFS_PRESENT, "subject PDFs are not in the repository")
    def test_pdf_extraction_counts(self):
        from subject_seed import extract_all
        subjects = extract_all(ROOT)
        self.assertEqual(sum(len(subject["topics"]) for subject in subjects), 211)


if __name__ == "__main__":
    unittest.main()
