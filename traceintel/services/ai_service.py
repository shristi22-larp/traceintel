"""Evidence-grounded AI Investigation Assistant.

Flow:  question → structured retrieval (retrieval.py) → LLM synthesis over ONLY
the retrieved records → answer + validated evidence citations.

Guardrails (enforced in the prompt AND in code):
  * The model may use only the records provided in-context.
  * It must cite evidence as [R<id>]; cited IDs are validated against the
    retrieved set, and any hallucinated ID is dropped.
  * If the records are insufficient, it must say so — we also short-circuit to a
    "no evidence found" answer when retrieval returns nothing.
  * No legal conclusions, no assertions of guilt.

Works without an API key: retrieval still runs and the UI shows the evidence; only
the natural-language synthesis is disabled.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Optional

from ..config import settings
from . import retrieval
from .retrieval import RetrievalResult

_CITATION_RE = re.compile(r"R\s*#?\s*(\d+)", re.IGNORECASE)

SYSTEM_RULES = """You are a Senior Digital Forensic Analyst assisting an investigator.
You answer ONLY from the EVIDENCE RECORDS provided below. Follow these rules strictly:

1. Use only the provided records. Do NOT invent messages, calls, timestamps,
   locations, names or numbers. If the records do not answer the question, say
   "The available evidence does not contain enough information to answer this."
2. Cite every factual claim with the record id in square brackets, e.g. [R123].
   Only cite ids that appear in the records below.
3. Separate fact from interpretation. Prefix any inference with "Interpretation:".
4. Do NOT make legal conclusions and do NOT state that anyone is guilty. These
   are investigative leads only.
5. Be concise and specific. Prefer bullet points. Reference real numbers/dates
   from the records.
"""


@dataclass
class Citation:
    record_id: int
    record: dict


@dataclass
class AssistantAnswer:
    question: str
    answer: str
    retrieval: RetrievalResult
    citations: list[Citation] = field(default_factory=list)
    ai_used: bool = False
    error: Optional[str] = None

    @property
    def retrieved_count(self) -> int:
        return self.retrieval.count


# --- Gemini client (lazy singleton) ----------------------------------------

_client = None
_client_error: Optional[str] = None


def _get_client():
    global _client, _client_error
    if _client is not None or _client_error is not None:
        return _client
    if not settings.ai_configured:
        _client_error = "AI not configured"
        return None
    try:
        from google import genai  # imported lazily so the app runs without it
        _client = genai.Client(api_key=settings.gemini_api_key)
    except Exception as e:  # noqa: BLE001
        _client_error = f"Gemini client init failed: {e}"
        _client = None
    return _client


def ai_available() -> bool:
    return _get_client() is not None


def _format_records(records: list[dict], max_content: int = 400) -> str:
    lines = []
    for r in records:
        content = (r.get("content") or "").replace("\n", " ")
        if len(content) > max_content:
            content = content[:max_content] + "…"
        parts = [f"[R{r['id']}]"]
        if r.get("timestamp"):
            parts.append(r["timestamp"])
        parts.append(r["type"])
        if r.get("from"):
            parts.append(f"from {r['from']}")
        if r.get("to"):
            parts.append(f"to {r['to']}")
        if r.get("direction"):
            parts.append(f"({r['direction']})")
        if r.get("duration"):
            parts.append(f"{r['duration']}s")
        if r.get("latitude") is not None:
            parts.append(f"@({r['latitude']:.4f},{r['longitude']:.4f})")
        if r.get("app"):
            parts.append(f"[{r['app']}]")
        head = " ".join(str(p) for p in parts)
        lines.append(f"{head}: {content}" if content else head)
    return "\n".join(lines)


def _validate_citations(answer_text: str, records: list[dict]) -> list[Citation]:
    by_id = {r["id"]: r for r in records}
    seen, cites = set(), []
    for m in _CITATION_RE.finditer(answer_text):
        rid = int(m.group(1))
        if rid in by_id and rid not in seen:
            seen.add(rid)
            cites.append(Citation(record_id=rid, record=by_id[rid]))
    return cites


def investigate(case_id: int, question: str, limit: int = 60) -> AssistantAnswer:
    """Run the full grounded pipeline for one question."""
    result = retrieval.retrieve(case_id, question, limit=limit)

    # No matching evidence → do not call the LLM; be explicit.
    if result.count == 0:
        return AssistantAnswer(
            question=question,
            answer="**No matching evidence found** in this case for that query. "
                   "Try a different contact, date, or keyword, or broaden the question.",
            retrieval=result, ai_used=False,
        )

    client = _get_client()
    if client is None:
        note = ("_AI synthesis is disabled (no Gemini API key configured). "
                "Showing the retrieved evidence below so you can review it directly._")
        return AssistantAnswer(
            question=question, answer=note, retrieval=result, ai_used=False,
            error=_client_error,
        )

    prompt = (
        f"{SYSTEM_RULES}\n\n"
        f"INVESTIGATION QUESTION:\n{question}\n\n"
        f"EVIDENCE RECORDS (retrieved for this question; {result.count} of "
        f"{result.total_matched} matches shown):\n{_format_records(result.records)}\n\n"
        f"Answer the question using only these records, with [R<id>] citations."
    )

    text, last_err = None, None
    for attempt in range(3):  # transient 503/UNAVAILABLE spikes are common
        try:
            response = client.models.generate_content(model=settings.model, contents=prompt)
            text = getattr(response, "text", None) or "No response text returned."
            last_err = None
            break
        except Exception as e:  # noqa: BLE001 — surface the error, never fake success
            last_err = e
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    if text is None:
        return AssistantAnswer(
            question=question,
            answer=f"⚠️ The AI service could not be reached after retries: {last_err}\n\n"
                   "This is usually a temporary load spike — try again in a moment. "
                   "The retrieved evidence is shown below for manual review.",
            retrieval=result, ai_used=False, error=str(last_err),
        )

    cites = _validate_citations(text, result.records)
    return AssistantAnswer(
        question=question, answer=text, retrieval=result,
        citations=cites, ai_used=True,
    )


SAMPLE_QUESTIONS = [
    "Who communicated most frequently with the device owner?",
    "Show all messages exchanged with unknown numbers.",
    "What happened between 10 PM and 4 AM?",
    "Find messages that mention cash or money.",
    "Show the location history on 2025-10-06.",
    "Summarize the calls with the most frequent contact.",
]
