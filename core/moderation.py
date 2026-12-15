"""
Multilingual Moderation & Abuse Detection System for GGV AI Helpdesk.
Supports English, Hindi (Devanagari), and Hinglish (Latin transliteration).
"""

import re
from typing import Tuple, Dict, Any, Optional

# Academic and safety exception phrases to prevent false positives
ACADEMIC_EXCEPTIONS = [
    "anti ragging", "anti-ragging", "ragging policy", "harassment policy",
    "disciplinary rule", "disciplinary action", "punishment for abuse",
    "prevention of sexual harassment", "posh committee", "women cell",
    "complaint against", "how to report abuse", "rules against",
    "university policy on abuse", "grievance redressal"
]

# Leetspeak / symbol replacement mapping
LEET_REPLACEMENTS = {
    '@': 'a', '4': 'a', '1': 'i', '!': 'i', '3': 'e',
    '0': 'o', '$': 's', '5': 's', '7': 't', '+': 't'
}

# English Profanity & Slurs
ENGLISH_SEVERE = [
    "cunt", "motherfucker", "whore", "slut", "kill yourself", "die in a fire",
    "faggot", "nigger", "bastard"
]
ENGLISH_MILD = [
    "fuck", "fucking", "fucked", "fuk", "shit", "bullshit", "asshole",
    "dick", "bitch", "piss off", "damn", "moron", "idiot", "stfu", "shut up"
]

# Hindi in Devanagari Script
HINDI_SEVERE = [
    "मादरचोद", "मादरचोद", "भोसड़ीके", "भोसड़ीके", "रंडी", "बहनचोद", "गांडू", "लौड़ा", "लौड़े", "चूतिया"
]
HINDI_MILD = [
    "हरामी", "कुत्ता", "कमीना", "साला", "बकवास", "गधा", "बेवकूफ", "पागल", "सूअर"
]

# Hinglish (Romanized Hindi)
HINGLISH_SEVERE = [
    "mc", "bc", "bhenchod", "benchod", "bhen chod", "madarchod", "madar chod",
    "bhosdike", "bhosadike", "bsdk", "gandu", "gaandu", "chutiya", "chootiya",
    "randi", "lauda", "lawda", "lodu", "teri maa ki", "teri behen ki"
]
HINGLISH_MILD = [
    "harami", "haraami", "kutta", "kutti", "kameena", "kamina", "saala", "sala",
    "suar", "gadha", "ullu", "bakwaas", "bewakoof", "chup kar", "shutup"
]


class ModerationSystem:
    def __init__(self):
        self._compile_patterns()

    def _normalize(self, text: str) -> str:
        s = text.lower()
        # Apply leetspeak replacement
        for char, repl in LEET_REPLACEMENTS.items():
            s = s.replace(char, repl)
        # Collapse excessive repeated characters to single character (e.g. 'fuuuuuck' -> 'fuck')
        s_single = re.sub(r'(.)\1+', r'\1', s)
        # Also clean punctuation except spaces
        s = re.sub(r'[\.,;:\-_/\\]', ' ', s)
        s_single = re.sub(r'[\.,;:\-_/\\]', ' ', s_single)
        return ' '.join(s.split()) + ' ' + ' '.join(s_single.split())

    def _compile_patterns(self):
        # Severe patterns
        all_severe = ENGLISH_SEVERE + HINGLISH_SEVERE
        self.severe_en_regex = re.compile(r'\b(' + '|'.join(map(re.escape, all_severe)) + r')\b', re.IGNORECASE)
        self.severe_hi_regex = re.compile('(' + '|'.join(map(re.escape, HINDI_SEVERE)) + ')')

        # Mild patterns
        all_mild = ENGLISH_MILD + HINGLISH_MILD
        self.mild_en_regex = re.compile(r'\b(' + '|'.join(map(re.escape, all_mild)) + r')\b', re.IGNORECASE)
        self.mild_hi_regex = re.compile('(' + '|'.join(map(re.escape, HINDI_MILD)) + ')')

    def check(self, text: str) -> Dict[str, Any]:
        """
        Evaluates input text.
        Returns:
          {
            "is_abusive": bool,
            "severity": "none" | "mild" | "severe",
            "matched_terms": list,
            "academic_exception": bool
          }
        """
        if not text or not text.strip():
            return {"is_abusive": False, "severity": "none", "matched_terms": [], "academic_exception": False}

        raw_lower = text.lower()

        # Check for academic exemptions first
        for phrase in ACADEMIC_EXCEPTIONS:
            if phrase in raw_lower:
                return {
                    "is_abusive": False,
                    "severity": "none",
                    "matched_terms": [],
                    "academic_exception": True,
                    "reason": f"Matched educational/policy context: '{phrase}'"
                }

        normalized = self._normalize(text)
        matched = []

        # 1. Check severe
        for m in self.severe_hi_regex.finditer(text):
            matched.append(m.group(0))
        for m in self.severe_en_regex.finditer(normalized):
            matched.append(m.group(0))

        if matched:
            return {
                "is_abusive": True,
                "severity": "severe",
                "matched_terms": list(set(matched)),
                "academic_exception": False
            }

        # 2. Check mild
        for m in self.mild_hi_regex.finditer(text):
            matched.append(m.group(0))
        for m in self.mild_en_regex.finditer(normalized):
            matched.append(m.group(0))

        if matched:
            return {
                "is_abusive": True,
                "severity": "mild",
                "matched_terms": list(set(matched)),
                "academic_exception": False
            }

        return {
            "is_abusive": False,
            "severity": "none",
            "matched_terms": [],
            "academic_exception": False
        }

    def get_moderation_response(self, severity: str, lang: str = "en") -> str:
        """Returns respectful, culturally aligned moderation feedback."""
        if severity == "severe":
            if lang == "hi":
                return (
                    "⚠️ **अस्वीकार्य भाषा:** गुरु घासीदास विश्वविद्यालय (GGV) एआई हेल्पडेस्क पर "
                    "अपमानजनक, अभद्र या धमकी भरी भाषा की अनुमति नहीं है। कृपया सम्मानजनक और शैक्षणिक भाषा का प्रयोग करें।"
                )
            elif lang == "hinglish":
                return (
                    "⚠️ **Unacceptable Language:** GGV AI Helpdesk par abusive ya offensive language "
                    "allowed nahi hai. Please respectful aur academic queries ke liye hi is service ka use karein."
                )
            else:
                return (
                    "⚠️ **Unacceptable Language:** Guru Ghasidas Vishwavidyalaya AI Helpdesk strictly prohibits "
                    "profane, abusive, or harassing language. Please maintain professional decorum to continue."
                )
        else: # mild
            if lang == "hi":
                return (
                    "⚠️ कृपया बातचीत में अभद्र भाषा का प्रयोग न करें। मैं विश्वविद्यालय के प्रवेश, पाठ्यक्रम, "
                    "फीस और संकाय संबंधी आपके प्रश्नों का उत्तर देने के लिए तैयार हूँ।"
                )
            elif lang == "hinglish":
                return (
                    "⚠️ Please conversation ko respectful banaye rakhein. GGV courses, fees, admission ya "
                    "faculty ke baare mein aap jo poochna chahte hain, please respectfully poochiye."
                )
            else:
                return (
                    "⚠️ Please keep your queries polite and respectful. We are here to assist you with "
                    "legitimate academic, admission, fee, and department information regarding GGV."
                )
