"""Repository-contained cloud demo retrieval tests, no external files or APIs."""
import os
import unittest
from unittest.mock import patch

from services.knowledge_base import load_source_registry, rag_profile
from services.rag import RAGIndex
from services.investigation import build_investigation_prompt, InvestigationInput


class CloudKnowledgeTests(unittest.TestCase):
    def test_default_is_local(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(rag_profile(), "local")

    def test_cloud_index_all_six_crops_and_sources(self):
        with RAGIndex(profile="cloud_demo") as index:
            index.rebuild()
            chunks = index.list_chunks()
            self.assertEqual(len(chunks), 14)
            self.assertEqual({c.crop for c in chunks}, {"rice", "wheat", "tomato", "maize", "chickpea", "rapeseed_mustard"})
            self.assertEqual({c.source_id for c in chunks}, {s["document_id"] for s in load_source_registry("cloud_demo")})
            self.assertTrue(all(c.source_url.startswith("https://") for c in chunks))
            index.rebuild()
            self.assertEqual(len(index.list_chunks()), 14)

    def test_crop_specific_retrieval(self):
        with RAGIndex(profile="cloud_demo") as index:
            index.rebuild()
            cases = [("tomato", "yellowing wilt", "CLOUD-TOMATO-01"),
                     ("rice", "brown spot", "CLOUD-RICE-02"),
                     ("wheat", "yellow stripes", "CLOUD-WHEAT-01"),
                     ("maize", "whorl damage", "CLOUD-MAIZE-01"),
                     ("chickpea", "The chickpea leaves are drooping", "CLOUD-CHICKPEA-01"),
                     ("rapeseed_mustard", "The mustard foliage is curling", "CLOUD-MUSTARD-02")]
            for crop, query, expected in cases:
                with self.subTest(crop=crop):
                    evidence = index.retrieve_case_evidence(query, crop=crop, symptom_query=query, limit=4)
                    self.assertTrue(all(c.crop == crop for c in evidence))
                    self.assertIn(expected, {c.source_id for c in evidence})

    def test_notes_have_section_not_pdf_and_source_url(self):
        with RAGIndex(profile="cloud_demo") as index:
            index.rebuild(source_ids=["CLOUD-TOMATO-01"])
            evidence = tuple(index.list_chunks())
            investigation = InvestigationInput(crop="tomato", language="en", problem_description="Wilt", symptom_progression="", affected_parts=("Leaves",), fertilizer_history="", irrigation_information="", additional_context="", image_bytes=(b"fixture",), image_names=("fixture.jpg",))
            prompt = build_investigation_prompt(investigation, evidence)
            self.assertIn("Note section: 1", prompt)
            self.assertIn(evidence[0].source_url, prompt)
            self.assertNotIn("PDF page:", prompt)

    def test_invalid_profile_rejected(self):
        with patch.dict(os.environ, {"ANNRAKSHA_RAG_PROFILE": "unknown"}):
            with self.assertRaises(ValueError):
                RAGIndex(":memory:")
