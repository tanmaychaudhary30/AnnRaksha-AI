import tempfile
import unittest
from pathlib import Path

from services.rag import RAGIndex


class RAGIndexTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.index = RAGIndex(
            Path(self.temp_dir.name) / "rag.sqlite3"
        )

    def tearDown(self):
        self.index.close()
        self.temp_dir.cleanup()

    def test_ingests_all_six_supported_crops(self):
        self.index.rebuild()

        crops = {
            chunk.crop
            for chunk in self.index.list_chunks()
        }

        self.assertEqual(
            crops,
            {
                "rice",
                "wheat",
                "tomato",
                "maize",
                "chickpea",
                "rapeseed_mustard",
            },
        )

    def test_chunk_provenance_preserves_source_metadata_and_page(self):
        self.index.rebuild(source_ids=["RICE-001"])

        results = self.index.retrieve(
            "blast",
            crop="rice",
            limit=10,
        )

        self.assertTrue(results)
        chunk = results[0]
        self.assertEqual(chunk.source_id, "RICE-001")
        self.assertEqual(chunk.document_name, "rice.pdf")
        self.assertGreaterEqual(chunk.page_start, 1)
        self.assertEqual(chunk.page_start, chunk.page_end)
        self.assertEqual(chunk.license_status, "unverified")
        self.assertEqual(chunk.review_status, "metadata_pending")
        self.assertEqual(chunk.source_title, "")

    def test_crop_filter_returns_only_selected_crop(self):
        self.index.rebuild()

        results = self.index.retrieve(
            "yellow",
            crop="wheat",
            limit=10,
        )

        self.assertTrue(results)
        self.assertTrue(
            all(chunk.crop == "wheat" for chunk in results)
        )

    def test_retrieval_returns_traceable_evidence(self):
        self.index.rebuild(source_ids=["MAIZE-002"])

        results = self.index.retrieve(
            "fall armyworm",
            crop="maize",
            limit=5,
        )

        self.assertTrue(results)
        self.assertEqual(results[0].source_id, "MAIZE-002")
        self.assertEqual(results[0].document_name, "tnau_maize_fall_armyworm.pdf")
        self.assertEqual(results[0].page_start, 1)
        self.assertTrue(results[0].cleaned)

    def test_cleaned_supplementary_does_not_duplicate_raw_passage(self):
        self.index.rebuild(source_ids=["RICE-002"])

        results = self.index.retrieve(
            "False smut",
            crop="rice",
            limit=10,
        )

        page_23_results = [
            result
            for result in results
            if result.page_start == 23
        ]
        self.assertEqual(len(page_23_results), 1)
        self.assertEqual(page_23_results[0].source_id, "RICE-002")
        self.assertTrue(page_23_results[0].cleaned)

    def test_cleaned_supplementary_preserves_unaffected_raw_pages(self):
        self.index.rebuild(source_ids=["RICE-002"])

        results = self.index.retrieve(
            "Harvesting",
            crop="rice",
            limit=10,
        )

        raw_page_27 = [
            result
            for result in results
            if result.page_start == 27 and not result.cleaned
        ]
        self.assertTrue(raw_page_27)

    def test_uncertain_maize_passage_is_not_indexed(self):
        self.index.rebuild(source_ids=["MAIZE-002"])

        results = self.index.retrieve(
            "females",
            crop="maize",
            limit=10,
        )

        self.assertEqual(results, [])

    def test_chickpea_cleaned_diagnostic_key_is_retrievable(self):
        self.index.rebuild(source_ids=["CHICKPEA-002"])

        results = self.index.retrieve(
            "Fusarium oxysporum",
            crop="chickpea",
            limit=10,
        )

        self.assertTrue(results)
        self.assertTrue(results[0].cleaned)
        self.assertEqual(results[0].page_start, 37)

    def test_rebuild_is_idempotent(self):
        self.index.rebuild(source_ids=["RICE-001"])
        first_count = len(self.index.list_chunks())

        self.index.rebuild(source_ids=["RICE-001"])
        second_count = len(self.index.list_chunks())

        self.assertEqual(first_count, second_count)


if __name__ == "__main__":
    unittest.main()
