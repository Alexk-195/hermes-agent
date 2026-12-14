"""User-added models for the OpenRouter picker: ``openrouter.extra_models`` in config.yaml.

The curated picker list (remote manifest filtered by OpenRouter's live catalog) never lists a model the
manifest does not name. ``openrouter.extra_models`` is a list of model ids appended to it, after the
live filter and after the disk snapshot, so a freshly added id shows at once. Host files carry a
one-line hook into this module."""

from __future__ import annotations

import functools
import logging
from typing import Any, Callable

logger = logging.getLogger("hermes_cli.models")

EXTRA_DESCRIPTION = "custom model"


def configured_extra_models() -> list[str]:
    """Ids from ``openrouter.extra_models`` (a list of strings; anything else is ignored)."""
    try:
        from hermes_cli.config import load_config
        raw = ((load_config() or {}).get("openrouter") or {}).get("extra_models")
    except Exception:
        logger.debug("openrouter.extra_models unreadable; none added", exc_info=True)
        return []
    if not isinstance(raw, (list, tuple)):
        return []
    return [mid for item in raw if isinstance(item, str) and (mid := item.strip())]


def with_extra_models(rows: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """``rows`` plus the configured extra ids it does not already list (order kept, extras last)."""
    seen = {mid for mid, _ in rows}
    extras = [(mid, EXTRA_DESCRIPTION) for mid in dict.fromkeys(configured_extra_models()) if mid not in seen]
    return list(rows) + extras if extras else list(rows)


def adds_extra_models(fetch: Callable[..., list[tuple[str, str]]]) -> Callable[..., list[tuple[str, str]]]:
    """Decorator for ``fetch_openrouter_models``: every return path gets the extras."""
    @functools.wraps(fetch)
    def wrapper(*args: Any, **kwargs: Any) -> list[tuple[str, str]]:
        return with_extra_models(fetch(*args, **kwargs))
    return wrapper
