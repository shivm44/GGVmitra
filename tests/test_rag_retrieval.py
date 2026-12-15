"""
Tests for RAG Chunking, Vector Indexing, Semantic Retrieval, and Department Filtering.
"""

import pytest
from core.rag.chunker import DocumentChunker
from core.rag.retriever import UnifiedRetriever


@pytest.fixture(scope="module")
def retriever():
    r = UnifiedRetriever()
    r.rebuild_index()
    return r


def test_chunker_generates_substantial_chunks():
    chunker = DocumentChunker()
    chunks = chunker.build_chunks()
    assert len(chunks) >= 200, f"Expected at least 200 chunks, got {len(chunks)}"

    # Check chunk schema
    for c in chunks:
        assert "chunk_id" in c and c["chunk_id"]
        assert "text" in c and len(c["text"]) > 10
        assert "dept_id" in c
        assert "title" in c
        assert "source_url" in c


def test_retrieval_university_overview(retriever):
    results = retriever.retrieve("Where is GGV located and what is its NAAC grade?")
    assert len(results) > 0
    top = results[0]
    assert top["dept_id"] == "university"
    assert "Overview" in top["title"] or "Location" in top["title"]
    assert "Koni" in top["text"]


def test_retrieval_department_filter(retriever):
    # When filtering by 'law', do not return csit chunks
    results = retriever.retrieve("What programmes are offered?", dept_filter="law")
    assert len(results) > 0
    for r in results:
        assert r["dept_id"] in ("law", "university"), f"Found leaking chunk from: {r['dept_id']}"


def test_retrieval_csit_hod(retriever):
    results = retriever.retrieve("Who is the Head of CSIT Department?", dept_filter="csit")
    assert len(results) > 0
    # Top chunk should mention Dr. Pushplata Pujari or HoD
    assert "Pushplata" in results[0]["text"] or "HoD" in results[0]["text"] or "Head" in results[0]["text"]


def test_retrieval_btech_josaa(retriever):
    results = retriever.retrieve("How to get admission in B.Tech engineering programmes?")
    assert len(results) > 0
    # Top results should mention JEE Main / JoSAA / Engineering
    combined = " ".join(r["text"] for r in results)
    assert "JEE" in combined or "JoSAA" in combined or "Engineering" in combined


def test_retrieval_empty_query(retriever):
    assert retriever.retrieve("") == []
    assert retriever.retrieve("   ") == []


def test_course_followup_fee_context():
    from core.chatbot import UniversityChatBot
    bot = UniversityChatBot()
    ctx = {}

    r1 = bot.respond("Tell me about BCA", session_ctx=ctx)
    assert "BCA" in (r1.get("programme") or "")
    assert "BCA" in r1["response"]

    r2 = bot.respond("What is its fee?", session_ctx=ctx)
    assert "BCA" in (r2.get("programme") or "")
    assert "32,000" in r2["response"] or "BCA" in r2["response"]


def test_retrieval_vc_acronym(retriever):
    for q in ("vc", "Who is the vice chancellor?"):
        results = retriever.retrieve(q)
        assert len(results) > 0
        assert results[0]["chunk_id"] == "univ_overview"
        assert "Alok Kumar Chakrawal" in results[0]["text"]
