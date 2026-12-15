"""
Knowledge Base Chunker for GGV AI Helpdesk.
Ingests structured JSON files from university/ and school > department directories,
generating semantically coherent chunks with complete metadata using shared DRY helpers.
"""

import os
from typing import List, Dict, Any, Optional
from core.registry import DepartmentRegistry, find_data_dir, load_json


class DocumentChunker:
    DEFAULT_URL = "https://www.ggu.ac.in"
    DEFAULT_VERIFIED = "2026-11-01"

    def __init__(self, data_dir: Optional[str] = None):
        self.data_dir = data_dir or find_data_dir()
        self.registry = DepartmentRegistry(self.data_dir)

    @staticmethod
    def _create_chunk_id(dept_id: str, doc_type: str, sub_id: str) -> str:
        clean_sub = "".join(c if c.isalnum() else "_" for c in sub_id.lower())
        return f"{dept_id}_{doc_type}_{clean_sub}"

    def _make_chunk(
        self,
        chunk_id: str,
        text: str,
        dept_id: str,
        dept_name: str,
        school: str,
        doc_type: str,
        title: str,
        source_url: str = DEFAULT_URL,
        last_verified: str = DEFAULT_VERIFIED,
    ) -> Dict[str, Any]:
        """Builds a normalized chunk dictionary with consistent metadata."""
        return {
            "chunk_id": chunk_id,
            "text": text,
            "dept_id": dept_id,
            "dept_name": dept_name,
            "school": school,
            "doc_type": doc_type,
            "title": title,
            "source_url": source_url,
            "last_verified": last_verified,
        }

    def build_chunks(self) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []

        univ_dir = os.path.join(self.data_dir, "university")
        if os.path.exists(univ_dir):
            chunks.extend(self._chunk_university(univ_dir))

        for record in self.registry.get_all():
            dept_id = record["department_id"]
            dept_dir = self.registry.get_department_dir(dept_id)
            if dept_dir:
                chunks.extend(self._chunk_department(dept_id, dept_dir))

        return chunks

    def _chunk_university(self, univ_dir: str) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []
        univ_name = "Guru Ghasidas Vishwavidyalaya (University Wide)"

        # university_info.json
        d = load_json(os.path.join(univ_dir, "university_info.json"))
        if d:
            text = (
                f"Guru Ghasidas Vishwavidyalaya (GGV), Bilaspur is a premier Central University established in 1983 "
                f"and upgraded to a Central University in 2009 under the Central Universities Act. "
                f"Accredited NAAC A++ (CGPA 3.33). Location & Address: Situated at Koni, Bilaspur, Chhattisgarh — 495009. "
                f"Campus covers 655 acres parallel to River Arpa. "
                f"Vice-Chancellor: {d.get('vice_chancellor')}. Academic structure: {d.get('schools_count')} Schools of Studies "
                f"and {d.get('departments_count')} Departments. Official website: {d.get('official_website')}. "
                f"Helplines: Registrar: 07752-260209, Admission: 07752-260342, Exam: 07752-260000."
            )
            chunks.append(self._make_chunk(
                "univ_overview", text, "university", univ_name, "University Administration",
                "university_info", "GGV University Overview, Location, Leadership & Accreditations",
                d.get("official_website", self.DEFAULT_URL), d.get("last_verification_date", self.DEFAULT_VERIFIED)
            ))

        # admission_information.json
        d = load_json(os.path.join(univ_dir, "admission_information.json"))
        if d:
            samarth = d.get("samarth_url", "https://ggvcuet.samarth.edu.in")
            last_ver = d.get("last_verification_date", self.DEFAULT_VERIFIED)
            for ch_key, ch_data in d.get("channels", {}).items():
                text = (
                    f"GGV Admission Channel {ch_key}: {ch_data.get('description')} "
                    f"Admissions are coordinated via {ch_data.get('exam_body', 'University/NTA')}. "
                    f"Registration & Counselling portal: {ch_data.get('registration_portal', samarth)}. "
                    f"Steps: {' '.join(ch_data.get('steps', []))}"
                )
                chunks.append(self._make_chunk(
                    f"univ_admission_{ch_key.lower()}", text, "university", univ_name, "Admission Cell",
                    "admission_info", f"GGV Admission Process — {ch_key}", samarth, last_ver
                ))

        # academic_information.json
        d = load_json(os.path.join(univ_dir, "academic_information.json"))
        if d:
            eval_pat = d.get("evaluation_pattern", {})
            text = (
                f"GGV Academic Framework & Examination Pattern: Follows NEP 2020 and CBCS semester system. "
                f"Internal Assessment: {eval_pat.get('internal_assessment')} "
                f"End-Semester: {eval_pat.get('end_semester')} Grading: {eval_pat.get('grading_scale')}. "
                f"Transparency: Students can inspect evaluated answer scripts. Mandatory Attendance: {d.get('attendance_rule')}."
            )
            chunks.append(self._make_chunk(
                "univ_academic_pattern", text, "university", univ_name, "Academic Section",
                "academic_info", "GGV Academic Framework, Evaluation & Exam Grading Scale",
                self.DEFAULT_URL, d.get("last_verification_date", self.DEFAULT_VERIFIED)
            ))

        # facilities.json
        d = load_json(os.path.join(univ_dir, "facilities.json"))
        if d:
            last_ver = d.get("last_verification_date", self.DEFAULT_VERIFIED)
            for fac in d.get("campus_facilities", []):
                fname = fac.get("name", "Campus Facility")
                chunks.append(self._make_chunk(
                    f"univ_facility_{fname.lower().replace(' ', '_')[:20]}",
                    f"GGV Central Facility: {fname}. {fac.get('description')}",
                    "university", univ_name, "Campus Infrastructure",
                    "facilities", f"GGV Campus Facility — {fname}", self.DEFAULT_URL, last_ver
                ))

        # Centralized fees.json
        fees = load_json(os.path.join(univ_dir, "fees.json"))
        if fees:
            hostel = fees.get("hostel", {})
            charges = fees.get("other_charges", {})
            charge_summary = ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in charges.items())
            text = (
                f"GGV Central Fee & Hostel Structure: Boys Hostel: {hostel.get('boys', 'N/A')}. "
                f"Girls Hostel: {hostel.get('girls', 'N/A')}. {hostel.get('note', '')} "
                f"Other charges: {charge_summary}. {fees.get('note', '')}"
            )
            chunks.append(self._make_chunk(
                "univ_fees_hostel", text, "university", univ_name, "Finance & Hostel Administration",
                "fees", "GGV Central Hostel Fees & University Charges"
            ))

        # Centralized scholarship.json
        sch = load_json(os.path.join(univ_dir, "scholarship.json"))
        if sch:
            items = sch.get("scholarships", sch) if isinstance(sch, dict) else sch
            if items:
                chunks.append(self._make_chunk(
                    "univ_scholarships",
                    f"GGV Scholarships & Financial Aid: {' | '.join(items)}",
                    "university", univ_name, "Student Welfare",
                    "scholarship", "GGV Scholarships & Fee Waivers"
                ))

        # Centralized exam_pattern.json
        ep = load_json(os.path.join(univ_dir, "exam_pattern.json"))
        if ep and ep.get("exam_pattern"):
            chunks.append(self._make_chunk(
                "univ_exam_pattern",
                f"GGV Examination Pattern: {ep['exam_pattern']}",
                "university", univ_name, "Examination Section",
                "exam_pattern", "GGV Semester Exam Pattern & 10-Point CGPA"
            ))

        # Centralized placement_overview.json
        pl = load_json(os.path.join(univ_dir, "placement_overview.json"))
        if pl:
            text = (
                f"GGV Placement Overview: UG 4-Year Median: {pl.get('ug_4yr_median', 'N/A')}, "
                f"PG 2-Year Median: {pl.get('pg_2yr_median', 'N/A')}. "
                f"Students placed: {pl.get('students_placed_ug', '')}, {pl.get('students_placed_pg', '')}. "
                f"{pl.get('placement_cell', '')}"
            )
            chunks.append(self._make_chunk(
                "univ_placement_overview", text, "university", univ_name, "Placement Cell",
                "placement", "GGV University-Wide Placement Overview (NIRF 2025)"
            ))

        return chunks

    def _chunk_department(self, dept_id: str, dept_dir: str) -> List[Dict[str, Any]]:
        chunks: List[Dict[str, Any]] = []

        info = load_json(os.path.join(dept_dir, "department_info.json"), default={})
        dept_name = info.get("name", dept_id.upper())
        school_name = info.get("school", "Department")
        source_url = info.get("website", self.DEFAULT_URL)
        last_ver = info.get("last_verification_date", self.DEFAULT_VERIFIED)

        if info:
            text = (
                f"{dept_name} is an academic department in GGV under the {school_name}. "
                f"Head of Department (HoD): {info.get('head_of_department', 'N/A')}. "
                f"Dean of School: {info.get('dean', 'N/A')}. Established: {info.get('established', 'N/A')}. "
                f"Overview: {info.get('description', '')} "
                f"Contact Email: {info.get('email', '')}, Phone: {info.get('phone', '')}. Website: {source_url}."
            )
            chunks.append(self._make_chunk(
                f"{dept_id}_info", text, dept_id, dept_name, school_name,
                "department_info", f"{dept_name} — Overview & Leadership", source_url, last_ver
            ))

        # programmes.json
        for p in load_json(os.path.join(dept_dir, "programmes.json"), default=[]):
            pname = p.get("name", "Programme")
            text = (
                f"Programme in {dept_name}: {pname} ({p.get('degree', 'Degree')}). "
                f"Duration: {p.get('duration', 'N/A')}. Intake: {p.get('intake', 'N/A')}. "
                f"Eligibility: {p.get('eligibility', 'N/A')}. "
                f"Admission Procedure: {p.get('admission_procedure', 'Admission via entrance test / SAMARTH portal')}. "
                f"Fee per semester: {p.get('fee_per_semester', 'Fee as per central university norms')}."
            )
            chunks.append(self._make_chunk(
                f"{dept_id}_prog_{p.get('programme_id', pname)[:25]}", text,
                dept_id, dept_name, school_name, "programmes",
                f"{dept_name} — {pname}", source_url, last_ver
            ))

        # faculty.json (supports list or {"faculty": [...]})
        fac_raw = load_json(os.path.join(dept_dir, "faculty.json"), default=[])
        faculty_list = fac_raw.get("faculty", []) if isinstance(fac_raw, dict) else fac_raw
        for fac in faculty_list:
            fname = fac.get("name", "Faculty Member")
            specialization = fac.get("specialization") or fac.get("research_interests") or "Academic Instruction"
            subjects = fac.get("subjects_taught") or []
            subj_text = f" Subjects taught: {', '.join(subjects)}." if subjects else ""
            text = (
                f"Faculty Member in {dept_name}: {fname}. "
                f"Designation: {fac.get('designation', 'Faculty')}. Qualification: {fac.get('qualification') or 'N/A'}. "
                f"Specialization: {specialization}.{subj_text} "
                f"Email: {fac.get('email', fac.get('email_1', 'N/A'))}, Phone: {fac.get('phone') or 'N/A'}. "
                f"Notable: {fac.get('notable') or 'Official teaching faculty'}."
            )
            chunks.append(self._make_chunk(
                f"{dept_id}_fac_{fname.lower().replace(' ', '_')[:25]}", text,
                dept_id, dept_name, school_name, "faculty",
                f"{dept_name} Faculty — {fname}", fac.get("profile_url", source_url), last_ver
            ))

        # courses.json
        for cname, cdata in load_json(os.path.join(dept_dir, "courses.json"), default={}).items():
            if isinstance(cdata, dict) and cdata.get("semesters"):
                sem_texts = [f"{sname}: {', '.join(subjects)}" for sname, subjects in cdata["semesters"].items()]
                text = f"Syllabus & Curriculum for {cname} in {dept_name}. Semester-wise subjects: {' | '.join(sem_texts)}"
                chunks.append(self._make_chunk(
                    f"{dept_id}_syllabus_{cname.lower()[:20].replace(' ', '_')}", text,
                    dept_id, dept_name, school_name, "courses",
                    f"{dept_name} Syllabus — {cname}", source_url, last_ver
                ))

        # research.json
        res_data = load_json(os.path.join(dept_dir, "research.json"))
        if res_data:
            areas = res_data.get("areas") or res_data.get("thrust_areas") or []
            summary = res_data.get("summary", f"Research activities in {dept_name}.")
            text = f"Research in {dept_name}: {summary} Research thrust areas: {', '.join(areas)}."
            chunks.append(self._make_chunk(
                f"{dept_id}_research", text, dept_id, dept_name, school_name,
                "research", f"{dept_name} — Research & Publications", source_url, last_ver
            ))

        # placement.json (only present when department has unique placement data, e.g., CSIT)
        pl_data = load_json(os.path.join(dept_dir, "placement.json"))
        if pl_data and (pl_data.get("placement_rate") or pl_data.get("top_recruiters")):
            recruiters = ", ".join(pl_data.get("top_recruiters", []))
            text = (
                f"Placements in {dept_name}: Placement rate {pl_data.get('placement_rate', 'N/A')}. "
                f"Top recruiters: {recruiters}. {pl_data.get('note', '')}"
            )
            chunks.append(self._make_chunk(
                f"{dept_id}_placement", text, dept_id, dept_name, school_name,
                "placement", f"{dept_name} — Placements & Recruiters", source_url, last_ver
            ))

        return chunks
