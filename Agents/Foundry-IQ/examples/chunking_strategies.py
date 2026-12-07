#!/usr/bin/env python3
"""Offline standard-library implementation of the five RAG chunking levels.

Reproduces the worked examples documented in ``5-ways-chunking/readme.md``
without external packages, network calls, or Azure OpenAI requests.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import json
import math
import re
import sys
from typing import Callable, Sequence


# Worked-example inputs copied verbatim from 5-ways-chunking/readme.md.
PARAGRAPH_1 = (
    "This is the first paragraph. "
    "This sentence is a bit long and needs to be split."
)
PARAGRAPH_2 = "This is the second paragraph. It also needs to be split."
TWO_PARAGRAPH_SAMPLE = f"{PARAGRAPH_1}\n\n{PARAGRAPH_2}"

CHAPTER_SAMPLE = (
    "# Chapter 1\n"
    "This is the content of the first chapter.\n"
    "# Chapter 2\n"
    "This is the content of the second chapter."
)

SEMANTIC_SAMPLE = (
    "Machine learning is a type of artificial intelligence. "
    "It enables computers to learn and improve from data. "
    "Deep learning is a subfield of machine learning, "
    "using neural networks for complex data analysis."
)

# Illustrative 4-axis concept vectors [ml_basics, data_learning, deep_nn, complex_analysis]
# representing the article's stated assumption: high sim(S1, S2), low sim(S2, S3).
# Real production semantic chunking replaces these with pre-trained embedding vectors.
ILLUSTRATIVE_SEMANTIC_VECTORS: list[list[float]] = [
    [0.90, 0.70, 0.10, 0.10],  # Sentence 1: Machine learning / AI
    [0.80, 0.85, 0.10, 0.15],  # Sentence 2: Computers learn from data
    [0.20, 0.15, 0.95, 0.85],  # Sentence 3: Deep learning / neural networks
]

PROPOSITIONS_SAMPLE: list[str] = [
    "The month is October.",
    "The year is 2023.",
    (
        "One of the most important things that I didn't understand about the "
        "world as a child was the degree to which the returns for performance "
        "are superlinear."
    ),
    "Teachers and coaches implicitly told us that the returns were linear.",
    "I heard a thousand times that 'You get out what you put in.'",
]


@dataclass(frozen=True)
class AgenticChunk:
    chunk_id: str
    topic: str
    summary: str
    propositions: list[str]


def fixed_size_chunk(text: str, chunk_size: int = 20, overlap: int = 0) -> list[str]:
    """Level 1: Split text into fixed-length character slices."""
    if not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer")
    if not isinstance(overlap, int) or overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must satisfy 0 <= overlap < chunk_size")
    if not text:
        return []
    step = chunk_size - overlap
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start += step
    return chunks


def count_mid_word_splits(text: str, chunks: Sequence[str]) -> int:
    """Count adjacent chunk boundaries that cut through an alphanumeric word."""
    if len(chunks) <= 1:
        return 0
    breaks = 0
    cursor = 0
    positions: list[tuple[int, int]] = []
    for chunk in chunks:
        idx = text.find(chunk, cursor)
        if idx == -1:
            positions.append((-1, -1))
        else:
            positions.append((idx, idx + len(chunk)))
            cursor = idx + len(chunk)
    for (left, (_, left_end)), (right, (right_start, _)) in zip(
        zip(chunks, positions), zip(chunks[1:], positions[1:])
    ):
        if (
            left
            and right
            and left_end != -1
            and left_end == right_start
            and left[-1].isalnum()
            and right[0].isalnum()
        ):
            breaks += 1
    return breaks


def _split_keeping_punctuation(text: str, separator: str) -> list[str]:
    """Split on a separator; keep sentence-ending punctuation attached."""
    if separator in (".", "!", "?"):
        parts = text.split(separator)
        result: list[str] = []
        for idx, part in enumerate(parts):
            cleaned = part.strip()
            if not cleaned:
                continue
            if idx < len(parts) - 1:
                result.append(cleaned + separator)
            else:
                result.append(cleaned)
        return result
    return [part.strip() for part in text.split(separator) if part.strip()]


def _pack_units(units: Sequence[str], max_chars: int, joiner: str) -> list[str]:
    """Greedily pack units without exceeding max_chars."""
    packed: list[str] = []
    current = ""
    for unit in units:
        if not current:
            current = unit
        elif len(current) + len(joiner) + len(unit) <= max_chars:
            current = f"{current}{joiner}{unit}"
        else:
            packed.append(current)
            current = unit
    if current:
        packed.append(current)
    return packed


def recursive_chunk(
    text: str,
    max_chars: int = 30,
    separators: Sequence[str] = ("\n\n", ".", " "),
) -> list[str]:
    """Level 2: Split text top-down by ordered delimiters until chunks fit."""
    if not isinstance(max_chars, int) or max_chars <= 0:
        raise ValueError("max_chars must be a positive integer")
    valid_seps = [s for s in separators if s != ""]
    if not valid_seps:
        raise ValueError("separators must contain at least one non-empty delimiter")
    stripped = text.strip()
    if not stripped:
        return []
    if len(stripped) <= max_chars:
        return [stripped]

    def _recurse(segment: str, sep_index: int) -> list[str]:
        if len(segment) <= max_chars:
            return [segment]
        if sep_index >= len(valid_seps):
            return fixed_size_chunk(segment, chunk_size=max_chars)
        sep = valid_seps[sep_index]
        pieces = _split_keeping_punctuation(segment, sep)
        if len(pieces) <= 1:
            return _recurse(segment, sep_index + 1)
        if sep == " ":
            merged = _pack_units(pieces, max_chars=max_chars, joiner=" ")
            out: list[str] = []
            for item in merged:
                if len(item) <= max_chars:
                    out.append(item)
                else:
                    out.extend(_recurse(item, sep_index + 1))
            return out
        out = []
        for piece in pieces:
            if len(piece) <= max_chars:
                out.append(piece)
            else:
                out.extend(_recurse(piece, sep_index + 1))
        return out

    return _recurse(stripped, 0)


def document_based_chunk(text: str, heading_prefix: str = "# ") -> list[str]:
    """Level 3: Split structured text at natural heading markers."""
    if not heading_prefix:
        raise ValueError("heading_prefix must be non-empty")
    chunks: list[str] = []
    current_lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith(heading_prefix):
            if current_lines:
                chunks.append("\n".join(current_lines))
                current_lines = []
            current_lines.append(line[len(heading_prefix):].strip())
        else:
            current_lines.append(line)
    if current_lines:
        chunks.append("\n".join(current_lines))
    return chunks


def split_sentences(text: str) -> list[str]:
    """Split prose into sentences on terminal punctuation."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length numeric vectors."""
    if len(vec_a) != len(vec_b) or not vec_a:
        raise ValueError("vectors must be non-empty and have equal length")
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def bag_of_words_vectors(sentences: Sequence[str]) -> list[list[float]]:
    """Build deterministic lowercase token-frequency vectors for arbitrary text."""
    tokenized = [re.findall(r"[a-z0-9]+", s.lower()) for s in sentences]
    vocab = sorted({tok for tokens in tokenized for tok in tokens})
    if not vocab:
        return [[0.0] for _ in sentences]
    vectors: list[list[float]] = []
    for tokens in tokenized:
        counts = Counter(tokens)
        vectors.append([float(counts[word]) for word in vocab])
    return vectors


def semantic_chunk(
    text: str,
    similarity_threshold: float = 0.5,
    vectors: Sequence[Sequence[float]] | None = None,
) -> tuple[list[str], list[float]]:
    """Level 4: Group adjacent sentences whose vector cosine similarity meets threshold."""
    if not -1.0 <= similarity_threshold <= 1.0:
        raise ValueError("similarity_threshold must be between -1.0 and 1.0")
    sentences = split_sentences(text)
    if not sentences:
        return [], []
    if len(sentences) == 1:
        return sentences, []
    sentence_vectors = (
        list(vectors) if vectors is not None else bag_of_words_vectors(sentences)
    )
    if len(sentence_vectors) != len(sentences):
        raise ValueError(
            f"expected {len(sentences)} vectors for {len(sentences)} sentences, "
            f"got {len(sentence_vectors)}"
        )

    similarities: list[float] = []
    groups: list[list[str]] = [[sentences[0]]]
    for idx in range(len(sentences) - 1):
        sim = cosine_similarity(sentence_vectors[idx], sentence_vectors[idx + 1])
        similarities.append(round(sim, 4))
        if sim >= similarity_threshold:
            groups[-1].append(sentences[idx + 1])
        else:
            groups.append([sentences[idx + 1]])
    return [" ".join(group) for group in groups], similarities


def default_topic_classifier(proposition: str) -> tuple[str, str]:
    """Deterministic offline stand-in for the LLM topic steward in Level 5."""
    words = set(re.findall(r"[a-z0-9]+", proposition.lower()))
    if words & {"month", "year", "october", "2023", "date", "dates"}:
        return (
            "dates_and_times",
            "This chunk contains information about dates and times.",
        )
    if words & {"return", "returns", "performance", "linear", "superlinear", "put"}:
        return (
            "performance_and_returns",
            "This chunk contains reflections on performance, effort, and returns.",
        )
    return ("general", "This chunk contains general statements.")


def agentic_chunk_propositions(
    propositions: Sequence[str],
    group_by_topic: bool = True,
    classifier: Callable[[str], tuple[str, str]] = default_topic_classifier,
) -> list[AgenticChunk]:
    """Level 5: Assign propositions to topic chunks with summaries.

    Set ``group_by_topic=True`` to match the merged-chunk diagram in
    ``5-ways-chunking/images/wx-01b1fb2065e0.webp``, or ``group_by_topic=False``
    to reproduce the one-chunk-per-proposition behavior of the original
    ``AgenticChunker`` snippet in ``5-ways-chunking/readme.md``.
    """
    if not group_by_topic:
        chunks: list[AgenticChunk] = []
        for idx, prop in enumerate(propositions, 1):
            topic, summary = classifier(prop)
            chunks.append(
                AgenticChunk(
                    chunk_id=f"c{idx:04d}",
                    topic=topic,
                    summary=summary,
                    propositions=[prop],
                )
            )
        return chunks

    order: list[str] = []
    grouped: dict[str, tuple[str, list[str]]] = {}
    for prop in propositions:
        topic, summary = classifier(prop)
        if topic not in grouped:
            order.append(topic)
            grouped[topic] = (summary, [prop])
        else:
            grouped[topic][1].append(prop)
    return [
        AgenticChunk(
            chunk_id=f"g{idx:04d}",
            topic=topic,
            summary=grouped[topic][0],
            propositions=grouped[topic][1],
        )
        for idx, topic in enumerate(order, 1)
    ]


def run_all_examples() -> dict:
    """Run all five chunking levels on the worked examples from 5-ways-chunking."""
    l1_para1 = fixed_size_chunk(PARAGRAPH_1, chunk_size=20)
    l1_full = fixed_size_chunk(TWO_PARAGRAPH_SAMPLE, chunk_size=20)
    l2_full = recursive_chunk(TWO_PARAGRAPH_SAMPLE, max_chars=30)
    l3_chapters = document_based_chunk(CHAPTER_SAMPLE, heading_prefix="# ")
    l4_chunks, l4_sims = semantic_chunk(
        SEMANTIC_SAMPLE,
        similarity_threshold=0.5,
        vectors=ILLUSTRATIVE_SEMANTIC_VECTORS,
    )
    l5_grouped = agentic_chunk_propositions(PROPOSITIONS_SAMPLE, group_by_topic=True)
    l5_per_prop = agentic_chunk_propositions(PROPOSITIONS_SAMPLE, group_by_topic=False)
    return {
        "level1_fixed_para1": {
            "input_chars": len(PARAGRAPH_1),
            "chunk_size": 20,
            "chunk_count": len(l1_para1),
            "mid_word_splits": count_mid_word_splits(PARAGRAPH_1, l1_para1),
            "chunks": l1_para1,
        },
        "level1_fixed_full": {
            "input_chars": len(TWO_PARAGRAPH_SAMPLE),
            "chunk_size": 20,
            "chunk_count": len(l1_full),
            "mid_word_splits": count_mid_word_splits(TWO_PARAGRAPH_SAMPLE, l1_full),
            "chunks": l1_full,
        },
        "level2_recursive": {
            "input_chars": len(TWO_PARAGRAPH_SAMPLE),
            "max_chars": 30,
            "chunk_count": len(l2_full),
            "mid_word_splits": count_mid_word_splits(TWO_PARAGRAPH_SAMPLE, l2_full),
            "chunks": l2_full,
        },
        "level3_document": {
            "chunk_count": len(l3_chapters),
            "chunks": l3_chapters,
        },
        "level4_semantic": {
            "similarity_threshold": 0.5,
            "adjacent_cosine_similarities": l4_sims,
            "chunk_count": len(l4_chunks),
            "chunks": l4_chunks,
        },
        "level5_agentic_grouped": {
            "proposition_count": len(PROPOSITIONS_SAMPLE),
            "chunk_count": len(l5_grouped),
            "chunks": [asdict(c) for c in l5_grouped],
        },
        "level5_agentic_per_proposition": {
            "proposition_count": len(PROPOSITIONS_SAMPLE),
            "chunk_count": len(l5_per_prop),
            "chunks": [asdict(c) for c in l5_per_prop],
        },
    }


def format_report(results: dict) -> str:
    """Format a concise deterministic console summary of all five levels."""
    lines: list[str] = []
    l1p = results["level1_fixed_para1"]
    l1f = results["level1_fixed_full"]
    lines.append(
        f"Level 1 (Fixed size, 20 chars): para1 {l1p['input_chars']} chars -> "
        f"{l1p['chunk_count']} chunks ({l1p['mid_word_splits']} mid-word splits); "
        f"full {l1f['input_chars']} chars -> {l1f['chunk_count']} chunks "
        f"({l1f['mid_word_splits']} mid-word splits)"
    )
    for i, c in enumerate(l1p["chunks"], 1):
        lines.append(f"  L1-P1 Chunk {i}: {c!r}")

    l2 = results["level2_recursive"]
    lines.append(
        f"Level 2 (Recursive, max {l2['max_chars']} chars): full {l2['input_chars']} chars -> "
        f"{l2['chunk_count']} chunks ({l2['mid_word_splits']} mid-word splits)"
    )
    for i, c in enumerate(l2["chunks"], 1):
        lines.append(f"  L2 Chunk {i}: {c!r}")

    l3 = results["level3_document"]
    lines.append(f"Level 3 (Document based, '# '): {l3['chunk_count']} chunks")
    for i, c in enumerate(l3["chunks"], 1):
        lines.append(f"  L3 Chunk {i}: {c!r}")

    l4 = results["level4_semantic"]
    lines.append(
        f"Level 4 (Semantic, threshold {l4['similarity_threshold']}, "
        f"illustrative vectors): adjacent cosines={l4['adjacent_cosine_similarities']} "
        f"-> {l4['chunk_count']} chunks"
    )
    for i, c in enumerate(l4["chunks"], 1):
        lines.append(f"  L4 Chunk {i}: {c!r}")

    l5g = results["level5_agentic_grouped"]
    l5p = results["level5_agentic_per_proposition"]
    lines.append(
        f"Level 5 (Agentic, offline rule steward): {l5g['proposition_count']} propositions -> "
        f"{l5g['chunk_count']} grouped chunks "
        f"(original snippet behavior: {l5p['chunk_count']} per-proposition chunks)"
    )
    for item in l5g["chunks"]:
        lines.append(
            f"  L5 {item['chunk_id']} [{item['topic']}] "
            f"({len(item['propositions'])} props): {item['summary']}"
        )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run offline worked examples for the five RAG chunking levels."
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON instead of the text summary.",
    )
    args = parser.parse_args(argv)
    results = run_all_examples()
    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        print(format_report(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
