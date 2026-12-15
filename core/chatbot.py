"""
Unified University-Wide AI Helpdesk Chatbot.
Orchestrates moderation, multilingual understanding, department & course session context,
hybrid RAG retrieval, and grounded synthesis.
"""

import datetime
from typing import Dict, Any, Optional

from core.registry import DepartmentRegistry
from core.moderation import ModerationSystem
from core.multilingual import detect_language, lemmatize_text
from core.rag.retriever import UnifiedRetriever
from core.llm.client import LLMClient

SMALL_TALK = {
    "greeting": {
        "en": "Namaste! 🙏 I am **GGVmitra**, the AI Helpdesk for Guru Ghasidas Vishwavidyalaya (GGV), Bilaspur.\n\n"
              "Ask me about any of the 33 departments, programmes, CUET admissions, fee structures, faculty, hostels, or campus facilities!",
        "hi": "नमस्ते! 🙏 मैं **GGVmitra** हूँ — गुरु घासीदास विश्वविद्यालय (GGV), बिलासपुर का एआई हेल्पडेस्क।\n\n"
              "आप मुझसे विश्वविद्यालय के सभी 33 विभागों, प्रवेश प्रक्रिया (CUET), फीस, संकाय, छात्रावास या परिसर सुविधाओं के बारे में पूछ सकते हैं!",
        "hinglish": "Namaste! 🙏 Main **GGVmitra** hoon — GGV Bilaspur ka AI Helpdesk.\n\n"
                    "Aap mujhse GGV ke 33 departments, programmes, CUET admission process, fees, faculty, hostels ya campus facilities ke baare mein pooch sakte hain!"
    },
    "farewell": {
        "en": "Goodbye! Best of luck with your academic journey at Guru Ghasidas Vishwavidyalaya! 🎓",
        "hi": "अलविदा! गुरु घासीदास विश्वविद्यालय में आपकी उज्ज्वल शैक्षणिक यात्रा के लिए शुभकामनाएँ! 🎓",
        "hinglish": "Goodbye! GGV Bilaspur mein aapke academic journey ke liye all the best! 🎓"
    },
    "thanks": {
        "en": "You're very welcome! Feel free to ask if you need any other information about GGV.",
        "hi": "आपका स्वागत है! यदि आपको गुरु घासीदास विश्वविद्यालय के बारे में कोई अन्य जानकारी चाहिए, तो अवश्य पूछें।",
        "hinglish": "You're welcome! Agar GGV ke baare mein koi aur question ho toh zaroor poochiye."
    }
}

FOLLOWUP_INDICATORS = {
    "this", "that", "it", "its", "is", "iska", "iski", "iske", "isme", "here",
    "faculty", "hod", "fee", "cost", "shulk", "kharch", "kharcha", "course",
    "subject", "syllabus", "eligible", "eligibility", "duration", "intake",
    "seat", "admission", "exam", "placement", "scholarship"
}


class UniversityChatBot:
    def __init__(
        self,
        registry: Optional[DepartmentRegistry] = None,
        retriever: Optional[UnifiedRetriever] = None,
        moderation: Optional[ModerationSystem] = None,
        llm: Optional[LLMClient] = None
    ):
        self.registry = registry or DepartmentRegistry()
        self.retriever = retriever or UnifiedRetriever(self.registry.data_dir)
        self.moderation = moderation or ModerationSystem()
        self.llm = llm or LLMClient()

    def respond(
        self,
        user_message: str,
        lang_preference: Optional[str] = None,
        dept_filter: Optional[str] = None,
        session_ctx: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Processes user query end-to-end with department & course context carryover."""
        msg = (user_message or "").strip()
        timestamp = datetime.datetime.now().strftime("%I:%M %p")
        ctx = session_ctx if session_ctx is not None else {}

        if not msg:
            return {
                "response": "Please enter a question or topic about GGV.",
                "language": "en",
                "timestamp": timestamp,
                "moderated": False
            }

        detected_lang = detect_language(msg)
        effective_lang = lang_preference if lang_preference in ("en", "hi", "hinglish") else detected_lang

        mod_result = self.moderation.check(msg)
        if mod_result["is_abusive"]:
            mod_reply = self.moderation.get_moderation_response(mod_result["severity"], effective_lang)
            return {
                "response": mod_reply,
                "language": effective_lang,
                "timestamp": timestamp,
                "moderated": True,
                "severity": mod_result["severity"]
            }

        clean_low = msg.lower()
        if clean_low in ("hi", "hello", "hey", "namaste", "pranam", "start", "kya haal hai"):
            return {
                "response": SMALL_TALK["greeting"].get(effective_lang, SMALL_TALK["greeting"]["en"]),
                "language": effective_lang,
                "timestamp": timestamp,
                "moderated": False
            }
        if clean_low in ("bye", "goodbye", "alvida", "exit", "quit", "tata"):
            return {
                "response": SMALL_TALK["farewell"].get(effective_lang, SMALL_TALK["farewell"]["en"]),
                "language": effective_lang,
                "timestamp": timestamp,
                "moderated": False
            }
        if clean_low in ("thanks", "thank you", "dhanyawad", "shukriya", "thank u"):
            return {
                "response": SMALL_TALK["thanks"].get(effective_lang, SMALL_TALK["thanks"]["en"]),
                "language": effective_lang,
                "timestamp": timestamp,
                "moderated": False
            }

        # 4. Resolve Department & Course/Programme Context
        resolved_dept = self.registry.resolve(msg)
        target_dept_id = None
        dept_display_name = "University Wide"
        target_programme_name = None

        if resolved_dept:
            target_dept_id = resolved_dept[0]
            dept_display_name = resolved_dept[1]["name"]
        elif dept_filter and dept_filter != "all":
            target_dept_id = dept_filter
            dept_info = self.registry.get_by_id(target_dept_id)
            if dept_info:
                dept_display_name = dept_info["name"]

        # Try resolving an explicit programme/course in the current query
        resolved_prog = self.registry.resolve_programme(msg, dept_id=target_dept_id)
        if resolved_prog:
            target_programme_name = resolved_prog["programme"]["name"]
            if not target_dept_id:
                target_dept_id = resolved_prog["dept_id"]
                dept_info = self.registry.get_by_id(target_dept_id)
                if dept_info:
                    dept_display_name = dept_info["name"]
            ctx["last_programme"] = target_programme_name
            ctx["last_course"] = target_programme_name

        # Carry over department & course context on follow-up queries (e.g., "What is its fee?")
        lemma_tokens = set(lemmatize_text(msg).split())
        is_followup = bool(lemma_tokens & FOLLOWUP_INDICATORS) or any(
            w in clean_low for w in FOLLOWUP_INDICATORS
        )

        if not target_dept_id and ctx.get("last_dept") and is_followup:
            target_dept_id = ctx["last_dept"]
            dept_display_name = ctx.get("last_dept_name", "Previous Department")

        if not target_programme_name and (ctx.get("last_programme") or ctx.get("last_course")) and is_followup:
            # Avoid carrying over programme if user explicitly switched to a different department
            if not resolved_dept or resolved_dept[0] == ctx.get("last_dept"):
                target_programme_name = ctx.get("last_programme") or ctx.get("last_course")

        if target_dept_id:
            if ctx.get("last_dept") != target_dept_id and not resolved_prog:
                ctx.pop("last_programme", None)
                ctx.pop("last_course", None)
            ctx["last_dept"] = target_dept_id
            ctx["last_dept_name"] = dept_display_name

        # 5. Hybrid Retrieval with Department & Course Context
        chunks = self.retriever.retrieve(
            query=msg,
            top_k=4,
            dept_filter=target_dept_id,
            programme_filter=target_programme_name,
        )

        # 6. LLM / Grounded Synthesis
        history = ctx.get("history", [])
        active_context = {
            "department": dept_display_name,
            "programme": target_programme_name or "",
        }
        synthesis_result = self.llm.generate_answer(
            query=msg,
            retrieved_chunks=chunks,
            language=effective_lang,
            conversation_history=history,
            active_context=active_context,
        )

        # 7. Update Session History (bounded to last 6 turns)
        history.append({"user": msg, "bot": synthesis_result["answer"][:300]})
        ctx["history"] = history[-6:]

        return {
            "response": synthesis_result["answer"],
            "language": effective_lang,
            "department": dept_display_name,
            "programme": target_programme_name,
            "timestamp": timestamp,
            "model": synthesis_result.get("model_used"),
            "moderated": False
        }
