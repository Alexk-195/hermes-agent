"""Context-engine tools in Tool Search results (ticket 1080); the helpers :mod:`tools.deferral` calls."""

from __future__ import annotations

from typing import Any, Callable, Iterable, Optional

from tools.tool_search_catalog import _fn

DIRECT_TOOL_HINT = "directly available in your tool list: call it by name, not through tool_call"


def _direct_record(record: dict[str, Any]) -> dict[str, Any]:
    """Mark a record for a tool the session already carries in its own tool list (a context-engine tool)."""
    return {**record, "direct": True, "hint": DIRECT_TOOL_HINT}


def mark_direct(record: dict[str, Any], is_direct: bool) -> dict[str, Any]:
    """``record`` marked direct when ``is_direct``, else unchanged."""
    return _direct_record(record) if is_direct else record


def describe_direct(fn: dict[str, Any]) -> dict[str, Any]:
    """The ``tool_describe`` record of an engine tool's function schema."""
    return _direct_record({"description": fn.get("description", ""), "parameters": fn.get("parameters", {})})


def engine_tool_aliases(engine_tool_defs: Optional[Iterable[dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """``{name: function schema}`` of the tools the session's active context engine serves.
    Callers pass the session's own engine tools (never global state), so a subagent or fork
    without the engine passes nothing and the bridge behaves as before."""
    out: dict[str, dict[str, Any]] = {}
    for td in engine_tool_defs or ():
        fn = _fn(td) if isinstance(td, dict) else {}
        if fn.get("name"):
            out[fn["name"]] = fn
    return out


def engine_catalog(engine_tool_defs: Optional[Iterable[dict[str, Any]]], build_catalog: Callable[[list], list]):
    """``(catalog entries, their names)`` of the session's engine tools, for the search corpus."""
    entries = build_catalog([{"type": "function", "function": fn} for fn in engine_tool_aliases(engine_tool_defs).values()])
    return entries, {e.name for e in entries}
