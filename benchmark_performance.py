"""
Benchmark Performance & Retrieval Metrics for GGV AI Helpdesk.
Measures ingestion time, index creation time, cache load time,
retrieval latency, memory consumption, index size, and retrieval MRR.
"""

import os
import time
import psutil
from core.rag.chunker import DocumentChunker
from core.rag.retriever import UnifiedRetriever

EVALUATION_DATASET = [
    # (Query, Expected Department/Chunk Key)
    ("Who is the head of the CSIT Department?", "csit"),
    ("CSIT विभाग के विभागाध्यक्ष कौन हैं?", "csit"),
    ("CSIT department ke HOD kaun hain?", "csit"),
    ("What is GGV and where is it located?", "university"),
    ("GGV क्या है और कहाँ स्थित है?", "university"),
    ("How does admission via CUET UG work?", "university"),
    ("What programmes does the Law department offer?", "law"),
    ("Mathematics department faculty details", "mathematics"),
    ("What are the hostel facilities on campus?", "university"),
    ("B.Tech Chemical Engineering admission procedure", "chemical_eng"),
    ("What courses are offered by Pharmacy department?", "pharmacy"),
    ("Central Nalanda Library books and access hours", "university"),
    ("Placement packages and top recruiters for CSIT", "csit"),
    ("Department of Economics B.A. Honours eligibility", "economics"),
    ("Biotechnology department thrust areas", "biotechnology")
]


def run_benchmark():
    process = psutil.Process(os.getpid())
    mem_before = process.memory_info().rss / (1024 * 1024)

    # 1. Ingestion / Chunking Time
    t0 = time.perf_counter()
    chunker = DocumentChunker()
    chunks = chunker.build_chunks()
    t_ingest = (time.perf_counter() - t0) * 1000

    # 2. Index Building Time
    retriever = UnifiedRetriever()
    t0 = time.perf_counter()
    retriever.rebuild_index()
    t_index_build = (time.perf_counter() - t0) * 1000

    # 3. Cache Loading Time
    t0 = time.perf_counter()
    cached_retriever = UnifiedRetriever()
    t_cache_load = (time.perf_counter() - t0) * 1000

    # 4. Retrieval Latency & Evaluation Metrics
    latencies = []
    p_at_1 = 0
    p_at_3 = 0
    reciprocal_ranks = []

    for query, expected_dept in EVALUATION_DATASET:
        t0 = time.perf_counter()
        results = cached_retriever.retrieve(query, top_k=3)
        dt = (time.perf_counter() - t0) * 1000
        latencies.append(dt)

        # Check ranking
        found_rank = 0
        for rank, r in enumerate(results, 1):
            if r["dept_id"] == expected_dept or expected_dept in r["chunk_id"]:
                found_rank = rank
                break

        if found_rank == 1:
            p_at_1 += 1
            p_at_3 += 1
            reciprocal_ranks.append(1.0)
        elif 1 < found_rank <= 3:
            p_at_3 += 1
            reciprocal_ranks.append(1.0 / found_rank)
        else:
            reciprocal_ranks.append(0.0)

    avg_latency = sum(latencies) / len(latencies)
    mrr = sum(reciprocal_ranks) / len(reciprocal_ranks)
    precision_1 = p_at_1 / len(EVALUATION_DATASET)
    precision_3 = p_at_3 / len(EVALUATION_DATASET)

    # 5. Memory & Storage Metrics
    mem_after = process.memory_info().rss / (1024 * 1024)
    mem_used = mem_after - mem_before

    index_file = cached_retriever.cache_file
    index_size_kb = os.path.getsize(index_file) / 1024 if os.path.exists(index_file) else 0

    results_summary = {
        "total_chunks": len(chunks),
        "ingestion_time_ms": round(t_ingest, 2),
        "index_build_time_ms": round(t_index_build, 2),
        "cache_load_time_ms": round(t_cache_load, 2),
        "avg_retrieval_latency_ms": round(avg_latency, 2),
        "memory_used_mb": round(mem_used, 2),
        "total_resident_memory_mb": round(mem_after, 2),
        "vector_index_size_kb": round(index_size_kb, 2),
        "precision_at_1": round(precision_1, 3),
        "precision_at_3": round(precision_3, 3),
        "mean_reciprocal_rank_mrr": round(mrr, 3)
    }

    print("=== PERFORMANCE & RETRIEVAL BENCHMARK RESULTS ===")
    for k, v in results_summary.items():
        print(f"  {k}: {v}")
    return results_summary


if __name__ == "__main__":
    run_benchmark()
