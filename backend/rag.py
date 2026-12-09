"""FAQ ingestion and hybrid retrieval using local FAISS and BM25 search."""
from pathlib import Path
from collections import Counter
import logging
import json
import math
import os
import re

from .config import DATA_DIR, FAISS_DIR, FAQ_DIR

# Keep the model download inside the project so it works in restricted environments.
os.environ.setdefault("HF_HOME", str(DATA_DIR / "hf_cache"))

import faiss
import numpy as np
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_BM25_K1 = 1.5
_BM25_B = 0.75
_RRF_OFFSET = 60
_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "but", "by", "can",
    "do", "does", "for", "from", "had", "has", "have", "how", "i", "in", "is",
    "it", "me", "my", "of", "on", "or", "our", "please", "should", "so", "that",
    "the", "their", "them", "there", "this", "to", "was", "we", "what", "when",
    "where", "which", "who", "with", "would", "you", "your",
}


def _tokenize(text: str) -> list[str]:
    """Normalize FAQ and query text into searchable terms for BM25."""
    return [token for token in re.findall(r"\w+", text.casefold()) if token not in _STOP_WORDS]


def _chunks_from_markdown(text: str, source: str, max_words: int = 120) -> list[dict]:
    """Split FAQ Markdown into question-and-answer passages with source labels."""
    sections = re.split(r"(?=^#{2,3} )", text, flags=re.MULTILINE)
    chunks = []
    for section in sections:
        section = section.strip()
        if not section:
            continue
        words = section.split()
        for start in range(0, len(words), max_words):
            chunk = " ".join(words[start:start + max_words]).strip()
            if chunk:
                chunks.append({"text": chunk, "source": source})
    return chunks


def _chunks_from_pdf(path: Path, max_words: int = 120) -> list[dict]:
    """Extract FAQ passages from a PDF and keep each question linked to its answer."""
    reader = PdfReader(str(path))
    lines = [
        line.strip()
        for page in reader.pages
        for line in (page.extract_text() or "").splitlines()
        if line.strip()
    ]
    records = []
    question = None
    answer_lines = []

    def save_question():
        """Turn the current PDF question and answer into bounded FAQ passages."""
        if not question:
            return
        words = " ".join(answer_lines).split()
        for start in range(0, max(len(words), 1), max_words):
            answer = " ".join(words[start:start + max_words])
            records.append({"text": f"{question} {answer}".strip(), "source": path.name})

    for line in lines:
        # The sample PDF preserves each FAQ question on its own line, while
        # long answers may wrap across lines. Treat each question as a chunk.
        if line.endswith("?") and len(line) < 180:
            save_question()
            question = line
            answer_lines = []
        elif question:
            answer_lines.append(line)
    save_question()

    # Keep support for general PDFs that do not use a question-and-answer layout.
    if not records:
        text = " ".join(lines)
        words = text.split()
        records = [
            {"text": " ".join(words[start:start + max_words]), "source": path.name}
            for start in range(0, len(words), max_words)
            if words[start:start + max_words]
        ]
    return records


class FAQVectorStore:
    """Manage the local FAISS index used to retrieve relevant FAQ passages."""
    def __init__(self):
        """Set the FAQ data paths and prepare an empty in-memory index."""
        self.index_path = FAISS_DIR / "faq.index"
        self.metadata_path = FAISS_DIR / "faq_metadata.json"
        self.model = SentenceTransformer(MODEL_NAME)
        self.index = None
        self.metadata = []
        self.bm25_documents = []
        self.bm25_lengths = []
        self.bm25_average_length = 0.0
        self.bm25_document_frequencies = Counter()

    def _prepare_bm25(self) -> None:
        """Build the small in-memory BM25 corpus from the same FAQ passages as FAISS."""
        self.bm25_documents = [_tokenize(item["text"]) for item in self.metadata]
        self.bm25_lengths = [len(document) for document in self.bm25_documents]
        self.bm25_average_length = sum(self.bm25_lengths) / len(self.bm25_lengths) if self.bm25_lengths else 0.0
        self.bm25_document_frequencies = Counter(
            term for document in self.bm25_documents for term in set(document)
        )

    def _bm25_scores(self, query: str) -> list[float]:
        """Score each FAQ passage with Okapi BM25 keyword relevance."""
        query_terms = set(_tokenize(query))
        document_count = len(self.bm25_documents)
        if not query_terms or not document_count or not self.bm25_average_length:
            return [0.0] * document_count

        scores = []
        for document, document_length in zip(self.bm25_documents, self.bm25_lengths):
            term_counts = Counter(document)
            score = 0.0
            for term in query_terms:
                term_frequency = term_counts.get(term, 0)
                if not term_frequency:
                    continue
                document_frequency = self.bm25_document_frequencies[term]
                inverse_document_frequency = math.log(
                    1 + (document_count - document_frequency + 0.5) / (document_frequency + 0.5)
                )
                length_normalizer = _BM25_K1 * (
                    1 - _BM25_B + _BM25_B * document_length / self.bm25_average_length
                )
                score += inverse_document_frequency * (
                    term_frequency * (_BM25_K1 + 1) / (term_frequency + length_normalizer)
                )
            scores.append(score)
        return scores

    def rebuild(self) -> int:
        """Read FAQ documents, create embeddings, and save a new FAISS index and metadata."""
        FAQ_DIR.mkdir(parents=True, exist_ok=True)
        records = []
        for path in sorted(FAQ_DIR.glob("*.pdf")):
            records.extend(_chunks_from_pdf(path))
        if not records:
            logger.warning("No FAQ markdown files found under %s", FAQ_DIR)
            return 0
        texts = [item["text"] for item in records]
        vectors = self.model.encode_document(
            texts,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        vectors = np.asarray(vectors, dtype="float32")
        faiss.normalize_L2(vectors)
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)
        self.metadata = records
        self._prepare_bm25()
        FAISS_DIR.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(self.index_path))
        self.metadata_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        return len(records)

    def search(self, query: str, limit: int = 3) -> list[dict]:
        """Fuse semantic FAISS and lexical BM25 rankings into one FAQ result list."""
        if self.index is None:
            if not self.index_path.exists() or not self.metadata_path.exists():
                return []
            self.index = faiss.read_index(str(self.index_path))
            self.metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))
            self._prepare_bm25()
        if self.index.ntotal == 0:
            return []

        # Retrieve extra candidates from each method so fusion can promote passages found by both.
        candidate_limit = min(max(limit * 2, limit), self.index.ntotal)
        query_vector = self.model.encode_query(query, convert_to_numpy=True, show_progress_bar=False)
        query_vector = np.asarray(query_vector, dtype="float32").reshape(1, -1)
        faiss.normalize_L2(query_vector)
        vector_scores, vector_indices = self.index.search(query_vector, candidate_limit)
        fused = {}

        # Reciprocal Rank Fusion combines ranks without requiring score-scale conversion.
        def add_rank(index: int, method: str, rank: int, score: float | None = None):
            item = fused.setdefault(index, {
                "text": self.metadata[index]["text"],
                "source": self.metadata[index]["source"],
                "distance": None,
                "bm25_score": 0.0,
                "hybrid_score": 0.0,
            })
            item["hybrid_score"] += 1.0 / (_RRF_OFFSET + rank)
            if method == "faiss":
                item["distance"] = float(1.0 - score)
            else:
                item["bm25_score"] = float(score)

        for rank, (score, index) in enumerate(zip(vector_scores[0], vector_indices[0]), start=1):
            if index >= 0:
                add_rank(int(index), "faiss", rank, float(score))

        # BM25 contributes exact word and phrase-term matches from the FAQ passages.
        bm25_scores = self._bm25_scores(query)
        bm25_order = sorted(range(len(bm25_scores)), key=bm25_scores.__getitem__, reverse=True)
        bm25_rank = 0
        for index in bm25_order:
            if bm25_scores[index] <= 0:
                continue
            bm25_rank += 1
            if bm25_rank > candidate_limit:
                break
            add_rank(index, "bm25", bm25_rank, bm25_scores[index])

        results = []
        for index, item in sorted(fused.items(), key=lambda pair: pair[1]["hybrid_score"], reverse=True)[:limit]:
            results.append(item)
        return results


_store: FAQVectorStore | None = None


def get_faq_store() -> FAQVectorStore:
    """Return the shared FAQ vector store, creating it once when first requested."""
    global _store
    if _store is None:
        _store = FAQVectorStore()
    return _store

