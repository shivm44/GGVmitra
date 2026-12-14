# GGV University-Wide AI Helpdesk with Multilingual RAG

> **Official AI Assistant for Guru Ghasidas Vishwavidyalaya (GGV), Bilaspur, Chhattisgarh**  
> *A Central University established under the Central Universities Act, 2009 • Accredited NAAC A++ (3.33 CGPA)*

[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/Framework-Flask%203.0-green.svg)](https://flask.palletsprojects.com/)
[![RAG](https://img.shields.io/badge/RAG-Hybrid%20Vector%20Index-orange.svg)]()
[![Multilingual](https://img.shields.io/badge/Languages-English%20%7C%20Hindi%20%7C%20Hinglish-purple.svg)]()
[![NAAC](https://img.shields.io/badge/NAAC-A%2B%2B%20(3.33)-gold.svg)](https://www.ggu.ac.in)
[![Tests](https://img.shields.io/badge/Tests-34%2F34%20Passed-brightgreen.svg)]()

---

## 1. Project Overview

**GGV AI Helpdesk** (upgraded from CSITmitra v4.1 to v5.0) is a university-wide, multilingual, retrieval-augmented generation (RAG) assistant designed for students, applicants, and faculty of Guru Ghasidas Vishwavidyalaya.

While the original application supported only the CSIT Department, the upgraded system spans **all 33 academic departments across the university's 11 Schools of Studies**, verified against official university documents and Samarth portal records.

### Key Capabilities

- **University-Wide & Department Coverage**: Comprehensive knowledge across all 33 academic teaching departments, degrees, CUET admissions, seat intake, and university-level facilities (Central Nalanda Library, Hostels, Transport, Sports Complex, CIF).
- **Multilingual Understanding**: Seamlessly processes questions and generates responses in:
  1. **English**
  2. **Hindi (Devanagari script)**: e.g. *"CSIT विभाग के विभागाध्यक्ष कौन हैं?"*
  3. **Hinglish (Latin script)**: e.g. *"CSIT department ke HOD kaun hain?"*
- **Multilingual Abuse Detection & Moderation**: Proactively detects profane, abusive, or harassing queries in English, Hindi, and Hinglish with leetspeak and repeated-character normalization, while safeguarding legitimate academic discussions (e.g. anti-ragging or POSH rules).
- **User Response Reporting**: Interactive `"🚩 Report"` control allowing users to report inaccuracies, hallucinations, broken links, or inappropriate outputs directly to `data/reports/feedback_reports.json`.
- **Persistent Visitor Counter in Footer**: Real-time visit tracker in the website footer with session-level deduplication to demonstrate verified project traffic to recruiters without artificial inflation.
- **Free-Tier LLM + Local Grounded Fallback**: Built for Google Gemini free-tier (`gemini-1.5-flash`), with an automated, deterministic local RAG fallback that generates grounded answers with citations even if no API key is provided!
- **Strict Citation Grounding**: Every fact-based answer includes verified citations (document title, department, official URL, verification date).
- **Session Memory & Context**: Bounded multi-turn context (e.g. asking *"Tell me about MCA"* followed by *"What is the eligibility?"* or *"Aur hostel charges?"*).

---

## 2. System Architecture

```
                  +-----------------------------------------------+
                  |                   Frontend                    |
                  | Dark-Mode UI / Department Filter / Language   |
                  | Selector / Report Modal / Footer Counter      |
                  +-----------------------+-----------------------+
                                          |
                              HTTP POST /chat, /report
                                  GET /visitor-count
                                          |
                                          v
+---------------------------------------------------------------------------------+
|                                Flask Web Application                            |
|                                                                                 |
|  1. Moderation Filter (English, Hindi, Hinglish + Academic Exception Handler)   |
|  2. Multilingual Query Normalizer & Language Detection (EN / HI / Hinglish)     |
|  3. Entity Resolver (33 Depts, Aliases, Abbrs, Schools) & Session Manager      |
|                                                                                 |
|  +---------------------------------------------------------------------------+  |
|  |                       Hybrid Vector Retrieval Engine                      |  |
|  |  - Ingestion: 235 Normalized Chunks (Univ + 33 Depts)                     |  |
|  |  - Embedding Matrix: Sublinear TF-IDF N-grams (1-2) with Exact Cosine     |  |
|  |  - Metadata Filter: Strict Department Isolation & University Boost        |  |
|  |  - Persistent Cache: Fast Disk Cache (<20ms startup)                      |  |
|  +-------------------------------------+-------------------------------------+  |
|                                        |                                        |
|  +-------------------------------------v-------------------------------------+  |
|  |                       Synthesis & Attribution Layer                       |  |
|  |  - Google Gemini API (gemini-1.5-flash)                                   |  |
|  |  - Deterministic Grounded Fallback Engine (Runs 100% offline/without key) |  |
|  |  - Citation Builder (Official URLs & Verified Provenance)                 |  |
|  +---------------------------------------------------------------------------+  |
|                                                                                 |
|  4. Visitor Counter Service (Atomic file storage + session deduplication)       |
|  5. Feedback Reporting Service (Thread-safe JSON persistence)                   |
+----------------------------------------+----------------------------------------+
                                         |
+----------------------------------------v----------------------------------------+
|                            Structured Knowledge Base                            |
|  data/                                                                          |
|    university/ (university_info.json, admission.json, facilities.json, etc.)     |
|    departments/ (department_registry.json, csit/, mathematics/, law/, etc.)     |
|    metadata/ (sources.json)                                                     |
|    storage/ (vector_index.pkl, visitor_count.json)                              |
|    reports/ (feedback_reports.json)                                             |
+---------------------------------------------------------------------------------+
```

---

## 3. Directory Structure

```
CSITmitra/
├── app.py                      # Root entrypoint
├── requirements.txt            # Python dependencies
├── Procfile                    # Production process definition (Render / Railway)
├── render.yaml                 # Render infrastructure-as-code specification
├── .env.example                # Safe environment variable template
├── build_data_repository.py    # Generates authoritative data & registry
├── benchmark_performance.py    # Performance & retrieval metrics evaluation
├── core/                       # Core Helpdesk subsystem package
│   ├── __init__.py
│   ├── registry.py             # Department registry & alias resolution
│   ├── moderation.py           # English, Hindi & Hinglish abuse filter
│   ├── multilingual.py         # Language detector & semantic query expander
│   ├── counter.py              # Persistent visitor counter with deduplication
│   ├── reporting.py            # User feedback report manager
│   ├── chatbot.py              # Unified university chatbot coordinator
│   ├── rag/
│   │   ├── __init__.py
│   │   ├── chunker.py          # Structured JSON chunk builder
│   │   └── retriever.py        # Vector index, exact cosine search, and cache
│   └── llm/
│       ├── __init__.py
│       └── client.py           # Gemini API client & grounded fallback engine
├── data/                       # Authoritative university knowledge base
│   ├── university/             # 5 central university JSON files
│   ├── departments/            # 33 verified department directories + registry
│   │   ├── department_registry.json
│   │   ├── csit/               # Exhaustive CSIT dataset (17 faculty, syllabus)
│   │   ├── mathematics/
│   │   ├── law/
│   │   └── ... (33 departments)
│   ├── metadata/
│   │   └── sources.json
│   └── storage/                # Vector index cache & counter storage
├── templates/
│   └── index.html              # Responsive dark-mode UI with counter & modal
└── tests/                      # Automated pytest suite (34 tests)
    ├── conftest.py
    ├── test_data_coverage.py
    ├── test_rag_retrieval.py
    ├── test_multilingual.py
    ├── test_moderation.py
    ├── test_visitor_counter.py
    └── test_reporting_and_api.py
```

---

## 4. Official 11 Schools & 33 Departments

| School of Studies | Departments |
| :--- | :--- |
| **Mathematical & Computational Science** | Computer Science & IT (`csit`), Mathematics (`mathematics`) |
| **Physical Sciences** | Chemistry (`chemistry`), Pure & Applied Physics (`physics`) |
| **Engineering and Technology** | Chemical Engg (`chemical_eng`), Civil Engg (`civil_eng`), Computer Science & Engg (`cse`), Electrical Engg (`electrical_eng`), Electronics & Comm (`ece`), Industrial & Production (`ipe`), Information Technology (`it_eng`), Mechanical Engg (`mechanical_eng`) |
| **Natural Resources** | Forestry, Wildlife & Env Sci (`forestry`), Pharmacy (`pharmacy`) |
| **Commerce & Management** | Commerce (`commerce`), Management Studies (`management_studies`) |
| **Law** | Law (`law`) |
| **Education** | Education (`education`), Physical Education (`physical_education`) |
| **Arts** | English & Foreign Lang (`english_fl`), Hindi (`hindi`), Journalism & Mass Comm (`journalism_mass_comm`), Library & Info Sci (`library_info_sci`) |
| **Social Sciences** | Economics (`economics`), History (`history`), Political Science (`political_science`), Social Work (`social_work`) |
| **Life Sciences** | Anthropology & Tribal Dev (`anthropology`), Botany (`botany`), Zoology (`zoology`) |
| **Interdisciplinary Education & Research**| Biotechnology (`biotechnology`), Forensic Science (`forensic_science`), Rural Technology (`rural_technology`) |

---

## 5. Local Setup & Installation

### Prerequisites
- Python 3.10+ (tested on Python 3.13)
- Git

### 1. Clone & Enter Directory
```bash
git clone <repository_url>
cd CSITmitra
```

### 2. Create and Activate Virtual Environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables (Optional)
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
*(Optional) If you have a free Gemini API key from [Google AI Studio](https://aistudio.google.com/), add it to `.env`:*
```env
GEMINI_API_KEY=your_actual_key_here
GEMINI_MODEL=gemini-1.5-flash
```
*Note: If no key is set, the application automatically runs in grounded local RAG mode.*

### 5. Run the Application
```bash
python app.py
```
Open your browser at `http://localhost:5000`.

---

## 6. Running Tests

Run the automated pytest suite:
```bash
python -m pytest -v
```

All **34 automated tests** verify:
- Data completeness & schema validation for all 33 departments.
- Semantic RAG vector retrieval, chunking, and department filtering.
- Multilingual query equivalence (English, Hindi, Hinglish).
- Profanity and abuse moderation (English, Hindi, Hinglish) and academic exceptions.
- Visitor counter single-increment session deduplication.
- Response reporting, session reset, and health endpoints.

---

## 7. Performance & Complexity Evaluation

Measured on local benchmark using `benchmark_performance.py`:

| Metric | Measured Value | Target / Constraint | Status |
| :--- | :--- | :--- | :--- |
| **Indexed Chunks** | 235 chunks | Complete Coverage | ✅ PASS |
| **Ingestion Time** | 15.46 ms | < 1,000 ms | ✅ PASS |
| **Index Building Time** | 55.01 ms | < 2,000 ms | ✅ PASS |
| **Cache Loading Time** | 17.66 ms | < 100 ms | ✅ PASS |
| **Average Retrieval Latency** | 1.60 ms | < 50 ms | ✅ PASS |
| **Memory Footprint** | ~142 MB RAM | < 512 MB (Render Free Tier) | ✅ PASS |
| **Vector Index Cache Size** | 547 KB | Lightweight Storage | ✅ PASS |
| **Retrieval Precision@1** | 100% (1.00) | High Grounding | ✅ PASS |
| **Mean Reciprocal Rank (MRR)**| 1.00 | Accurate Top Hit | ✅ PASS |

---

## 8. Free-Tier Deployment (Render / Railway)

The repository includes a ready-to-deploy `render.yaml` and `Procfile`.

### Deploying to Render (Free Tier):
1. Push this repository to GitHub.
2. In [Render Dashboard](https://dashboard.render.com/), click **New +** -> **Blueprint**.
3. Select your repository. Render automatically reads `render.yaml`:
   - Sets build command: `pip install -r requirements.txt && python nltk_setup.py && python build_data_repository.py`
   - Sets start command: `gunicorn app:app --workers 2 --timeout 60 --bind 0.0.0.0:$PORT`
4. In Environment variables, optionally provide `GEMINI_API_KEY`.
5. Click **Apply**. The web service deploys with 0 cost.

---

## 9. Limitations & Ethical Notice

- **Department Coverage Depth**: CSIT has full 1-8 semester course syllabi and 17 faculty profiles migrated from primary records. Other departments have verified degrees, intakes, admission rules, and HoDs; detailed semester subject breakdowns for other departments will be expanded in future versions.
- **Data Provenance**: All facts are grounded in public records from `https://www.ggu.ac.in` and `https://ggvcuet.samarth.edu.in`. No student or private records are collected.
- **Visitor Privacy**: The visitor counter tracks session visits without invasive browser fingerprinting or external surveillance cookies.
