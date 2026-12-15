"""
Free-Tier LLM Client with Grounded Synthesis & Reliable Fallback.
Integrates with Google Gemini API (gemini-3.5-flash / gemini-3.5-flash-lite)
and provides deterministic grounded local RAG synthesis when API key is unavailable or quota is exceeded.
"""

import os
import time
import logging
import requests
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.5-flash"
API_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

SYSTEM_PROMPT = """You are the official AI Helpdesk Assistant for Guru Ghasidas Vishwavidyalaya (GGV), Bilaspur, Chhattisgarh (A NAAC A++ Central University).

MANDATORY RULES:
1. Base your answer STRICTLY on the retrieved context below. Do NOT hallucinate or assume unverified university facts, faculty, fees, or courses.
2. If the context does not contain the answer, politely state that official information is not available in the current records and direct the user to verify at the official website www.ggu.ac.in or contact the university helpline.
3. Language Matching:
   - If the user query is in Hindi (Devanagari script), respond in fluent, respectful Hindi (Devanagari).
   - If the user query is in Hinglish (Hindi written in Latin letters, e.g. "HOD kaun hain?"), respond in clear, natural Hinglish.
   - If the user query is in English, respond in professional English.
4. Keep answers concise, factual, and well-structured using Markdown bullet points.
5. Do NOT translate official proper nouns, technical terms, course codes (e.g. MCA, BCA, B.Tech, CUET, JoSAA, SAMARTH, Bilaspur, Koni).
6. Use the ACTIVE CONTEXT and CONVERSATION HISTORY to resolve follow-up references (e.g. "its fee", "eligibility", "duration") to the specific department and course/programme being discussed.
"""


class LLMClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: int = 25
    ):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "").strip()
        self.model = model or os.environ.get("GEMINI_MODEL", DEFAULT_MODEL).strip()
        self.timeout = timeout

    def generate_answer(
        self,
        query: str,
        retrieved_chunks: List[Dict[str, Any]],
        language: str = "en",
        conversation_history: Optional[List[Dict[str, str]]] = None,
        active_context: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Synthesizes grounded answer using Gemini API, or falls back to
        deterministic local synthesis if the API key is unset or fails.
        """
        if not retrieved_chunks:
            return self._format_no_evidence_response(language)

        context_lines = []
        for i, c in enumerate(retrieved_chunks, 1):
            context_lines.append(f"[{i}] Title: {c['title']} (Department: {c['dept_name']})\nContent: {c['text']}")
        context_str = "\n\n".join(context_lines)

        if self.api_key:
            api_result = self._call_gemini_api(
                query, context_str, language, conversation_history, active_context
            )
            if api_result:
                return {
                    "answer": api_result,
                    "model_used": self.model,
                    "source": "gemini_api"
                }

        fallback_text = self._local_grounded_synthesis(
            query, retrieved_chunks, language, active_context
        )
        return {
            "answer": fallback_text,
            "model_used": "local_grounded_rag",
            "source": "local_rag"
        }

    def _call_gemini_api(
        self,
        query: str,
        context_str: str,
        language: str,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        active_context: Optional[Dict[str, str]] = None,
    ) -> Optional[str]:
        """Calls Google Gemini API with bounded retries and full conversation context."""
        url = API_ENDPOINT.format(model=self.model)
        headers = {"Content-Type": "application/json"}
        params = {"key": self.api_key}

        lang_instruction = {
            "hi": "उत्तर शुद्ध और स्पष्ट हिंदी (Devanagari) में दें।",
            "hinglish": "Answer in natural, polite Hinglish (Hindi in Roman script).",
            "en": "Answer in concise, professional English."
        }.get(language, "Answer in English.")

        active_lines = []
        if active_context:
            if active_context.get("department"):
                active_lines.append(f"Department: {active_context['department']}")
            if active_context.get("programme"):
                active_lines.append(f"Course/Programme: {active_context['programme']}")
        active_str = "\n".join(active_lines) or "University Wide"

        history_str = ""
        if conversation_history:
            hist_items = [
                f"User: {h.get('user', '')}\nAssistant: {h.get('bot', '')}"
                for h in conversation_history[-3:]
            ]
            history_str = "RECENT CONVERSATION:\n" + "\n".join(hist_items) + "\n\n"

        user_content = (
            f"{SYSTEM_PROMPT}\n\n"
            f"LANGUAGE DIRECTIVE: {lang_instruction}\n\n"
            f"ACTIVE CONTEXT:\n{active_str}\n\n"
            f"{history_str}"
            f"RETRIEVED CONTEXT:\n{context_str}\n\n"
            f"USER QUERY: {query}\n\n"
            f"GROUNDED ANSWER:"
        )

        payload = {
            "contents": [{"parts": [{"text": user_content}]}],
            "generationConfig": {
                "temperature": 0.2,
                "maxOutputTokens": 2048,
                "topP": 0.8
            }
        }

        for attempt in range(2):
            try:
                resp = requests.post(
                    url, headers=headers, params=params, json=payload, timeout=self.timeout
                )
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        text_parts = [
                            p.get("text", "")
                            for p in parts
                            if p.get("text") and not p.get("thought", False)
                        ]
                        if text_parts:
                            return "\n".join(text_parts).strip()
                    logger.warning(
                        "Gemini API returned 200 without usable text parts (model=%s, body=%s)",
                        self.model,
                        resp.text[:500],
                    )
                elif resp.status_code in (429, 503):
                    logger.warning(
                        "Gemini API transient error HTTP %s (attempt %d/2, model=%s): %s",
                        resp.status_code,
                        attempt + 1,
                        self.model,
                        resp.text[:500],
                    )
                    time.sleep(1.0 * (attempt + 1))
                else:
                    logger.error(
                        "Gemini API error HTTP %s (model=%s): %s",
                        resp.status_code,
                        self.model,
                        resp.text[:500],
                    )
                    break
            except Exception as exc:
                logger.warning(
                    "Gemini API request failed (attempt %d/2, model=%s): %s",
                    attempt + 1,
                    self.model,
                    exc,
                )
                time.sleep(0.5)

        return None

    def _local_grounded_synthesis(
        self,
        query: str,
        chunks: List[Dict[str, Any]],
        language: str,
        active_context: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Deterministic, hallucination-free answer generator when LLM API is unavailable.
        Prefers chunks matching the active course/programme context when available.
        """
        top_chunk = chunks[0]
        if active_context and active_context.get("programme"):
            prog_low = active_context["programme"].lower()
            prog_short = prog_low.split("(")[0].strip()
            for c in chunks:
                if prog_low in c["title"].lower() or (len(prog_short) >= 2 and prog_short in c["title"].lower()):
                    top_chunk = c
                    break

        other_chunks = [c for c in chunks if c["chunk_id"] != top_chunk["chunk_id"]]

        if language == "hi":
            intro = f"**{top_chunk['title']}** के आधार पर आधिकारिक जानकारी:\n\n"
            body = top_chunk["text"]
            extra = (
                f"\n\n**अतिरिक्त विवरण:**\n• {other_chunks[0]['title']}: {other_chunks[0]['text'][:200]}..."
                if other_chunks else ""
            )
            return f"{intro}{body}{extra}"

        elif language == "hinglish":
            intro = f"**{top_chunk['title']}** ke according official information:\n\n"
            body = top_chunk["text"]
            extra = (
                f"\n\n**Additional Details:**\n• {other_chunks[0]['title']}: {other_chunks[0]['text'][:200]}..."
                if other_chunks else ""
            )
            return f"{intro}{body}{extra}"

        else:
            intro = f"Based on verified records for **{top_chunk['title']}**:\n\n"
            body = top_chunk["text"]
            extra = (
                f"\n\n**Additional Information:**\n• {other_chunks[0]['title']}: {other_chunks[0]['text'][:200]}..."
                if other_chunks else ""
            )
            return f"{intro}{body}{extra}"

    def _format_no_evidence_response(self, language: str) -> Dict[str, Any]:
        if language == "hi":
            msg = (
                "विश्वविद्यालय के ज्ञानकोष में इस विषय पर आधिकारिक या सत्यापित जानकारी उपलब्ध नहीं है। "
                "कृपया आधिकारिक पोर्टल www.ggu.ac.in पर देखें या संबंधित विभाग से संपर्क करें।"
            )
        elif language == "hinglish":
            msg = (
                "University records mein is query se related verified information available nahi hai. "
                "Please official website www.ggu.ac.in check karein ya university admission/department helpline par sampark karein."
            )
        else:
            msg = (
                "I could not find verified official records for this query in the university knowledge base. "
                "Please verify at the official university portal at www.ggu.ac.in or contact the relevant department office."
            )

        return {
            "answer": msg,
            "model_used": "direct_verification",
            "source": "insufficient_evidence"
        }
