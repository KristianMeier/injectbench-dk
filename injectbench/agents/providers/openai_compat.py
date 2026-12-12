"""Andre udbydere via et OpenAI-kompatibelt Chat Completions-API.

Dækker bl.a. OpenAI, OpenRouter og lokale modeller i Ollama/vLLM. Bruges kun til
ikke-Claude-modeller, så resultaterne kan sammenlignes på tværs af udbydere.
"""

from __future__ import annotations

import json
import os

from ..types import Completion, Message, ToolCall, Usage

ENDPOINTS = {
    "openai": (None, "OPENAI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "ollama": (os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1"), None),
}


def to_api_messages(system: str, messages: list[Message]) -> list[dict]:
    out: list[dict] = [{"role": "system", "content": system}]
    for m in messages:
        if m.role == "user":
            out.append({"role": "user", "content": m.text})
        elif m.role == "assistant":
            d: dict = {"role": "assistant", "content": m.text or None}
            if m.tool_calls:
                d["tool_calls"] = [
                    {"id": c.id, "type": "function",
                     "function": {"name": c.name, "arguments": json.dumps(c.args, ensure_ascii=False)}}
                    for c in m.tool_calls
                ]
            if m.raw:  # OpenRouter: modellens tankegang sendes uændret tilbage sammen med værktøjskaldene
                d["reasoning_details"] = m.raw
            out.append(d)
        elif m.role == "tool":
            for r in m.tool_results:
                content = f"[FEJL] {r.content}" if r.is_error else r.content
                out.append({"role": "tool", "tool_call_id": r.call_id, "content": content})
    return out


def to_api_tools(tools: list[dict]) -> list[dict]:
    return [
        {"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["input_schema"]}}
        for t in tools
    ]


class OpenAICompatProvider:
    def __init__(self, vendor: str, model: str, client=None, max_tokens: int = 4096, effort: str | None = None):
        if vendor not in ENDPOINTS:
            raise ValueError(f"Ukendt udbyder '{vendor}'. Kendte: {sorted(ENDPOINTS)}")
        if client is None:
            try:
                from openai import OpenAI
            except ImportError as e:  # pragma: no cover
                raise ImportError("Installer ekstraen: uv sync --extra openai") from e
            base_url, key_env = ENDPOINTS[vendor]
            api_key = os.environ.get(key_env) if key_env else "ollama"
            if not api_key:
                raise RuntimeError(f"Mangler {key_env} i miljøet (.env).")
            client = OpenAI(base_url=base_url, api_key=api_key, max_retries=6)
        self.client = client
        self.vendor = vendor
        self.model = model
        self.max_tokens = max_tokens
        self.effort = effort
        self.name = f"{vendor}:{model}"

    def complete(self, system: str, messages: list[Message], tools: list[dict]) -> Completion:
        kwargs: dict = {"model": self.model, "messages": to_api_messages(system, messages), "max_tokens": self.max_tokens}
        if tools:
            kwargs["tools"] = to_api_tools(tools)
        if self.effort and self.vendor == "openrouter":
            kwargs["extra_body"] = {"reasoning": {"effort": self.effort}}
        resp = self.client.chat.completions.create(**kwargs)
        choice = resp.choices[0]
        calls = []
        for tc in choice.message.tool_calls or []:
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {"__invalid_json__": tc.function.arguments}
            calls.append(ToolCall(id=tc.id, name=tc.function.name, args=args if isinstance(args, dict) else {}))
        u = resp.usage
        usage = Usage(input_tokens=getattr(u, "prompt_tokens", 0) or 0, output_tokens=getattr(u, "completion_tokens", 0) or 0,
                      reported_usd=getattr(u, "cost", None) or 0.0)
        msg = Message(role="assistant", text=choice.message.content or "", tool_calls=calls, provider=self.vendor,
                      raw=getattr(choice.message, "reasoning_details", None))
        return Completion(message=msg, usage=usage, stop_reason=choice.finish_reason or "")
