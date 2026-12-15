"""
Multilingual Processing, NLTK Lemmatization & Query Normalization for GGV AI Helpdesk.
Supports English, Hindi (Devanagari), and Hinglish (Latin script) with safe
offline fallback when NLTK corpora are unavailable.
"""

import re
from typing import Dict, List, Optional, Set

DEVANAGARI_REGEX = re.compile(r'[\u0900-\u097F]')

HINGLISH_INDICATORS = {
    "kaun", "kya", "kahan", "kaha", "kab", "kaise", "kitna", "kitni", "kitne",
    "hai", "hain", "tha", "thi", "karo", "batao", "bataiye", "bata",
    "mujhe", "mera", "meri", "hum", "hume", "vibhag", "pravesh", "shulk", "adhyaksh",
    "kariye", "samjhao", "chahiye", "hoga", "hogi", "bhi", "liye", "kisko", "kis",
    "kon", "kiska", "unka", "unki", "padhai", "dakhila", "chhatravas", "pariksha", "naukri",
    "iska", "iski", "iske", "kitne", "saal", "paisa", "paise", "kharch", "kharcha"
}

# Domain-specific canonical lemmatization overrides (covers acronyms & irregular plurals)
DOMAIN_LEMMA_MAP: Dict[str, str] = {
    "fees": "fee",
    "courses": "course",
    "programmes": "programme",
    "programs": "programme",
    "program": "programme",
    "departments": "department",
    "dept": "department",
    "depts": "department",
    "faculties": "faculty",
    "professors": "professor",
    "teachers": "teacher",
    "subjects": "subject",
    "syllabi": "syllabus",
    "semesters": "semester",
    "sem": "semester",
    "seats": "seat",
    "admissions": "admission",
    "scholarships": "scholarship",
    "hostels": "hostel",
    "exams": "exam",
    "examinations": "exam",
    "examination": "exam",
    "placements": "placement",
    "recruiters": "recruiter",
    "facilities": "facility",
    "libraries": "library",
    "labs": "lab",
    "laboratories": "lab",
    "eligibility": "eligible",
    "studying": "study",
    "studied": "study",
    "applying": "apply",
    "applied": "apply",
    "located": "locate",
    "location": "locate",
}

# Protected tokens that should not be altered by WordNet lemmatizer
PROTECTED_TOKENS: Set[str] = {
    "csit", "ggv", "ggu", "bca", "mca", "bsc", "msc", "phd", "btech", "mtech",
    "bba", "mba", "bcom", "mcom", "llb", "llm", "bed", "med", "bped", "mped",
    "bpharm", "mpharm", "dpharm", "cuet", "vret", "josaa", "csab", "samarth",
    "naac", "aicte", "ugc", "net", "gate", "jrf", "srf", "hod", "ece", "cse",
    "ipe", "nirf", "atkt", "cgpa", "nep", "cbcs", "vc", "ug", "pg"
}

# Lazy-loaded NLTK components
_LEMMATIZER = None
_NLTK_READY: Optional[bool] = None
_STOPWORDS: Set[str] = {
    "the", "is", "are", "was", "were", "a", "an", "of", "in", "on", "at",
    "to", "for", "and", "or", "with", "by", "from", "what", "which", "who",
    "how", "tell", "me", "about", "please", "give", "can", "you", "do", "does"
}


def _init_nltk() -> bool:
    """Initializes NLTK WordNetLemmatizer safely, returning False if corpora are missing."""
    global _LEMMATIZER, _NLTK_READY, _STOPWORDS
    if _NLTK_READY is not None:
        return _NLTK_READY
    try:
        from nltk.stem import WordNetLemmatizer
        lemmatizer = WordNetLemmatizer()
        # Probe wordnet corpus availability without downloading at runtime
        lemmatizer.lemmatize("courses", pos="n")
        _LEMMATIZER = lemmatizer
        try:
            from nltk.corpus import stopwords
            _STOPWORDS = set(stopwords.words("english"))
        except LookupError:
            pass
        _NLTK_READY = True
    except Exception:
        _LEMMATIZER = None
        _NLTK_READY = False
    return _NLTK_READY


def tokenize_text(text: str) -> List[str]:
    """Tokenizes text using NLTK word_tokenize when available, else regex fallback."""
    if not text:
        return []
    try:
        from nltk.tokenize import word_tokenize
        tokens = word_tokenize(text.lower())
        return [t for t in tokens if re.search(r'[a-z0-9\u0900-\u097F]', t)]
    except Exception:
        return re.findall(r'[a-z0-9]+|[\u0900-\u097F]+', text.lower())


def lemmatize_token(token: str) -> str:
    """Lemmatizes a single token using domain overrides and NLTK WordNetLemmatizer."""
    low = token.lower().strip()
    if not low or low in PROTECTED_TOKENS or DEVANAGARI_REGEX.search(low):
        return low
    if low in DOMAIN_LEMMA_MAP:
        return DOMAIN_LEMMA_MAP[low]

    if _init_nltk() and _LEMMATIZER is not None:
        lemma = _LEMMATIZER.lemmatize(low, pos="n")
        if lemma == low:
            lemma = _LEMMATIZER.lemmatize(low, pos="v")
        return DOMAIN_LEMMA_MAP.get(lemma, lemma)

    # Lightweight deterministic fallback when WordNet corpus is not installed
    if len(low) > 4 and low.endswith("ies"):
        return low[:-3] + "y"
    if len(low) > 3 and low.endswith("s") and not low.endswith("ss"):
        return low[:-1]
    return low


def lemmatize_text(text: str, drop_stopwords: bool = False) -> str:
    """Returns space-joined lemmatized tokens for indexing and retrieval."""
    tokens = tokenize_text(text)
    lemmas = []
    for tok in tokens:
        if drop_stopwords and tok in _STOPWORDS:
            continue
        lemmas.append(lemmatize_token(tok))
    return " ".join(lemmas)


# Cross-lingual semantic synonyms mapping to canonical retrieval keys
SEMANTIC_SYNONYMS = {
    # Leadership / HoD / Administration
    "विभागाध्यक्ष": "head of department hod dean leadership",
    "अध्यक्ष": "head of department hod dean",
    "कुलपति": "vice chancellor alok kumar chakrawal",
    "कुलसचिव": "registrar shailendra kumar",
    "vibhagadhyaksh": "head of department hod dean",
    "adhyaksh": "head of department hod",
    "hod": "head of department hod",
    "vc": "vice chancellor alok kumar chakrawal leadership",
    "vice chancellor": "vice chancellor alok kumar chakrawal leadership",
    "vice-chancellor": "vice chancellor alok kumar chakrawal leadership",
    "chancellor": "vice chancellor alok kumar chakrawal",
    "registrar": "registrar shailendra kumar abhay nath tiwari",
    "dean": "dean school of studies",
    "head": "head of department hod",
    "bca": "bca bachelor of computer applications csit",
    "mca": "mca master of computer applications csit",

    # Fees & Costs
    "फीस": "fee structure per semester cost total approx fee",
    "शुल्क": "fee structure per semester cost",
    "shulk": "fee structure per semester cost",
    "fee": "fee structure per semester cost total approx fee",
    "fees": "fee structure per semester cost total approx fee",
    "cost": "fee structure per semester cost total approx fee",
    "kharcha": "fee structure per semester cost",
    "kharch": "fee structure per semester cost",
    "paisa": "fee structure per semester cost",

    # Courses, Duration & Syllabus
    "course": "programme degree duration intake semester syllabus",
    "courses": "programme degree duration intake semester syllabus",
    "syllabus": "syllabus curriculum semester subject",
    "subject": "syllabus curriculum semester subject",
    "duration": "duration years semester",
    "kitne saal": "duration years semester",
    "seat": "intake seat",
    "seats": "intake seat",

    # Admission & Eligibility
    "प्रवेश": "admission process eligible cuet samarth portal",
    "दाखिला": "admission process eligible cuet samarth portal",
    "पात्रता": "eligible criteria minimum marks",
    "pravesh": "admission process eligible cuet samarth portal",
    "dakhila": "admission process eligible cuet samarth portal",
    "eligibility": "eligible criteria minimum marks",
    "eligible": "eligible criteria minimum marks",
    "admission": "admission process apply entrance test cuet vret",

    # Hostel
    "छात्रावास": "hostel accommodation boys girls mess rooms",
    "chhatravas": "hostel accommodation boys girls mess rooms",
    "hostel": "hostel accommodation boys girls mess rooms",

    # Placement
    "प्लेसमेंट": "placement package salary recruiter median lpa nirf",
    "नौकरी": "placement package salary recruiter companies",
    "naukri": "placement package salary recruiter companies",
    "placement": "placement package salary recruiter companies nirf",

    # Scholarship
    "छात्रवृत्ति": "scholarship financial aid fee waiver nsp samarth",
    "chhatravritti": "scholarship financial aid fee waiver nsp samarth",
    "scholarship": "scholarship financial aid fee waiver nsp samarth",

    # Exam & Grades
    "परीक्षा": "exam pattern internal assessment class test mid semester cgpa",
    "pariksha": "exam pattern internal assessment class test mid semester cgpa",
    "exam": "exam pattern internal assessment class test mid semester cgpa",

    # Library & Facilities
    "पुस्तकालय": "library central nalanda library books reading room inflibnet",
    "pustakalaya": "library central nalanda library books reading room inflibnet",
    "library": "library central nalanda library books reading room inflibnet",
    "सुविधाएं": "campus facility labs wi-fi auditorium sports complex",
    "suvidhaen": "campus facility labs wi-fi auditorium sports complex",
    "facilities": "campus facility labs wi-fi auditorium sports complex",

    # Location & University Overview
    "स्थान": "locate address koni bilaspur chhattisgarh map river arpa",
    "kahan": "locate address koni bilaspur chhattisgarh",
    "kaha": "locate address koni bilaspur chhattisgarh",
    "pata": "locate address koni bilaspur chhattisgarh",
    "location": "locate address koni bilaspur chhattisgarh",
    "located": "locate address koni bilaspur chhattisgarh campus size",
    "where": "locate address situated koni bilaspur",
    "what is ggv": "guru ghasidas vishwavidyalaya overview established central university naac a++ koni bilaspur",
    "about ggv": "guru ghasidas vishwavidyalaya overview established central university naac a++ koni bilaspur",
    "ggv": "guru ghasidas vishwavidyalaya central university bilaspur"
}


def detect_language(text: str) -> str:
    """
    Detects if the query is in English ('en'), Hindi Devanagari ('hi'),
    or Hinglish Latin transliteration ('hinglish').
    """
    if not text:
        return "en"

    if DEVANAGARI_REGEX.search(text):
        return "hi"

    clean_tokens = set(re.findall(r'\b[a-z]{2,}\b', text.lower()))
    if clean_tokens & HINGLISH_INDICATORS:
        return "hinglish"

    return "en"


def expand_query_multilingual(query: str, detected_lang: str) -> str:
    """
    Expands a query with canonical English keywords and lemmatized tokens
    so the retriever matches inflected, Hindi, and Hinglish queries accurately.
    """
    expanded_parts = [query]
    lemmatized = lemmatize_text(query)
    if lemmatized and lemmatized != query.lower():
        expanded_parts.append(lemmatized)

    low_query = query.lower()
    lemma_tokens = set(lemmatized.split())

    for term, expansion in SEMANTIC_SYNONYMS.items():
        if DEVANAGARI_REGEX.search(term) or " " in term or "-" in term:
            matched = term in low_query or term in query
        else:
            matched = (
                term in lemma_tokens
                or bool(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", low_query))
            )
        if matched:
            expanded_parts.append(expansion)

    return " ".join(expanded_parts)
