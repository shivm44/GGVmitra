"""
User Feedback & Response Reporting Subsystem for GGV AI Helpdesk.
Allows users to report incorrect, inappropriate, or hallucinated responses.
"""

import os
import json
import uuid
import threading
from datetime import datetime
from typing import Dict, Any, List, Optional
from core.registry import find_data_dir

_report_lock = threading.Lock()


class FeedbackReportManager:
    def __init__(self, data_dir: Optional[str] = None):
        self.data_dir = data_dir or find_data_dir()
        self.reports_dir = os.path.join(self.data_dir, "reports")
        os.makedirs(self.reports_dir, exist_ok=True)
        self.reports_file = os.path.join(self.reports_dir, "feedback_reports.json")
        self._ensure_file()

    def _ensure_file(self):
        if not os.path.exists(self.reports_file):
            with _report_lock:
                with open(self.reports_file, "w", encoding="utf-8") as f:
                    json.dump([], f, indent=2)

    def submit_report(
        self,
        category: str,
        response_text: str,
        user_query: Optional[str] = None,
        explanation: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Stores a verified feedback report safely.
        """
        valid_categories = {
            "incorrect_university_info",
            "fabricated_or_hallucinated",
            "incorrect_faculty_or_course",
            "inappropriate_or_abusive",
            "broken_citation",
            "other"
        }
        chosen_cat = category if category in valid_categories else "other"

        report_entry = {
            "report_id": f"rep_{uuid.uuid4().hex[:10]}",
            "timestamp": datetime.now().isoformat(),
            "category": chosen_cat,
            "user_query": user_query or "",
            "response_snippet": response_text[:500] if response_text else "",
            "explanation": explanation or "",
            "session_id": session_id or "anonymous"
        }

        with _report_lock:
            reports = []
            if os.path.exists(self.reports_file):
                try:
                    with open(self.reports_file, "r", encoding="utf-8") as f:
                        reports = json.load(f)
                except Exception:
                    reports = []

            reports.append(report_entry)

            with open(self.reports_file, "w", encoding="utf-8") as f:
                json.dump(reports, f, indent=2, ensure_ascii=False)

        return {
            "status": "success",
            "report_id": report_entry["report_id"],
            "message": "Thank you. Your feedback report has been recorded for review by the project administrator."
        }

    def get_reports(self) -> List[Dict[str, Any]]:
        with _report_lock:
            if not os.path.exists(self.reports_file):
                return []
            try:
                with open(self.reports_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []
