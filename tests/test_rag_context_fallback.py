from unittest.mock import patch

from caseprep.services import rag_context


def test_vector_failure_falls_back_to_bundled_snippets():
    refined = {"search_text": "total knee arthroplasty", "region": "knee",
               "procedures": ["tka"], "diagnoses": [], "specialties": ["recon"]}
    with patch("vector_search.get_case_snippets", side_effect=RuntimeError("429 no credits")):
        snippets = rag_context.fetch_snippets(refined)
    assert snippets, "expected bundled Q&A snippets"
    assert all(s["text"].startswith("Q: ") and " A: " in s["text"] for s in snippets)
