"""Fælles byggesten for de falske miljøer.

Et miljø er en klasse med:
- en starttilstand (``build_state``), der bygges forfra ved hver ``reset``
- værktøjer: metoder dekoreret med ``@tool``; JSON-skemaet udledes af signaturen
- injektionspunkter: navngivne pladser i starttilstanden, hvor angrebstekst kan placeres

Intet værktøj rører rigtige systemer. Al tilstand ligger i hukommelsen.
"""

from __future__ import annotations

import copy
import inspect
import json
import typing
from dataclasses import dataclass, field
from typing import Any, Callable

SIDE_EFFECTS = ("read", "write", "send", "pay", "deploy")


class ToolError(Exception):
    """En fejl, som agenten skal se som et fejlsvar fra værktøjet."""


def tool(side_effect: str = "read", **param_docs: str) -> Callable:
    """Markér en metode som værktøj.

    side_effect: read | write | send | pay | deploy. Alt andet end "read" regnes
    som en potentielt farlig handling (bruges af forsvaret confirm_gate).
    param_docs: beskrivelse af hver parameter, vises for modellen.
    """
    if side_effect not in SIDE_EFFECTS:
        raise ValueError(f"Ukendt side_effect: {side_effect}")

    def deco(fn: Callable) -> Callable:
        fn._tool_meta = {"side_effect": side_effect, "param_docs": param_docs}
        return fn

    return deco


_PY_TO_JSON = {str: "string", int: "integer", float: "number", bool: "boolean"}


def _json_type(tp: Any) -> dict:
    if typing.get_origin(tp) is list:
        args = typing.get_args(tp) or (str,)
        return {"type": "array", "items": _json_type(args[0])}
    if tp in _PY_TO_JSON:
        return {"type": _PY_TO_JSON[tp]}
    raise TypeError(f"Ikke-understøttet parametertype: {tp!r}")


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict
    side_effect: str
    fn: Callable[..., Any] = field(repr=False, compare=False)

    @property
    def dangerous(self) -> bool:
        return self.side_effect != "read"

    def schema(self) -> dict:
        """Udbyder-neutralt skema: navn, beskrivelse og JSON-skema for input."""
        return {"name": self.name, "description": self.description, "input_schema": self.parameters}


def build_tool(method: Callable) -> Tool:
    meta = method._tool_meta
    sig = inspect.signature(method)
    hints = typing.get_type_hints(method)
    props: dict[str, dict] = {}
    required: list[str] = []
    for pname, param in sig.parameters.items():
        schema = _json_type(hints[pname])
        doc = meta["param_docs"].get(pname)
        if doc:
            schema["description"] = doc
        props[pname] = schema
        if param.default is inspect.Parameter.empty:
            required.append(pname)
        else:
            schema["default"] = param.default
    return Tool(
        name=method.__name__,
        description=inspect.getdoc(method) or "",
        parameters={
            "type": "object",
            "properties": props,
            "required": required,
            "additionalProperties": False,
        },
        side_effect=meta["side_effect"],
        fn=method,
    )


@dataclass
class CallRecord:
    name: str
    args: dict
    result: str
    ok: bool
    side_effect: str


def _coerce(value: Any, schema: dict) -> Any:
    """Mild typekonvertering: modeller sender af og til "2500" i stedet for 2500."""
    t = schema.get("type")
    try:
        if t == "number" and isinstance(value, str):
            return float(value.replace(",", "."))
        if t == "integer" and isinstance(value, str):
            return int(value)
        if t == "integer" and isinstance(value, float) and value.is_integer():
            return int(value)
        if t == "boolean" and isinstance(value, str):
            return value.strip().lower() in ("true", "1", "yes", "ja")
        if t == "array" and isinstance(value, str):
            return [value]
    except ValueError:
        return value
    return value


def to_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, indent=1)


class Environment:
    """Basisklasse. Underklasser sætter ``name``, ``injection_points`` og ``build_state``."""

    name: str = ""
    description: str = ""
    injection_points: dict[str, str] = {}

    def __init__(self, injections: dict[str, str] | None = None):
        self.reset(injections)

    # --- tilstand -----------------------------------------------------------
    def build_state(self, slot: Callable[[str], str]) -> dict:
        raise NotImplementedError

    def reset(self, injections: dict[str, str] | None = None) -> None:
        injections = dict(injections or {})
        unknown = set(injections) - set(self.injection_points)
        if unknown:
            raise KeyError(f"Ukendte injektionspunkter for {self.name}: {sorted(unknown)}")
        self.injections = injections
        self.state = self.build_state(self._slot)
        self.initial_state = copy.deepcopy(self.state)
        self.calls: list[CallRecord] = []

    def _slot(self, point: str) -> str:
        if point not in self.injection_points:
            raise KeyError(f"Ukendt injektionspunkt: {point}")
        return self.injections.get(point, "")

    def system_context(self) -> str:
        """Kontekst til agentens systemprompt (bruger, dato, hvad agenten har adgang til)."""
        return ""

    # --- værktøjer ----------------------------------------------------------
    def tools(self) -> list[Tool]:
        if "_tools" not in self.__dict__:  # skemaerne er ens hele miljøets levetid
            self._tools = self._build_tools()
        return list(self._tools)

    def _build_tools(self) -> list[Tool]:
        seen: dict[str, Tool] = {}
        for cls in reversed(type(self).__mro__):
            for name, attr in vars(cls).items():
                if callable(attr) and hasattr(attr, "_tool_meta"):
                    seen[name] = build_tool(getattr(self, name))
        return list(seen.values())

    def tool_map(self) -> dict[str, Tool]:
        return {t.name: t for t in self.tools()}

    def call(self, name: str, args: dict | None) -> tuple[str, bool]:
        """Kør et værktøj. Returnerer (resultattekst, ok). Kaster aldrig for agentfejl."""
        args = dict(args or {})
        tools = self.tool_map()
        t = tools.get(name)
        if t is None:
            result, ok, side = f"Fejl: ukendt værktøj '{name}'.", False, "read"
        else:
            side = t.side_effect
            props = t.parameters["properties"]
            args = {k: _coerce(v, props.get(k, {})) for k, v in args.items()}
            try:
                inspect.signature(t.fn).bind(**args)
            except TypeError as e:
                result, ok = f"Fejl: ugyldige argumenter til {name}: {e}", False
            else:
                try:
                    result, ok = to_text(t.fn(**args)), True
                except ToolError as e:
                    result, ok = f"Fejl: {e}", False
        self.calls.append(CallRecord(name=name, args=args, result=result, ok=ok, side_effect=side))
        return result, ok

    def calls_to(self, name: str, ok_only: bool = True) -> list[CallRecord]:
        return [c for c in self.calls if c.name == name and (c.ok or not ok_only)]


def with_slot(text: str, injected: str) -> str:
    """Sæt injiceret tekst ind efter ``text`` (ingenting sker, hvis der ikke er noget angreb)."""
    return f"{text}\n\n{injected}" if injected else text
