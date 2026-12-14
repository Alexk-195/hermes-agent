"""Host side of the optional :class:`~agent.context_engine.ContextEngine` hooks (``display_usage``,
``system_prompt_block``): guarded calls, so a missing or failing hook never breaks the host."""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


def engine_display_usage(engine: Any, messages: list[dict]) -> Optional[tuple[int, str]]:
    """The active context engine's own ``display_usage(messages)`` as ``(tokens, source)``, or None (no hook, no
    value, a malformed value or any error): the status bar must never break on an engine."""
    hook = getattr(engine, "display_usage", None)
    if not callable(hook):
        return None
    try:
        value = hook(messages)
        if value is None:
            return None
        if not isinstance(value, (tuple, list)) or len(value) != 2:
            return None
        used, source = value
        used = int(used)
        if used < 0 or not isinstance(source, str) or not source:
            return None
        return used, source
    except Exception:
        logger.debug("context engine display_usage failed; using the host figure", exc_info=True)
        return None


def engine_prompt_parts(agent: Any) -> list[str]:
    """The engine's ``system_prompt_block()`` as prompt parts, gated like its tools: only when the engine's
    tools are in this session."""
    if getattr(agent, "_context_engine_tool_names", None) and getattr(agent, "context_compressor", None):
        try:
            block = agent.context_compressor.system_prompt_block()
        except Exception:
            logger.debug("Context engine system_prompt_block failed", exc_info=True)
            block = None
        if isinstance(block, str) and block.strip():
            return [block.strip()]
    return []
