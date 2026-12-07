"""Offline unit tests for Agents/Foundry-IQ.

Verifies the five chunking levels in ``examples/chunking_strategies.py`` and
checks evidence parity between the README pair, ``docs/EXPLANATION.md``, and
the merged ``5-ways-chunking/`` chapter. Runs with the Python standard library
only (no network, Azure subscription, or LLM calls).
"""

from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import unittest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from examples import chunking_strategies as cs  # noqa: E402


class FixedSizeChunkingTests(unittest.TestCase):
    def test_article_paragraph_1_splits_mid_word(self) -> None:
        chunks = cs.fixed_size_chunk(cs.PARAGRAPH_1, chunk_size=20)
        self.assertEqual(len(cs.PARAGRAPH_1), 79)
        self.assertEqual(
            chunks,
            [
                "This is the first pa",
                "ragraph. This senten",
                "ce is a bit long and",
                " needs to be split.",
            ],
        )
        self.assertEqual(cs.count_mid_word_splits(cs.PARAGRAPH_1, chunks), 2)

    def test_full_two_paragraph_sample_and_overlap(self) -> None:
        chunks = cs.fixed_size_chunk(cs.TWO_PARAGRAPH_SAMPLE, chunk_size=20)
        self.assertEqual(len(cs.TWO_PARAGRAPH_SAMPLE), 137)
        self.assertEqual(len(chunks), 7)
        self.assertEqual("".join(chunks), cs.TWO_PARAGRAPH_SAMPLE)
        self.assertEqual(cs.count_mid_word_splits(cs.TWO_PARAGRAPH_SAMPLE, chunks), 3)

        overlapped = cs.fixed_size_chunk("abcdefghij", chunk_size=4, overlap=2)
        self.assertEqual(overlapped, ["abcd", "cdef", "efgh", "ghij"])

    def test_empty_input_returns_empty_list(self) -> None:
        self.assertEqual(cs.fixed_size_chunk("", chunk_size=20), [])

    def test_invalid_parameters_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            cs.fixed_size_chunk("abc", chunk_size=0)
        with self.assertRaises(ValueError):
            cs.fixed_size_chunk("abc", chunk_size=10, overlap=10)
        with self.assertRaises(ValueError):
            cs.fixed_size_chunk("abc", chunk_size=10, overlap=-1)


class RecursiveChunkingTests(unittest.TestCase):
    def test_article_two_paragraph_sample_zero_mid_word_splits(self) -> None:
        chunks = cs.recursive_chunk(cs.TWO_PARAGRAPH_SAMPLE, max_chars=30)
        self.assertEqual(
            chunks,
            [
                "This is the first paragraph.",
                "This sentence is a bit long",
                "and needs to be split.",
                "This is the second paragraph.",
                "It also needs to be split.",
            ],
        )
        self.assertTrue(all(len(c) <= 30 for c in chunks))
        self.assertEqual(cs.count_mid_word_splits(cs.TWO_PARAGRAPH_SAMPLE, chunks), 0)

    def test_long_unbroken_token_falls_back_to_fixed_size(self) -> None:
        chunks = cs.recursive_chunk("abcdefghijklmnop", max_chars=5)
        self.assertEqual(chunks, ["abcde", "fghij", "klmno", "p"])

    def test_invalid_parameters_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            cs.recursive_chunk("hello", max_chars=0)
        with self.assertRaises(ValueError):
            cs.recursive_chunk("hello", max_chars=10, separators=("",))


class DocumentBasedChunkingTests(unittest.TestCase):
    def test_article_chapter_sample_splits_on_headings(self) -> None:
        chunks = cs.document_based_chunk(cs.CHAPTER_SAMPLE, heading_prefix="# ")
        self.assertEqual(
            chunks,
            [
                "Chapter 1\nThis is the content of the first chapter.",
                "Chapter 2\nThis is the content of the second chapter.",
            ],
        )

    def test_empty_heading_prefix_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            cs.document_based_chunk(cs.CHAPTER_SAMPLE, heading_prefix="")


class SemanticChunkingTests(unittest.TestCase):
    def test_cosine_similarity_identities(self) -> None:
        self.assertAlmostEqual(cs.cosine_similarity([1.0, 0.0], [1.0, 0.0]), 1.0)
        self.assertAlmostEqual(cs.cosine_similarity([1.0, 0.0], [0.0, 1.0]), 0.0)
        self.assertEqual(cs.cosine_similarity([0.0, 0.0], [1.0, 1.0]), 0.0)

    def test_article_ml_sample_with_illustrative_vectors(self) -> None:
        chunks, sims = cs.semantic_chunk(
            cs.SEMANTIC_SAMPLE,
            similarity_threshold=0.5,
            vectors=cs.ILLUSTRATIVE_SEMANTIC_VECTORS,
        )
        self.assertEqual(sims, [0.9875, 0.3324])
        self.assertEqual(len(chunks), 2)
        self.assertEqual(
            chunks[0],
            "Machine learning is a type of artificial intelligence. "
            "It enables computers to learn and improve from data.",
        )
        self.assertEqual(
            chunks[1],
            "Deep learning is a subfield of machine learning, "
            "using neural networks for complex data analysis.",
        )

    def test_bag_of_words_fallback_without_external_vectors(self) -> None:
        text = "Cats chase mice. Cats chase birds. Quantum optics studies photons."
        chunks, sims = cs.semantic_chunk(text, similarity_threshold=0.5)
        self.assertEqual(len(sims), 2)
        self.assertGreater(sims[0], 0.5)
        self.assertEqual(sims[1], 0.0)
        self.assertEqual(len(chunks), 2)

    def test_invalid_threshold_or_vector_count_raises(self) -> None:
        with self.assertRaises(ValueError):
            cs.semantic_chunk(cs.SEMANTIC_SAMPLE, similarity_threshold=1.5)
        with self.assertRaises(ValueError):
            cs.semantic_chunk(cs.SEMANTIC_SAMPLE, vectors=[[1.0, 0.0]])


class AgenticChunkingTests(unittest.TestCase):
    def test_grouped_mode_merges_matching_topics(self) -> None:
        chunks = cs.agentic_chunk_propositions(cs.PROPOSITIONS_SAMPLE, group_by_topic=True)
        self.assertEqual(len(chunks), 2)
        self.assertEqual(chunks[0].topic, "dates_and_times")
        self.assertEqual(len(chunks[0].propositions), 2)
        self.assertEqual(chunks[1].topic, "performance_and_returns")
        self.assertEqual(len(chunks[1].propositions), 3)

    def test_per_proposition_mode_matches_original_snippet_count(self) -> None:
        chunks = cs.agentic_chunk_propositions(cs.PROPOSITIONS_SAMPLE, group_by_topic=False)
        self.assertEqual(len(chunks), 5)
        self.assertEqual(
            sum(1 for c in chunks if c.topic == "dates_and_times"),
            2,
        )
        self.assertEqual(
            sum(1 for c in chunks if c.topic == "performance_and_returns"),
            3,
        )

    def test_cli_json_and_text_modes(self) -> None:
        buf_json = io.StringIO()
        with contextlib.redirect_stdout(buf_json):
            rc = cs.main(["--json"])
        self.assertEqual(rc, 0)
        payload = json.loads(buf_json.getvalue())
        self.assertEqual(payload["level1_fixed_para1"]["chunk_count"], 4)
        self.assertEqual(payload["level2_recursive"]["chunk_count"], 5)

        buf_text = io.StringIO()
        with contextlib.redirect_stdout(buf_text):
            rc_text = cs.main([])
        self.assertEqual(rc_text, 0)
        self.assertIn("Level 5 (Agentic", buf_text.getvalue())


class EvidenceParityTests(unittest.TestCase):
    def test_foundry_iq_activity_and_source_numbers_match_explanation(self) -> None:
        explanation = (PROJECT_ROOT / "docs" / "EXPLANATION.md").read_text(encoding="utf-8")
        readme_en = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        for token in (
            "2025-11-01-preview",
            "1455",
            "102",
            "2341",
            "741",
            "2985",
            "82",
            "2796",
            "3072",
            "512-1024",
            "2025-12-09",
        ):
            self.assertIn(token, explanation, f"{token} missing from docs/EXPLANATION.md")
        for kind in (
            "azureBlob",
            "searchIndex",
            "indexedOneLake",
            "indexedSharePoint",
            "remoteSharePoint",
            "web",
        ):
            self.assertIn(f"`{kind}`", explanation)
            self.assertIn(f"`{kind}`", readme_en)

    def test_chunking_example_inputs_match_chapter_article(self) -> None:
        chapter = (PROJECT_ROOT / "5-ways-chunking" / "readme.md").read_text(encoding="utf-8")
        self.assertIn(cs.PARAGRAPH_1, chapter)
        self.assertIn(cs.PARAGRAPH_2, chapter)
        self.assertIn(cs.SEMANTIC_SAMPLE, chapter)
        for prop in cs.PROPOSITIONS_SAMPLE:
            self.assertIn(prop, chapter)

    def test_readme_results_match_recomputed_chunking_output(self) -> None:
        computed = cs.run_all_examples()
        readme_en = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        readme_cn = (PROJECT_ROOT / "README-CN.md").read_text(encoding="utf-8")
        expected_tokens = [
            str(computed["level1_fixed_para1"]["input_chars"]),
            str(computed["level1_fixed_full"]["input_chars"]),
            str(computed["level1_fixed_full"]["chunk_count"]),
            str(computed["level2_recursive"]["chunk_count"]),
            str(computed["level3_document"]["chunk_count"]),
            str(computed["level4_semantic"]["adjacent_cosine_similarities"][0]),
            str(computed["level4_semantic"]["adjacent_cosine_similarities"][1]),
            str(computed["level5_agentic_grouped"]["chunk_count"]),
            str(computed["level5_agentic_per_proposition"]["chunk_count"]),
        ]
        for token in expected_tokens:
            self.assertIn(token, readme_en, f"recomputed value {token} missing from README.md")
            self.assertIn(token, readme_cn, f"recomputed value {token} missing from README-CN.md")

    def test_bilingual_readme_and_docs_files_exist(self) -> None:
        required = [
            "README.md",
            "README-CN.md",
            "docs/EXPLANATION.md",
            "docs/EXPLANATION_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
            "examples/chunking_strategies.py",
            "5-ways-chunking/readme.md",
            "5-ways-chunking/README-CN.md",
        ]
        for rel in required:
            self.assertTrue((PROJECT_ROOT / rel).is_file(), f"missing required file {rel}")


if __name__ == "__main__":
    unittest.main()
