"""
Unified Semantic & Metadata-Filtered Retriever for GGV AI Helpdesk.
Uses lemmatized TF-IDF vector indexing with exact cosine similarity,
department & programme metadata filtering, keyword boosting, and persistent caching.
"""

import os
import re
import pickle
import hashlib
from typing import List, Dict, Any, Optional
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from core.registry import find_data_dir
from core.rag.chunker import DocumentChunker
from core.multilingual import expand_query_multilingual, detect_language, lemmatize_text

CACHE_VERSION = 2
SHORT_ACRONYMS = {"vc", "ug", "pg", "cs", "it", "ai", "ml"}


class UnifiedRetriever:
    def __init__(self, data_dir: Optional[str] = None):
        self.data_dir = data_dir or find_data_dir()
        self.storage_dir = os.path.join(self.data_dir, "storage")
        os.makedirs(self.storage_dir, exist_ok=True)
        self.cache_file = os.path.join(self.storage_dir, "vector_index.pkl")

        self.chunker = DocumentChunker(self.data_dir)
        self.chunks: List[Dict[str, Any]] = []
        self.vectorizer: Optional[TfidfVectorizer] = None
        self.tfidf_matrix = None

        self._load_or_build_index()

    def _compute_data_hash(self) -> str:
        """Computes hash of all data files to detect content changes."""
        h = hashlib.sha256()
        for root, _, files in os.walk(self.data_dir):
            if "storage" in root or "reports" in root:
                continue
            for f in sorted(files):
                if f.endswith(".json"):
                    fpath = os.path.join(root, f)
                    try:
                        h.update(f.encode("utf-8"))
                        h.update(str(os.path.getmtime(fpath)).encode("utf-8"))
                    except Exception:
                        pass
        return h.hexdigest()

    def _load_or_build_index(self):
        current_hash = self._compute_data_hash()

        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "rb") as f:
                    cached = pickle.load(f)
                if (
                    cached.get("cache_version") == CACHE_VERSION
                    and cached.get("data_hash") == current_hash
                    and "chunks" in cached
                ):
                    self.chunks = cached["chunks"]
                    self.vectorizer = cached["vectorizer"]
                    self.tfidf_matrix = cached["tfidf_matrix"]
                    return
            except Exception:
                pass

        self.rebuild_index(current_hash)

    def rebuild_index(self, data_hash: Optional[str] = None):
        """Builds lemmatized vector index from all JSON sources and persists to cache."""
        self.chunks = self.chunker.build_chunks()
        if not self.chunks:
            return

        corpus = []
        for c in self.chunks:
            raw = f"{c['title']} {c['dept_name']} {c['text']}"
            lemmatized = lemmatize_text(raw, drop_stopwords=True)
            c["_lemma_title"] = lemmatize_text(c["title"])
            c["_lemma_text"] = lemmatized
            corpus.append(f"{raw} {lemmatized}")

        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
            token_pattern=r'(?u)\b\w+\b',
            max_features=14000
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(corpus)

        h = data_hash or self._compute_data_hash()
        cache_data = {
            "cache_version": CACHE_VERSION,
            "data_hash": h,
            "chunks": self.chunks,
            "vectorizer": self.vectorizer,
            "tfidf_matrix": self.tfidf_matrix
        }
        try:
            with open(self.cache_file, "wb") as f:
                pickle.dump(cache_data, f)
        except Exception:
            pass

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        dept_filter: Optional[str] = None,
        programme_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieves top relevant grounded chunks.
        Applies multilingual query expansion, NLTK lemmatization, and
        department + programme context filtering/boosting.
        """
        if not query or not query.strip() or self.tfidf_matrix is None or not self.chunks:
            return []

        lang = detect_language(query)
        effective_query = f"{programme_filter} {query}" if programme_filter else query
        expanded_query = expand_query_multilingual(effective_query, lang)
        lemmatized_query = lemmatize_text(expanded_query, drop_stopwords=True)
        combined_query = f"{expanded_query} {lemmatized_query}".strip()

        query_vec = self.vectorizer.transform([combined_query])
        cosine_scores = cosine_similarity(query_vec, self.tfidf_matrix)[0]

        query_tokens = set(expanded_query.lower().split()) | set(lemmatized_query.split())
        prog_low = programme_filter.lower() if programme_filter else ""
        prog_short = prog_low.split("(")[0].strip() if prog_low else ""

        is_fee_or_meta_query = bool(
            query_tokens & {"fee", "cost", "shulk", "kharch", "kharcha", "eligible", "duration", "intake", "seat", "admission"}
        )
        is_syllabus_query = bool(query_tokens & {"syllabus", "subject", "curriculum", "semester"})

        scored_candidates = []

        for idx, base_score in enumerate(cosine_scores):
            chunk = self.chunks[idx]
            c_dept = chunk["dept_id"]

            if dept_filter and dept_filter != "university":
                if c_dept != dept_filter and c_dept != "university":
                    continue

            final_score = float(base_score)
            chunk_text_low = chunk["text"].lower()
            title_low = chunk["title"].lower()
            lemma_text = chunk.get("_lemma_text") or lemmatize_text(chunk_text_low)
            lemma_title = chunk.get("_lemma_title") or lemmatize_text(title_low)

            for tok in query_tokens:
                if len(tok) >= 3:
                    if tok in title_low or tok in lemma_title:
                        final_score += 0.08
                    if tok in chunk_text_low or tok in lemma_text:
                        final_score += 0.03
                elif tok in SHORT_ACRONYMS:
                    pat = rf"(?<!\w){re.escape(tok)}(?!\w)"
                    if re.search(pat, title_low) or re.search(pat, lemma_title):
                        final_score += 0.08
                    if re.search(pat, chunk_text_low) or re.search(pat, lemma_text):
                        final_score += 0.03

            if dept_filter and c_dept == dept_filter:
                final_score += 0.15

            if prog_low:
                matches_prog = (
                    prog_low in title_low
                    or prog_low in chunk_text_low
                    or (len(prog_short) >= 2 and (prog_short in title_low or prog_short in chunk_text_low))
                )
                if matches_prog:
                    final_score += 0.35
                    if is_fee_or_meta_query and chunk["doc_type"] == "programmes":
                        final_score += 0.20
                    elif is_syllabus_query and chunk["doc_type"] == "courses":
                        final_score += 0.20

            if final_score > 0.05:
                scored_candidates.append({
                    "score": round(final_score, 4),
                    "chunk_id": chunk["chunk_id"],
                    "text": chunk["text"],
                    "dept_id": chunk["dept_id"],
                    "dept_name": chunk["dept_name"],
                    "school": chunk["school"],
                    "doc_type": chunk["doc_type"],
                    "title": chunk["title"],
                    "source_url": chunk["source_url"],
                    "last_verified": chunk["last_verified"]
                })

        scored_candidates.sort(key=lambda x: x["score"], reverse=True)
        return scored_candidates[:top_k]
