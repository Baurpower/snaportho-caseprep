"""Schema constraints and the one-shot verification repair for Essentials."""

import unittest
import json
from unittest.mock import MagicMock

from caseprep.services import essentials_v1_3 as ess
from tests.test_essentials_v1_3 import VALID_RESPONSE

APPROACH = {"sections": {"approach_safety": {"items": [
    {"answer": "Protect the sciatic nerve on quadratus femoris.", "source_ids": ["ao-1"]}]}}}


def _reply(payload):
    return MagicMock(choices=[MagicMock(message=MagicMock(content=json.dumps(payload)))])


def _bad_response():
    bad = json.loads(json.dumps(VALID_RESPONSE))
    bad["critical_portion"]["summary"] = "Use proper technique for exposure."
    return bad


class EssentialsRepairTests(unittest.TestCase):
    def test_schema_limits_citations_to_supplied_ids(self):
        schema = ess.essentials_json_schema([{"evidence_id": "E1"}, {"evidence_id": "E2"}])
        cites = schema["properties"]["citations"]
        assert set(cites["required"]) == set(ess.CORE_CITATION_PATHS)
        assert cites["properties"]["critical_portion.summary"]["items"]["enum"] == ["E1", "E2"]
        assert cites["properties"]["critical_portion.summary"]["minItems"] == 1


    def test_graph_schema_scopes_citations_by_topic(self):
        evidence = [
            {"evidence_id": "E1", "packet_hash": "h", "semantic_topic": "surgical_indication"},
            {"evidence_id": "E2", "packet_hash": "h", "semantic_topic": "hazards"},
            {"evidence_id": "E3", "packet_hash": "h", "semantic_topic": "postoperative"},
        ]
        props = ess.essentials_json_schema(evidence)["properties"]["citations"]["properties"]
        assert props["indications.summary"]["items"]["enum"] == ["E1"]
        assert props["critical_portion.summary"]["items"]["enum"] == ["E2"]
        assert props["postop_protocol.summary"]["items"]["enum"] == ["E3"]


    def test_repair_fixes_a_rejected_brief(self):
        client = MagicMock()
        client.chat.completions.create.side_effect = [_reply(_bad_response()), _reply(VALID_RESPONSE)]
        result = ess.generate_essentials(identity={"canonical_name": "THA"}, payload=None,
                                         approach_prep=APPROACH, openai_client=client, model="m",
                                         budget_seconds=30)
        assert result["attempts"] == 2
        assert result["payload"]["verification"]["passed"]
        repair_turn = client.chat.completions.create.call_args_list[1].kwargs["messages"][-1]["content"]
        assert "generic essentials language: proper technique" in repair_turn


    def test_no_repair_when_budget_is_spent(self):
        client = MagicMock()
        client.chat.completions.create.side_effect = [_reply(_bad_response()), _reply(VALID_RESPONSE)]
        result = ess.generate_essentials(identity={"canonical_name": "THA"}, payload=None,
                                         approach_prep=APPROACH, openai_client=client, model="m",
                                         budget_seconds=0)
        assert client.chat.completions.create.call_count == 1
        assert result["fallback"] and result["fallback_reason"] == "verification_failed"


if __name__ == "__main__":
    unittest.main()
