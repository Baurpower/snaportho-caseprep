"""Claude-backed text generation for CasePrep.

The backend was written against the OpenAI SDK, and its call sites (plus their
mocked tests) read OpenAI-shaped responses. This adapter keeps those call sites
unchanged while every generation request goes to Claude through the official
Anthropic SDK:

* ``client.chat.completions.create(...)`` -> ``.choices[0].message.content`` /
  ``.choices[0].message.tool_calls[i].function.{name, arguments}``
* ``client.responses.create(...)`` -> ``.output_text``
* ``client.with_options(timeout=...)``

The OpenAI model name a caller passes (``gpt-4o-mini`` etc.) is ignored; the
Claude model comes from ``CASEPREP_CLAUDE_MODEL`` (default Claude Haiku 5.5).
Callers tune a call with OpenAI-native parameters so MagicMock-based tests keep
working: ``reasoning_effort`` ("none" turns thinking off for fast
classification; "low"/"medium"/"high" set Claude effort) and
``response_format={"type": "json_schema", ...}``, which becomes a strict
structured output (constrained decoding: the reply always parses and enum
fields can only hold allowed values). Embeddings are NOT covered:
Anthropic has no embeddings endpoint, and the Pinecone index is built on
OpenAI ``text-embedding-3-small`` vectors (see ``vector_search.py``).
"""

from __future__ import annotations

import copy
import json
import logging
import os
import re
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

import anthropic

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-haiku-5-5"
DEFAULT_EFFORT = "low"
# Thinking is always on for current Claude models and its tokens count toward
# max_tokens, so OpenAI-era limits (80, 220, ...) would truncate the answer.
MIN_MAX_TOKENS = 16000

_JSON_ONLY = (
    "Respond with a single JSON object and nothing else: no prose, no markdown, "
    "no code fences."
)


def claude_model() -> str:
    return (os.getenv("CASEPREP_CLAUDE_MODEL") or DEFAULT_MODEL).strip()


def claude_effort() -> str:
    return (os.getenv("CASEPREP_CLAUDE_EFFORT") or DEFAULT_EFFORT).strip()


def make_llm_client(timeout: Optional[float] = None) -> Optional["ClaudeCompatClient"]:
    """Return a Claude client, or None when no Anthropic credential is set."""
    if not (os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN")):
        return None
    kwargs: Dict[str, Any] = {}
    if timeout is not None:
        kwargs["timeout"] = timeout
    return ClaudeCompatClient(anthropic.Anthropic(**kwargs))


# ── helpers ──────────────────────────────────────────────────────────────


# JSON Schema keywords Claude structured outputs reject with a 400 (numeric and
# string bounds, and array constraints other than minItems 0/1). Callers that
# rely on them validate the parsed output themselves.
_UNSUPPORTED_SCHEMA_KEYWORDS = frozenset({
    "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
    "minLength", "maxLength", "maxItems", "uniqueItems", "minContains", "maxContains",
})


def _strict_schema(schema: Dict[str, Any]) -> Dict[str, Any]:
    """Make a JSON schema acceptable to Claude structured outputs.

    Every object gets additionalProperties=false, and constraint keywords the
    API rejects are dropped (one unsupported keyword fails the whole request,
    which used to push every call onto the slower prompt-only JSON path).
    """
    schema = copy.deepcopy(schema)

    def walk_schema(node: Any) -> None:
        if isinstance(node, list):
            for value in node:
                walk_schema(value)
            return
        if not isinstance(node, dict):
            return
        for keyword in _UNSUPPORTED_SCHEMA_KEYWORDS & node.keys():
            del node[keyword]
        min_items = node.get("minItems")
        if isinstance(min_items, int) and min_items > 1:
            node["minItems"] = 1
        if node.get("type") == "object" or "properties" in node:
            node.setdefault("additionalProperties", False)
        for key, value in node.items():
            if key in ("properties", "$defs", "definitions") and isinstance(value, dict):
                # Keys here are property / definition names, not keywords.
                for subschema in value.values():
                    walk_schema(subschema)
            else:
                walk_schema(value)

    walk_schema(schema)
    return schema


def extract_json_text(text: str) -> str:
    """Return the outermost JSON object in ``text`` (tolerates code fences)."""
    text = (text or "").strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    if text.startswith("{") or text.startswith("["):
        return text
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        return text[start : end + 1]
    return text


_EFFORTS = {"low", "medium", "high", "xhigh", "max"}


def _system_blocks(system: str) -> List[Dict[str, Any]]:
    """System prompts here are static per task (instructions + vocabularies), so
    cache them: repeat calls within five minutes reuse the prefix. Prompts below
    the model's minimum cacheable length are simply not cached."""
    return [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]


def _split_messages(messages: List[Dict[str, Any]]) -> Tuple[str, List[Dict[str, Any]]]:
    system_parts: List[str] = []
    turns: List[Dict[str, Any]] = []
    for msg in messages or []:
        role = msg.get("role")
        content = msg.get("content")
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        if role in ("system", "developer"):
            system_parts.append(content)
        elif role in ("user", "assistant"):
            turns.append({"role": role, "content": content})
    if not turns:
        turns = [{"role": "user", "content": "Proceed."}]
    return "\n\n".join(system_parts), turns


def _forced_function(tools: Any, tool_choice: Any) -> Optional[Dict[str, Any]]:
    """The OpenAI function tool the caller forces (or the only one offered)."""
    functions = [t.get("function") for t in (tools or []) if isinstance(t, dict) and t.get("function")]
    if not functions:
        return None
    if isinstance(tool_choice, dict):
        name = (tool_choice.get("function") or {}).get("name")
        for fn in functions:
            if fn.get("name") == name:
                return fn
    return functions[0]


# ── adapter ──────────────────────────────────────────────────────────────


class ClaudeCompatClient:
    def __init__(self, client: anthropic.Anthropic):
        self._client = client
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._chat_create))
        self.responses = SimpleNamespace(create=self._responses_create)

    def with_options(self, **options: Any) -> "ClaudeCompatClient":
        allowed = {k: v for k, v in options.items() if k in ("timeout", "max_retries")}
        return ClaudeCompatClient(self._client.with_options(**allowed))

    # Core call: returns the response text, JSON-shaped when a schema/JSON mode is requested.
    def _generate(
        self,
        *,
        system: str,
        turns: List[Dict[str, Any]],
        max_tokens: Optional[int],
        schema: Optional[Dict[str, Any]],
        json_mode: bool,
        reasoning_effort: Optional[str] = None,
    ) -> str:
        effort = (reasoning_effort or claude_effort()).strip().lower()
        request: Dict[str, Any] = {
            "model": claude_model(),
            "max_tokens": max(int(max_tokens or 0), MIN_MAX_TOKENS),
            "messages": turns,
        }
        if effort in ("none", "minimal"):
            # Fast classification: no thinking pass. Accepted at effort high or below.
            request["thinking"] = {"type": "disabled"}
            request["output_config"] = {"effort": "low"}
        else:
            request["output_config"] = {"effort": effort if effort in _EFFORTS else DEFAULT_EFFORT}

        if schema is not None:
            if system:
                request["system"] = _system_blocks(system)
            structured = copy.deepcopy(request)
            structured["output_config"]["format"] = {
                "type": "json_schema",
                "schema": _strict_schema(schema),
            }
            try:
                return self._text(self._client.messages.create(**structured))
            except anthropic.BadRequestError as exc:
                # Schema features structured outputs can't express: ask in the prompt instead.
                logger.warning("Structured output rejected, using prompt-only JSON: %s", exc)
            request["system"] = _system_blocks("\n\n".join(
                p for p in (system, f"{_JSON_ONLY}\nJSON schema:\n{json.dumps(schema)}") if p
            ))
            return extract_json_text(self._text(self._client.messages.create(**request)))

        if json_mode:
            request["system"] = _system_blocks("\n\n".join(p for p in (system, _JSON_ONLY) if p))
            return extract_json_text(self._text(self._client.messages.create(**request)))

        if system:
            request["system"] = _system_blocks(system)
        return self._text(self._client.messages.create(**request))

    @staticmethod
    def _text(response: Any) -> str:
        if getattr(response, "stop_reason", None) == "refusal":
            raise RuntimeError("Claude declined the request (stop_reason=refusal)")
        return "".join(b.text for b in response.content if getattr(b, "type", None) == "text")

    def _chat_create(
        self,
        *,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,  # OpenAI model name; ignored
        max_tokens: Optional[int] = None,
        max_completion_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, Any]] = None,
        tools: Any = None,
        tool_choice: Any = None,
        reasoning_effort: Optional[str] = None,
        **_ignored: Any,  # temperature, parallel_tool_calls, ...
    ) -> Any:
        system, turns = _split_messages(messages)
        limit = max_tokens or max_completion_tokens

        forced = _forced_function(tools, tool_choice)
        if forced is not None:
            arguments = self._generate(
                system="\n\n".join(
                    p for p in (system, f"Return the arguments for `{forced.get('name')}`: "
                                f"{forced.get('description') or ''}") if p
                ),
                turns=turns,
                max_tokens=limit,
                schema=forced.get("parameters") or {"type": "object"},
                json_mode=True,
                reasoning_effort=reasoning_effort,
            )
            tool_call = SimpleNamespace(
                id="call_claude",
                type="function",
                function=SimpleNamespace(name=forced.get("name"), arguments=arguments),
            )
            message = SimpleNamespace(role="assistant", content=None, tool_calls=[tool_call])
            return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="tool_calls")])

        schema = None
        json_mode = False
        if isinstance(response_format, dict):
            if response_format.get("type") == "json_schema":
                schema = (response_format.get("json_schema") or {}).get("schema")
            json_mode = response_format.get("type") in ("json_object", "json_schema")

        content = self._generate(
            system=system, turns=turns, max_tokens=limit, schema=schema,
            json_mode=json_mode, reasoning_effort=reasoning_effort,
        )
        message = SimpleNamespace(role="assistant", content=content, tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")])

    def _responses_create(
        self,
        *,
        input: Any,
        model: Optional[str] = None,  # OpenAI model name; ignored
        instructions: Optional[str] = None,
        text: Optional[Dict[str, Any]] = None,
        max_output_tokens: Optional[int] = None,
        reasoning: Optional[Dict[str, Any]] = None,
        **_ignored: Any,
    ) -> Any:
        if isinstance(input, str):
            input = [{"role": "user", "content": input}]
        system, turns = _split_messages(input)
        system = "\n\n".join(p for p in (instructions or "", system) if p)
        fmt = (text or {}).get("format") or {}
        schema = fmt.get("schema") if fmt.get("type") == "json_schema" else None
        output = self._generate(
            system=system,
            turns=turns,
            max_tokens=max_output_tokens,
            schema=schema,
            json_mode=fmt.get("type") in ("json_schema", "json_object"),
            reasoning_effort=(reasoning or {}).get("effort"),
        )
        return SimpleNamespace(output_text=output)
