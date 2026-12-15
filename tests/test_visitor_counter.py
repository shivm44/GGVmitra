"""
Tests for Visitor Counter Subsystem & Deduplication Logic.
"""

import os
import tempfile
import pytest
from core.counter import VisitorCounter


@pytest.fixture
def temp_counter():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield VisitorCounter(tmpdir)


def test_initial_counter_value(temp_counter):
    val = temp_counter.get_count()
    assert val == 1024


def test_counter_increments_for_new_session(temp_counter):
    c1 = temp_counter.record_visit(is_new_session=True)
    assert c1 == 1025

    c2 = temp_counter.record_visit(is_new_session=True)
    assert c2 == 1026


def test_counter_does_not_increment_for_existing_session(temp_counter):
    c1 = temp_counter.record_visit(is_new_session=True)
    assert c1 == 1025

    # Simulate 5 chat messages / rerenders in the same session
    for _ in range(5):
        c_same = temp_counter.record_visit(is_new_session=False)
        assert c_same == 1025, "Counter inflated on repeated visit within same session!"

    # New session arrives
    c_new = temp_counter.record_visit(is_new_session=True)
    assert c_new == 1026
