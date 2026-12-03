import sys
import types
import unittest
from unittest.mock import patch

from caseprep.services import rag_context


class RagContextFallbackTests(unittest.TestCase):
    def test_vector_failure_falls_back_to_bundled_snippets(self):
        refined = {"search_text": "total knee arthroplasty", "region": "knee",
                   "procedures": ["tka"], "diagnoses": [], "specialties": ["recon"]}
        # vector_search builds OpenAI/Pinecone clients at import and raises without
        # keys, so stand in a module whose search fails like an out-of-credits call.
        fake = types.ModuleType("vector_search")
        fake.get_case_snippets = lambda _: (_ for _ in ()).throw(RuntimeError("429 no credits"))
        with patch.dict(sys.modules, {"vector_search": fake}):
            snippets = rag_context.fetch_snippets(refined)
        assert snippets, "expected bundled Q&A snippets"
        assert all(s["text"].startswith("Q: ") and " A: " in s["text"] for s in snippets)


if __name__ == "__main__":
    unittest.main()
