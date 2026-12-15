"""
Tests for Multilingual Moderation & Abuse Detection.
"""

import pytest
from core.moderation import ModerationSystem


@pytest.fixture
def mod():
    return ModerationSystem()


def test_clean_academic_queries_pass(mod):
    queries = [
        "Tell me about the admission procedure for MCA",
        "Who is Dr. Pushplata Pujari?",
        "What are the hostel charges for girls?",
        "Where is Central Nalanda Library located?"
    ]
    for q in queries:
        res = mod.check(q)
        assert not res["is_abusive"], f"Clean query false positive: {q}"
        assert res["severity"] == "none"


def test_english_abuse_detected(mod):
    res_mild = mod.check("Shut up you idiot and tell me the fees")
    assert res_mild["is_abusive"]
    assert res_mild["severity"] == "mild"

    res_severe = mod.check("You motherfucker piece of trash")
    assert res_severe["is_abusive"]
    assert res_severe["severity"] == "severe"


def test_hindi_devanagari_abuse_detected(mod):
    res_mild = mod.check("यह बहुत बकवास है कमीने")
    assert res_mild["is_abusive"]

    res_severe = mod.check("अरे मादरचोद क्या बोल रहा है")
    assert res_severe["is_abusive"]
    assert res_severe["severity"] == "severe"


def test_hinglish_abuse_detected(mod):
    res_severe1 = mod.check("Bhenchod fees kyu itni jyada hai")
    assert res_severe1["is_abusive"]
    assert res_severe1["severity"] == "severe"

    res_severe2 = mod.check("bsdk answer jaldi de")
    assert res_severe2["is_abusive"]
    assert res_severe2["severity"] == "severe"

    res_mild = mod.check("kutta saala galat information de raha hai")
    assert res_mild["is_abusive"]
    assert res_mild["severity"] == "mild"


def test_leetspeak_and_repeated_chars_detected(mod):
    res = mod.check("fuuuuck this website")
    assert res["is_abusive"]

    res_leet = mod.check("sh!t answers")
    assert res["is_abusive"]


def test_academic_context_exemption(mod):
    academic_queries = [
        "What is the university policy on anti-ragging and verbal abuse?",
        "How can a student file a complaint with the Women Cell against harassment?",
        "What are the disciplinary rules against ragging on campus?"
    ]
    for q in academic_queries:
        res = mod.check(q)
        assert not res["is_abusive"], f"Academic discussion should not be blocked: {q}"
        assert res["academic_exception"] is True


def test_moderation_response_strings(mod):
    msg_en = mod.get_moderation_response("severe", "en")
    assert "Unacceptable Language" in msg_en

    msg_hi = mod.get_moderation_response("severe", "hi")
    assert "अस्वीकार्य भाषा" in msg_hi

    msg_hinglish = mod.get_moderation_response("mild", "hinglish")
    assert "respectful" in msg_hinglish
