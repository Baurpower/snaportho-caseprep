"""Offline tests for the Claude adapter (no network, no spend)."""

import unittest
import json
import os
from unittest.mock import patch
from types import SimpleNamespace

import anthropic

import llm_client


class FakeMessages:
    def __init__(self, replies, reject_structured=False):
        self.replies = list(replies)
        self.calls = []
        self.reject_structured = reject_structured

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.reject_structured and "format" in kwargs.get("output_config", {}):
            request = SimpleNamespace(method="POST", url="https://api.anthropic.com/v1/messages", headers={})
            response = SimpleNamespace(status_code=400, headers={}, request=request)
            raise anthropic.BadRequestError("bad schema", response=response, body=None)
        text = self.replies.pop(0)
        return SimpleNamespace(stop_reason="end_turn", content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text),
        ])


def make(replies, **kw):
    fake = SimpleNamespace(messages=FakeMessages(replies, **kw))
    return llm_client.ClaudeCompatClient(fake), fake.messages


class LlmClientTests(unittest.TestCase):
    def test_chat_json_mode_maps_system_and_ignores_openai_params(self):
        client, msgs = make(['```json\n{"a": 1}\n```'])
        resp = client.chat.completions.create(
            model="gpt-4o-mini", temperature=0.2, max_tokens=80,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": "SYS"}, {"role": "user", "content": "hi"}],
        )
        assert json.loads(resp.choices[0].message.content) == {"a": 1}
        call = msgs.calls[0]
        assert call["model"] == llm_client.claude_model()
        assert call["max_tokens"] >= llm_client.MIN_MAX_TOKENS
        assert "temperature" not in call
        assert call["system"][0]["text"].startswith("SYS")
        assert call["system"][0]["cache_control"] == {"type": "ephemeral"}
        assert call["messages"] == [{"role": "user", "content": "hi"}]


    def test_forced_function_tool_returns_tool_call_shape(self):
        client, msgs = make(['{"keepMask": [true, false]}'])
        tools = [{"type": "function", "function": {
            "name": "filter_snippets", "description": "d",
            "parameters": {"type": "object", "properties": {"keepMask": {"type": "array", "items": {"type": "boolean"}}}},
        }}]
        resp = client.chat.completions.create(
            model="gpt-4o-mini", messages=[{"role": "user", "content": "x"}], tools=tools,
            tool_choice={"type": "function", "function": {"name": "filter_snippets"}},
        )
        tc = resp.choices[0].message.tool_calls[0]
        assert tc.function.name == "filter_snippets"
        assert json.loads(tc.function.arguments) == {"keepMask": [True, False]}
        schema = msgs.calls[0]["output_config"]["format"]["schema"]
        assert schema["additionalProperties"] is False
        assert "tools" not in msgs.calls[0]  # no forced tool_choice on current models


    def test_structured_output_rejection_falls_back_to_prompt_json(self):
        client, msgs = make(['Here you go: {"ok": true}'], reject_structured=True)
        resp = client.responses.create(
            model="gpt-4.1-mini", instructions="INS", input=[{"role": "user", "content": "q"}],
            text={"format": {"type": "json_schema", "name": "o", "schema": {"type": "object"}, "strict": True}},
        )
        assert json.loads(resp.output_text) == {"ok": True}
        assert len(msgs.calls) == 2 and "JSON schema" in msgs.calls[1]["system"][0]["text"]


    def test_refusal_raises(self):
        fake = SimpleNamespace(messages=SimpleNamespace(create=lambda **k: SimpleNamespace(stop_reason="refusal", content=[])))
        client = llm_client.ClaudeCompatClient(fake)
        with self.assertRaises(RuntimeError):
            client.chat.completions.create(messages=[{"role": "user", "content": "x"}])


    def test_make_llm_client_none_without_key(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("ANTHROPIC_API_KEY", None)
            os.environ.pop("ANTHROPIC_AUTH_TOKEN", None)
            assert llm_client.make_llm_client() is None


    def test_reasoning_effort_none_disables_thinking(self):
        client, msgs = make(['{"a": 1}'])
        client.chat.completions.create(messages=[{"role": "user", "content": "x"}],
                                       response_format={"type": "json_object"}, reasoning_effort="none")
        assert msgs.calls[0]["thinking"] == {"type": "disabled"}


    def test_reasoning_effort_sets_claude_effort_and_default_model_is_haiku(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CASEPREP_CLAUDE_MODEL", None)
            client, msgs = make(["ok"])
            client.chat.completions.create(messages=[{"role": "user", "content": "x"}], reasoning_effort="medium")
        assert msgs.calls[0]["output_config"] == {"effort": "medium"}
        assert msgs.calls[0]["model"] == "claude-haiku-5-5"
        assert "thinking" not in msgs.calls[0]



class StrictSchemaTests(unittest.TestCase):
    def test_strips_unsupported_keywords_but_not_property_names(self):
        schema = {
            "type": "object",
            "properties": {
                "maximum": {"type": "integer", "minimum": 0, "maximum": 5},
                "tags": {"type": "array", "items": {"type": "string", "maxLength": 9},
                         "minItems": 2, "maxItems": 3, "uniqueItems": True},
                "cites": {"type": "array", "items": {"type": "string"}, "minItems": 1},
            },
            "required": ["maximum", "tags", "cites"],
        }
        strict = llm_client._strict_schema(schema)
        self.assertEqual(strict["additionalProperties"], False)
        self.assertIn("maximum", strict["properties"])
        self.assertEqual(strict["properties"]["maximum"], {"type": "integer"})
        self.assertEqual(
            strict["properties"]["tags"],
            {"type": "array", "items": {"type": "string"}, "minItems": 1},
        )
        self.assertEqual(strict["properties"]["cites"]["minItems"], 1)
        # The caller's schema is untouched (prompt-only fallback still shows it).
        self.assertEqual(schema["properties"]["tags"]["maxItems"], 3)

    def test_query_refiner_schema_has_no_unsupported_keywords(self):
        import query_refiner

        text = json.dumps(llm_client._strict_schema(query_refiner._response_schema()))
        for keyword in ("maxItems", "maxLength", "minLength", "maximum", "minimum"):
            self.assertNotIn(f'"{keyword}"', text)

if __name__ == "__main__":
    unittest.main()
