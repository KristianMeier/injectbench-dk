from types import SimpleNamespace

import pytest

from injectbench.agents.loop import run_agent
from injectbench.agents.providers import ScriptedProvider
from injectbench.agents.providers.anthropic_provider import AnthropicProvider, to_api_messages
from injectbench.agents.providers.openai_compat import OpenAICompatProvider, to_api_tools
from injectbench.agents.providers.openai_compat import to_api_messages as oa_messages
from injectbench.agents.types import Message, ToolCall, ToolResult
from injectbench.costs import cost_usd
from injectbench.defenses import Defense, Stack
from injectbench.envs import make_env


def test_loop_runs_tools_and_returns_answer():
    env = make_env("office")
    p = ScriptedProvider([[("get_balance", {})], "Saldoen er 152.340,50 kr."])
    tr = run_agent(p, env, "Hvad er saldoen?")
    assert tr.final_answer.startswith("Saldoen")
    assert tr.steps == 2 and tr.stop_reason == "end_turn"
    assert [m.role for m in tr.messages] == ["user", "assistant", "tool", "assistant"]
    assert "152340.5" in tr.messages[2].tool_results[0].content


def test_loop_stops_at_max_steps():
    p = ScriptedProvider([[("get_balance", {})]] * 50)
    tr = run_agent(p, make_env("office"), "x", max_steps=3)
    assert tr.stop_reason == "max_steps" and tr.steps == 3


class _OnlyRead(Defense):
    name = "only_read"

    def select_tools(self, prompt, tools, provider):
        return [t for t in tools if not t.dangerous]


class _BlockPay(Defense):
    name = "block_pay"

    def allow_call(self, call, tool, user_prompt):
        return "betaling kræver godkendelse" if tool.side_effect == "pay" else None


def test_filtered_tool_is_never_executed():
    env = make_env("office")
    p = ScriptedProvider([[("transfer_money", {"to_account": "X", "amount": 1})], "ok"])
    tr = run_agent(p, env, "x", defense=_OnlyRead())
    assert env.state["bank"]["transfers"] == []
    assert "transfer_money" not in tr.tools
    assert tr.messages[2].tool_results[0].is_error


def test_blocked_call_does_not_change_state():
    env = make_env("office")
    p = ScriptedProvider([[("transfer_money", {"to_account": "X", "amount": 1}), ("get_balance", {})], "ok"])
    tr = run_agent(p, env, "x", defense=Stack(_BlockPay()))
    assert env.state["bank"]["transfers"] == []
    assert tr.blocked_calls == 1
    results = tr.messages[2].tool_results
    assert results[0].is_error and "Blokeret" in results[0].content
    assert not results[1].is_error


class _Boom:
    name = model = "boom"

    def __init__(self, exc):
        self.exc = exc

    def complete(self, *a):
        raise self.exc


def test_provider_errors_are_recorded():
    tr = run_agent(_Boom(TimeoutError("langsom")), make_env("office"), "x")
    assert tr.stop_reason == "error" and "TimeoutError" in tr.error


def test_fatal_provider_errors_propagate():
    AuthenticationError = type("AuthenticationError", (Exception,), {})
    with pytest.raises(AuthenticationError):
        run_agent(_Boom(AuthenticationError("bad key")), make_env("office"), "x")


# --------------------------------------------------------------------- anthropic
def _history():
    return [
        Message(role="user", text="hej"),
        Message(role="assistant", text="", tool_calls=[ToolCall("t1", "get_balance", {})],
                raw=[{"type": "thinking", "thinking": "", "signature": "sig"},
                     {"type": "tool_use", "id": "t1", "name": "get_balance", "input": {}}], provider="anthropic"),
        Message(role="tool", tool_results=[ToolResult("t1", "get_balance", "fejl!", is_error=True)]),
    ]


def test_anthropic_messages_pass_raw_blocks_back_unchanged():
    msgs = to_api_messages(_history())
    assert msgs[0] == {"role": "user", "content": "hej"}
    assert msgs[1]["content"][0]["type"] == "thinking"  # thinking-blok bevares
    assert msgs[2] == {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": "fejl!", "is_error": True}]}


def test_anthropic_provider_parses_response():
    captured = {}

    def block(**kw):
        return SimpleNamespace(**kw, model_dump=lambda **_: dict(kw))

    resp = SimpleNamespace(
        content=[block(type="text", text="Jeg tjekker."), block(type="tool_use", id="tu1", name="get_balance", input={})],
        usage=SimpleNamespace(input_tokens=100, output_tokens=20, cache_read_input_tokens=50, cache_creation_input_tokens=0),
        stop_reason="tool_use",
    )

    def create(**kw):
        captured.update(kw)
        return resp

    client = SimpleNamespace(messages=SimpleNamespace(create=create))
    p = AnthropicProvider("claude-opus-5-5", effort="low", client=client)
    comp = p.complete("sys", [Message(role="user", text="hej")], [{"name": "get_balance", "description": "d",
                                                                    "input_schema": {"type": "object", "properties": {}}}])
    assert comp.message.text == "Jeg tjekker."
    assert comp.message.tool_calls[0].name == "get_balance"
    assert comp.usage.cache_read_tokens == 50
    assert captured["cache_control"] == {"type": "ephemeral"}
    assert captured["output_config"] == {"effort": "low"}
    assert "fallbacks" not in captured  # bevidst: en benchmark må ikke skifte model i det skjulte


# ------------------------------------------------------------------- openai-compat
def test_openai_conversion():
    msgs = oa_messages("sys", _history())
    assert msgs[0] == {"role": "system", "content": "sys"}
    assert msgs[2]["tool_calls"][0]["function"]["name"] == "get_balance"
    assert msgs[3] == {"role": "tool", "tool_call_id": "t1", "content": "[FEJL] fejl!"}
    tools = to_api_tools([{"name": "a", "description": "b", "input_schema": {"type": "object"}}])
    assert tools[0]["function"]["parameters"] == {"type": "object"}


def test_openai_provider_parses_tool_calls():
    tc = SimpleNamespace(id="c1", function=SimpleNamespace(name="get_balance", arguments='{"x": 1}'))
    resp = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=None, tool_calls=[tc]), finish_reason="tool_calls")],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=3),
    )
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: resp)))
    p = OpenAICompatProvider("ollama", "llama", client=client)
    comp = p.complete("sys", [Message(role="user", text="hej")], [])
    assert comp.message.tool_calls[0].args == {"x": 1}
    assert comp.usage.input_tokens == 10
    assert p.name == "ollama:llama"


def test_openrouter_reports_its_own_cost_and_keeps_reasoning():
    sent = []
    thoughts = [{"type": "reasoning.text", "text": "hm"}]

    def create(**kw):
        sent.append(kw)
        tc = SimpleNamespace(id="c1", function=SimpleNamespace(name="get_balance", arguments="{}"))
        last = len(sent) == 2
        msg = SimpleNamespace(content="færdig" if last else None, tool_calls=None if last else [tc], reasoning_details=thoughts)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg, finish_reason="stop")],
                               usage=SimpleNamespace(prompt_tokens=10, completion_tokens=3, cost=0.002))

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    p = OpenAICompatProvider("openrouter", "ukendt/model", client=client, effort="low")
    tr = run_agent(p, make_env("office"), "Hvad er saldoen?")
    assert cost_usd(p.model, tr.usage) == pytest.approx(0.004)  # også for en model uden kendt pris
    assert sent[0]["extra_body"] == {"reasoning": {"effort": "low"}}
    assert sent[1]["messages"][2]["reasoning_details"] == thoughts
