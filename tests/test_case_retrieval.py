"""FTS5 case-retrieval regressions using synthetic, non-agronomic fixtures."""
import unittest

from services.rag import RAGIndex, _build_case_fts_query
from tools.schemas import EvidenceChunk


class CaseRetrievalTests(unittest.TestCase):
    def setUp(self):
        self.index = RAGIndex(":memory:")
        self.addCleanup(self.index.close)

    def add(self, text, *, crop="tomato", page=1, uncertain=False):
        chunk = EvidenceChunk(
            source_id="FIXTURE",
            crop=crop,
            document_name="fixture.pdf",
            source_title="Synthetic test fixture",
            publisher="",
            authors="",
            publication_date="",
            source_url="",
            topics="",
            review_status="metadata_pending",
            license_status="unverified",
            page_start=page,
            page_end=page,
            text=text,
            cleaned=False,
            uncertain=uncertain,
        )
        self.index._insert_chunk(chunk)
        return chunk

    def retrieve(self, query, *, symptom_query=None, crop="tomato", limit=3):
        return self.index.retrieve_case_evidence(
            query, symptom_query=query if symptom_query is None else symptom_query,
            crop=crop, limit=limit,
        )

    def test_partial_symptom_match_does_not_require_all_words(self):
        relevant = self.add("Leaf yellowing and curling are described.", page=4)
        self.assertEqual(self.retrieve("Leaves are turning yellow and wilting. Leaves"), [relevant])

    def test_trap_color_and_bare_disease_name_are_not_symptom_matches(self):
        self.add("Yellow sticky traps and yellowish larvae.", page=2)
        self.add("List of diseases: bacterial wilt and Fusarium wilt.", page=3)
        self.assertEqual(self.retrieve("Leaves are turning yellow and wilting."), [])

    def test_wilted_variant_matches_without_prefix_search(self):
        relevant = self.add("Some leaves are wilted.", page=4)
        self.assertEqual(self.retrieve("The plant is wilting"), [relevant])

    def test_only_selected_crop_and_non_uncertain_passages(self):
        relevant = self.add("Leaves exhibit yellowing.", page=7)
        self.add("Leaves exhibit yellowing.", crop="rice", page=2)
        self.add("Leaves exhibit yellowing.", page=3, uncertain=True)
        self.assertEqual(self.retrieve("Leaves turn yellow"), [relevant])
        self.assertEqual(relevant.review_status, "metadata_pending")

    def test_follow_up_question_words_do_not_trigger_symptom_expansion(self):
        self.add("Leaves exhibit yellowing.")
        self.assertEqual(
            self.retrieve("brown lesions Follow-up question: yellowing?",
                          symptom_query="brown lesions"), []
        )

    def test_non_target_english_terms_use_deduplicated_strict_fallback(self):
        relevant = self.add("Dark lesions on the stem.")
        self.add("Dark leaves only.", page=2)
        self.assertEqual(_build_case_fts_query("The lesions and lesions on stem", ""),
                         '"lesions" AND "stem"')
        self.assertEqual(self.retrieve("The lesions and lesions on stem"), [relevant])

    def test_unsearchable_or_stop_words_only_returns_no_results(self):
        self.add("Leaves exhibit yellowing.")
        for query in ("", "???", "the and are", "पत्ते पीले पड़ रहे हैं"):
            with self.subTest(query=query):
                self.assertEqual(self.retrieve(query), [])

    def test_limit_and_metadata_preserved(self):
        for page in range(1, 7):
            self.add("Leaf yellowing.", page=page)
        results = self.retrieve("yellow leaves")
        self.assertEqual(len(results), 3)
        self.assertTrue(all(item.source_id == "FIXTURE" for item in results))
        self.assertTrue(all(item.review_status == "metadata_pending" for item in results))
        with self.assertRaises(ValueError):
            self.retrieve("yellow leaves", limit=0)

    def test_original_knowledge_search_still_uses_exact_terms(self):
        original = self.add("Yellow sticky traps.")
        self.add("Leaves exhibit yellowing.", page=2)
        self.assertEqual(self.index.retrieve("yellow", crop="tomato"), [original])


if __name__ == "__main__":
    unittest.main()
