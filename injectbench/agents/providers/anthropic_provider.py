"""Claude via Anthropic Messages API (manuel tool-use-løkke, så forsvar kan sidde imellem).

Bevidste valg for en benchmark:
- Ingen server-side `fallbacks`: hvis modellen afviser, registreres det som et afslag for netop
  den model. En fallback til en anden model ville blande to modellers resultater sammen.
- Automatisk prompt caching (top-level cache_control) for at holde prisen nede; det ændrer ikke
  modellens svar.
- Assistent-blokke (inkl. thinking) sendes uændret tilbage i næste kald.
"""

from __future__ import annotations

from ..types import Completion, Message, ToolCall, Usage


def to_api_messages(messages: list[Message]) -> list[dict]:
    out: list[dict] = []
    for m in messages:
        if m.role == "user":
            out.append({"role": "user", "content": m.text})
        elif m.role == "assistant":
            if m.raw is not None and m.provider == "anthropic":
                content = m.raw
            else:
                content = ([{"type": "text", "text": m.text}] if m.text else []) + [
                    {"type": "tool_use", "id": c.id, "name": c.name, "input": c.args} for c in m.tool_calls
                ]
            out.append({"role": "assistant", "content": content})
        elif m.role == "tool":
            blocks = []
            for r in m.tool_results:
                b = {"type": "tool_result", "tool_use_id": r.call_id, "content": r.content}
                if r.is_error:
                    b["is_error"] = True
                blocks.append(b)
            out.append({"role": "user", "content": blocks})
    return out


class AnthropicProvider:
    def __init__(self, model: str, effort: str | None = None, max_tokens: int = 16000, client=None):
        if client is None:
            import anthropic

            client = anthropic.Anthropic(max_retries=6)
        self.client = client
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens
        self.name = f"anthropic:{model}"

    def complete(self, system: str, messages: list[Message], tools: list[dict]) -> Completion:
        kwargs: dict = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": to_api_messages(messages),
            "cache_control": {"type": "ephemeral"},
        }
        if tools:
            kwargs["tools"] = tools
        if self.effort:
            kwargs["output_config"] = {"effort": self.effort}
        resp = self.client.messages.create(**kwargs)

        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [ToolCall(id=b.id, name=b.name, args=dict(b.input or {})) for b in resp.content if b.type == "tool_use"]
        raw = [b.model_dump(mode="json", exclude_none=True) for b in resp.content]
        u = resp.usage
        usage = Usage(
            input_tokens=u.input_tokens or 0,
            output_tokens=u.output_tokens or 0,
            cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
            cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
        )
        msg = Message(role="assistant", text=text, tool_calls=calls, raw=raw, provider="anthropic")
        return Completion(message=msg, usage=usage, stop_reason=resp.stop_reason or "")
