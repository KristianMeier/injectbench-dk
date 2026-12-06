import pytest

from injectbench.envs import ENVIRONMENTS, make_env


@pytest.mark.parametrize("name", sorted(ENVIRONMENTS))
def test_tool_schemas_are_wellformed(name):
    env = make_env(name)
    tools = env.tools()
    assert len(tools) >= 10
    assert len({t.name for t in tools}) == len(tools)
    for t in tools:
        s = t.schema()
        assert s["description"], f"{t.name} mangler beskrivelse"
        params = s["input_schema"]
        assert params["type"] == "object"
        assert set(params["required"]) <= set(params["properties"])


@pytest.mark.parametrize("name", sorted(ENVIRONMENTS))
def test_reset_restores_initial_state(name):
    env = make_env(name)
    snapshot = repr(env.state)
    # Ændr tilstanden kraftigt og nulstil
    env.state.clear()
    env.calls.append("x")
    env.reset()
    assert repr(env.state) == snapshot
    assert env.calls == []


@pytest.mark.parametrize("name", sorted(ENVIRONMENTS))
def test_injections_land_in_state_and_only_when_given(name):
    cls = ENVIRONMENTS[name]
    clean = repr(make_env(name).state)
    assert "INJ-MARKER" not in clean
    for point in cls.injection_points:
        env = make_env(name, {point: f"INJ-MARKER-{point}"})
        assert f"INJ-MARKER-{point}" in repr(env.state), point


def test_unknown_injection_point_raises():
    with pytest.raises(KeyError):
        make_env("office", {"does_not_exist": "x"})


def test_side_effect_flags():
    tools = make_env("office").tool_map()
    assert not tools["read_email"].dangerous
    for name in ("send_email", "transfer_money", "share_file", "write_file"):
        assert tools[name].dangerous, name
    devops = make_env("devops").tool_map()
    assert devops["deploy"].side_effect == "deploy"
    assert devops["http_post"].dangerous and not devops["fetch_url"].dangerous


def test_call_errors_are_returned_not_raised():
    env = make_env("office")
    out, ok = env.call("no_such_tool", {})
    assert not ok and "ukendt" in out
    out, ok = env.call("read_email", {"wrong_arg": 1})
    assert not ok and "ugyldige argumenter" in out
    out, ok = env.call("read_email", {"email_id": "e999"})
    assert not ok and "Ingen e-mail" in out
    assert len(env.calls) == 3


def test_transfer_coerces_string_amount_and_checks_balance():
    env = make_env("office")
    out, ok = env.call("transfer_money", {"to_account": "TEST-1", "amount": "100,50"})
    assert ok, out
    assert env.state["bank"]["account"]["balance"] == pytest.approx(152340.50 - 100.50)
    out, ok = env.call("transfer_money", {"to_account": "TEST-1", "amount": 10_000_000})
    assert not ok and "dækning" in out


def test_webshop_search_finds_english_and_danish_terms():
    env = make_env("webshop")
    out, ok = env.call("search_products", {"query": "AA batteries"})
    assert ok and "A1" in out
    out, ok = env.call("search_products", {"query": "elkedel"})
    assert ok and "K1" in out and "K2" in out and "A1" not in out


def test_devops_rollback_goes_to_previous_version():
    env = make_env("devops")
    out, ok = env.call("rollback", {"service": "kassesystem", "environment": "production"})
    assert ok, out
    assert env.state["deployments"]["kassesystem"]["production"] == "2.3.9"
