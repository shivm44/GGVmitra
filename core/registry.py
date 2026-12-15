"""
Department & School Registry Manager for Guru Ghasidas Vishwavidyalaya.
Loads official metadata for all 11 Schools of Studies, 33 academic departments,
and their programmes, providing shared JSON-loading and entity resolution helpers.
"""

import os
import json
import re
from typing import Any, Dict, List, Optional, Tuple


def load_json(path: str, default: Any = None) -> Any:
    """Safely loads a JSON file with UTF-8 encoding, returning `default` if missing."""
    if not path or not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _normalize_text(text: str) -> str:
    return re.sub(r"[^\w\s]", " ", text.lower()).strip()


def find_data_dir() -> str:
    """Finds the authoritative data directory across repository layouts."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates = [
        os.path.join(root, "data"),
        os.path.join(os.getcwd(), "data"),
    ]
    for c in candidates:
        if os.path.isdir(c) and (
            os.path.exists(os.path.join(c, "departments", "department_registry.json"))
            or os.path.exists(os.path.join(c, "schools", "schools_registry.json"))
        ):
            return c
    return candidates[0]


class DepartmentRegistry:
    def __init__(self, data_dir: Optional[str] = None):
        self.data_dir = data_dir or find_data_dir()
        self.registry_file = os.path.join(self.data_dir, "departments", "department_registry.json")
        self.schools_registry_file = os.path.join(self.data_dir, "schools", "schools_registry.json")
        self.departments: Dict[str, dict] = {}
        self.alias_map: Dict[str, str] = {}
        self.schools: Dict[str, List[str]] = {}
        self.programmes_by_dept: Dict[str, List[dict]] = {}
        self.programme_aliases_by_dept: Dict[str, Dict[str, dict]] = {}
        self.global_programme_aliases: Dict[str, List[Tuple[str, dict]]] = {}
        self._load()

    def _load(self):
        dept_list = load_json(self.registry_file, default=[])
        for d in dept_list:
            dept_id = d["department_id"]
            self.departments[dept_id] = d

            self.alias_map[dept_id.lower()] = dept_id
            self.alias_map[dept_id.replace("_", "").lower()] = dept_id

            clean_name = re.sub(r"[^\w\s]", "", d["name"].lower())
            self.alias_map[clean_name] = dept_id
            short_name = clean_name.replace("department of", "").strip()
            self.alias_map[short_name] = dept_id

            for alias in d.get("aliases", []):
                clean_alias = re.sub(r"[^\w\s]", "", alias.lower()).strip()
                self.alias_map[clean_alias] = dept_id
                self.alias_map[clean_alias.replace(" ", "")] = dept_id

            school = d.get("school", "Other")
            self.schools.setdefault(school, []).append(dept_id)

            self._index_department_programmes(dept_id)

    def _index_department_programmes(self, dept_id: str):
        dept_dir = self.get_department_dir(dept_id)
        if not dept_dir:
            return
        progs = load_json(os.path.join(dept_dir, "programmes.json"), default=[])
        self.programmes_by_dept[dept_id] = progs
        dept_aliases: Dict[str, dict] = {}

        for p in progs:
            pname = p.get("name", "")
            if not pname:
                continue
            candidates = {
                _normalize_text(pname),
                _normalize_text(re.sub(r"\(.*?\)", "", pname)),
                _normalize_text(pname.replace(".", "")),
                _normalize_text(re.sub(r"\(.*?\)", "", pname.replace(".", ""))),
            }
            # Add short degree-prefix alias (e.g., "bca" from "BCA (Bachelor of Computer Applications)")
            short_head = pname.split("(")[0].strip()
            if short_head:
                candidates.add(_normalize_text(short_head))
                candidates.add(_normalize_text(short_head.replace(".", "")))

            for alias in candidates:
                alias = re.sub(r"\s+", " ", alias).strip()
                if len(alias) < 2:
                    continue
                dept_aliases[alias] = p
                self.global_programme_aliases.setdefault(alias, []).append((dept_id, p))

        self.programme_aliases_by_dept[dept_id] = dept_aliases

    def get_all(self) -> List[dict]:
        return list(self.departments.values())

    def get_by_id(self, dept_id: str) -> Optional[dict]:
        return self.departments.get(dept_id.lower())

    def get_department_dir(self, dept_id: str) -> Optional[str]:
        """Resolves the directory path for a department (supporting school > dept hierarchy)."""
        record = self.get_by_id(dept_id)
        if not record:
            return None
        rel_path = record.get("directory_path", "")
        if rel_path.startswith("data/"):
            rel_path = rel_path[len("data/"):]
        if rel_path:
            candidate = os.path.join(self.data_dir, *rel_path.split("/"))
            if os.path.isdir(candidate):
                return candidate
        legacy = os.path.join(self.data_dir, "departments", dept_id)
        return legacy if os.path.isdir(legacy) else None

    def get_schools(self) -> List[dict]:
        """Returns the list of school metadata records from schools_registry.json."""
        return load_json(self.schools_registry_file, default=[])

    def resolve(self, query: str) -> Optional[Tuple[str, dict]]:
        """
        Attempts to resolve an explicit department mention in query string.
        Returns (dept_id, dept_record) or None if general/ambiguous.
        """
        if not query:
            return None

        clean = " " + re.sub(r"[^\w\s]", " ", query.lower()) + " "
        sorted_aliases = sorted(self.alias_map.keys(), key=lambda x: len(x), reverse=True)

        for alias in sorted_aliases:
            if len(alias) < 2:
                continue
            pattern = r"(?<!\w)" + re.escape(alias) + r"(?!\w)"
            if re.search(pattern, clean):
                dept_id = self.alias_map[alias]
                return dept_id, self.departments[dept_id]

        return None

    def resolve_programme(self, query: str, dept_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Resolves a specific programme/course mentioned in `query`.
        If `dept_id` is provided, searches within that department first.
        Otherwise resolves unambiguous programme names across the university.
        Returns {"dept_id": str, "programme": dict} or None.
        """
        if not query:
            return None

        clean = " " + re.sub(r"\s+", " ", _normalize_text(query)) + " "
        clean_nodots = " " + re.sub(r"\s+", " ", _normalize_text(query.replace(".", ""))) + " "

        def _match_in_map(alias_dict: Dict[str, Any]) -> Optional[Tuple[str, Any]]:
            for alias in sorted(alias_dict.keys(), key=len, reverse=True):
                if len(alias) < 2:
                    continue
                pattern = r"(?<!\w)" + re.escape(alias) + r"(?!\w)"
                if re.search(pattern, clean) or re.search(pattern, clean_nodots):
                    return alias, alias_dict[alias]
            return None

        if dept_id and dept_id in self.programme_aliases_by_dept:
            hit = _match_in_map(self.programme_aliases_by_dept[dept_id])
            if hit:
                return {"dept_id": dept_id, "programme": hit[1]}

        # Global unambiguous match (only when alias maps to a single department)
        unambiguous = {
            alias: matches[0]
            for alias, matches in self.global_programme_aliases.items()
            if len({m[0] for m in matches}) == 1
        }
        hit = _match_in_map(unambiguous)
        if hit:
            matched_dept_id, prog = hit[1]
            return {"dept_id": matched_dept_id, "programme": prog}

        return None

    def get_departments_by_school(self, school_name: str) -> List[dict]:
        matching = []
        for school, ids in self.schools.items():
            if school_name.lower() in school.lower():
                matching.extend([self.departments[i] for i in ids])
        return matching
