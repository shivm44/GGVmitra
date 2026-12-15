"""
Tests for Data Integrity, School > Department Hierarchy, and University Coverage.
"""

import os
import json
from collections import defaultdict
import pytest
from core.registry import DepartmentRegistry, load_json


@pytest.fixture
def registry():
    return DepartmentRegistry()


def test_registry_contains_33_departments(registry):
    depts = registry.get_all()
    assert len(depts) == 33, f"Expected 33 official departments, found {len(depts)}"


def test_no_duplicate_department_ids(registry):
    depts = registry.get_all()
    ids = [d["department_id"] for d in depts]
    assert len(ids) == len(set(ids)), "Found duplicate department IDs"


def test_all_11_schools_represented(registry):
    depts = registry.get_all()
    schools = {d["school"] for d in depts}
    assert len(schools) == 11, f"Expected 11 Schools of Studies, found {len(schools)}: {schools}"
    school_records = registry.get_schools()
    assert len(school_records) == 11, f"Expected 11 entries in schools_registry.json, found {len(school_records)}"


def test_department_directory_files_exist(registry):
    required_files = [
        "department_info.json",
        "faculty.json",
        "programmes.json",
        "courses.json",
        "facilities.json",
        "research.json",
        "contacts.json",
        "admission_process.json",
    ]
    redundant_central_files = ["fees.json", "scholarship.json", "exam_pattern.json"]

    for d in registry.get_all():
        dept_id = d["department_id"]
        dpath = registry.get_department_dir(dept_id)
        assert dpath and os.path.isdir(dpath), f"Missing directory for department: {dept_id}"
        assert "schools" in dpath, f"Expected school > department hierarchy for {dept_id}, got {dpath}"

        for fname in required_files:
            fpath = os.path.join(dpath, fname)
            assert os.path.exists(fpath), f"Missing {fname} in department {dept_id}"
            parsed = load_json(fpath)
            assert parsed is not None, f"Empty or malformed JSON in {fpath}"

        for central_fname in redundant_central_files:
            assert not os.path.exists(os.path.join(dpath, central_fname)), (
                f"Redundant central file {central_fname} should not be in department {dept_id}"
            )


def test_csit_full_faculty_coverage(registry):
    csit_dir = registry.get_department_dir("csit")
    assert csit_dir is not None
    faculty = load_json(os.path.join(csit_dir, "faculty.json"), default=[])
    assert len(faculty) >= 17, f"Expected at least 17 CSIT faculty members, found {len(faculty)}"
    assert os.path.exists(os.path.join(csit_dir, "placement.json")), "Expected unique placement.json in CSIT"


def test_university_files_exist(registry):
    univ_dir = os.path.join(registry.data_dir, "university")
    expected_files = [
        "university_info.json",
        "admission_information.json",
        "academic_information.json",
        "facilities.json",
        "university_notices.json",
        "fees.json",
        "scholarship.json",
        "exam_pattern.json",
        "placement_overview.json",
    ]
    for ef in expected_files:
        fpath = os.path.join(univ_dir, ef)
        assert os.path.exists(fpath), f"Missing university file: {ef}"
        data = load_json(fpath)
        assert isinstance(data, dict), f"Malformed JSON in {ef}"


def test_source_urls_preserved(registry):
    for d in registry.get_all():
        assert "website" in d and d["website"].startswith("http"), f"Invalid website in {d['department_id']}"
        assert "last_verification_date" in d, f"Missing verification date in {d['department_id']}"
