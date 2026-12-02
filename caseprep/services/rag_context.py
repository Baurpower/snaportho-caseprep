"""
Pinecone RAG retrieval for CasePrep (v1 primary, v2 optional fallback).
"""

from __future__ import annotations

from typing import Any, List

from caseprep.config import rag_dependencies_available


def is_rag_available() -> bool:
    if not rag_dependencies_available():
        return False
    try:
        import vector_search  # noqa: F401

        return True
    except Exception:
        return False


def fetch_snippets(refined_prompt: Any) -> List[Any]:
    """
    Retrieve case snippets from Pinecone. Caller should run refine_query first.
    Raises if RAG is not configured — callers must guard with is_rag_available().
    """
    from vector_search import get_case_snippets

    try:
        return get_case_snippets(refined_prompt)
    except Exception as exc:
        # Query embeddings run on OpenAI. When that call fails (e.g. the
        # account is out of credits) serve the bundled, source-backed Q&A bank
        # instead of failing the whole legacy request, as v1.1+ retrieval does.
        print(f"⚠️ [rag] vector search unavailable ({type(exc).__name__}); using bundled Q&A")
        return bundled_snippets(refined_prompt)


def bundled_snippets(refined_prompt: Any, limit: int = 40) -> List[Any]:
    from caseprep.services.rag_retrieval import bundled_semantic_qas, normalize_query

    rows = bundled_semantic_qas(normalize_query(refined_prompt), limit=limit)
    return [
        {"text": f"Q: {row['question']} A: {row['answer']}", "source": row.get("source")}
        for row in rows
        if row.get("question") and row.get("answer")
    ]