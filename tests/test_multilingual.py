"""
Tests for Multilingual Query Understanding (English, Hindi Devanagari, Hinglish).
"""

import pytest
from core.multilingual import detect_language, expand_query_multilingual, lemmatize_text, lemmatize_token
from core.rag.retriever import UnifiedRetriever


@pytest.fixture(scope="module")
def retriever():
    return UnifiedRetriever()


def test_language_detection():
    # English
    assert detect_language("Who is the head of department?") == "en"
    assert detect_language("Tell me about MCA fees.") == "en"

    # Hindi Devanagari
    assert detect_language("CSIT विभाग के विभागाध्यक्ष कौन हैं?") == "hi"
    assert detect_language("प्रवेश प्रक्रिया क्या है?") == "hi"

    # Hinglish
    assert detect_language("CSIT department ke HOD kaun hain?") == "hinglish"
    assert detect_language("MCA ki fees kitni hai?") == "hinglish"
    assert detect_language("GGV kahan par hai?") == "hinglish"


def test_multilingual_equivalence_retrieval(retriever):
    """
    Verifies that equivalent English, Hindi, and Hinglish queries
    retrieve the same underlying department fact.
    """
    q_en = "Who is the head of the CSIT Department?"
    q_hi = "CSIT विभाग के विभागाध्यक्ष कौन हैं?"
    q_hinglish = "CSIT department ke HOD kaun hain?"

    res_en = retriever.retrieve(q_en, dept_filter="csit")
    res_hi = retriever.retrieve(q_hi, dept_filter="csit")
    res_hinglish = retriever.retrieve(q_hinglish, dept_filter="csit")

    assert len(res_en) > 0
    assert len(res_hi) > 0
    assert len(res_hinglish) > 0

    # All three must retrieve the CSIT Overview/Leadership chunk at top
    assert res_en[0]["chunk_id"] == "csit_info"
    assert res_hi[0]["chunk_id"] == "csit_info"
    assert res_hinglish[0]["chunk_id"] == "csit_info"


def test_multilingual_fee_query(retriever):
    q_en = "What are the fees for MCA?"
    q_hinglish = "MCA ki fees kitni hai?"

    res_en = retriever.retrieve(q_en, dept_filter="csit")
    res_hinglish = retriever.retrieve(q_hinglish, dept_filter="csit")

    assert any("mca" in r["chunk_id"].lower() or "csit_info" in r["chunk_id"] for r in res_en)
    assert any("mca" in r["chunk_id"].lower() or "csit_info" in r["chunk_id"] for r in res_hinglish)


def test_lemmatization_normalization():
    assert lemmatize_token("fees") == "fee"
    assert lemmatize_token("courses") == "course"
    assert lemmatize_token("bca") == "bca"
    assert lemmatize_token("vc") == "vc"
    assert "fee" in lemmatize_text("What are the fees for BCA courses?")


def test_short_acronym_synonym_expansion():
    expanded_vc = expand_query_multilingual("vc", "en").lower()
    assert "vice chancellor" in expanded_vc
    assert "alok kumar chakrawal" in expanded_vc

    # Ensure word-boundary matching does not trigger on substrings
    expanded_other = expand_query_multilingual("customer service", "en").lower()
    assert "vice chancellor" not in expanded_other
