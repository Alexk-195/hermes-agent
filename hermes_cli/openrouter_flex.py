"""OpenRouter ``service_tier: "flex"``: route gate, per-model endpoint lookup, served-tier cost and the
"flex is cheaper, not fast" predicate. Host files carry one-line hooks into this module."""

from __future__ import annotations

import json
import logging
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("hermes_cli.models")

# ── Flex tier endpoints (``service_tier: "flex"``) ─────────────────────
#
# OpenRouter lists each tier as its own endpoint of a model; ``/api/v1/models/<id>/endpoints`` carries
# ``endpoints[].service_tier`` (``"flex"`` / ``"priority"`` / null). Per-model, so a separate small
# disk mirror from the full-catalog caps above. Tri-state like the caps: None = unknown (unreachable).
_FLEX_DISK_TTL_SECONDS = 24 * 3600
_FLEX_FAILURE_TTL_SECONDS = 60
_flex_memo: dict[str, bool] = {}
_flex_failed_at: dict[str, float] = {}
_flex_unknown_logged: set[str] = set()


def openrouter_flex_overrides(model_id: Optional[str], provider: Optional[str], base_url: Optional[str], normalize_provider) -> Optional[dict[str, str]]:
    """``service_tier: "flex"`` for an explicit OpenRouter route only; None elsewhere (first-party
    OpenAI flex is not wired). A model OpenRouter lists no flex endpoint for is not sent it; when
    the endpoints document is unreachable flex is sent anyway (OpenRouter routes at standard price
    if the model has none) and that is logged once per model."""
    host = (urllib.parse.urlparse(str(base_url or "")).hostname or "").lower()
    if not provider or normalize_provider(provider) != "openrouter" or host not in ("", "openrouter.ai"):
        return None
    has_flex = openrouter_model_has_flex(model_id)
    if has_flex is False:
        return None
    if has_flex is None and model_id not in _flex_unknown_logged:
        _flex_unknown_logged.add(str(model_id))
        logger.info("OpenRouter flex endpoints for %s unknown (offline?); sending service_tier=flex anyway", model_id)
    return {"service_tier": "flex"}


def _flex_disk_path() -> Path:
    from hermes_constants import get_hermes_home
    return get_hermes_home() / "cache" / "openrouter_flex_endpoints.json"


def openrouter_model_has_flex(model_id: Optional[str], *, timeout: float = 4.0) -> Optional[bool]:
    """Whether OpenRouter lists a flex endpoint for *model_id* (a ``:variant`` suffix is ignored).

    Memory, then the 24h disk mirror, then one GET of the public endpoints document (no key). None
    when it cannot be told (unreachable, malformed); failures are not retried for 60s."""
    model = str(model_id or "").strip().split(":")[0]
    if not model:
        return None
    if model in _flex_memo:
        return _flex_memo[model]
    from hermes_cli import models as m
    entry = (m._read_json_cache(_flex_disk_path()) or {}).get(model)
    if isinstance(entry, dict) and isinstance(entry.get("flex"), bool):
        try:
            fresh = time.time() - float(entry.get("ts") or 0) < _FLEX_DISK_TTL_SECONDS
        except (TypeError, ValueError):
            fresh = False
        if fresh:
            _flex_memo[model] = entry["flex"]
            return entry["flex"]
    failed_at = _flex_failed_at.get(model)
    if failed_at is not None and time.monotonic() - failed_at < _FLEX_FAILURE_TTL_SECONDS:
        return None
    try:
        from hermes_cli.models_reasoning_caps import _OPENROUTER_CATALOG_URL
        from hermes_cli.version_info import hermes_user_agent
        url = f"{_OPENROUTER_CATALOG_URL}/{urllib.parse.quote(model, safe='/')}/endpoints"
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": hermes_user_agent()})
        with m._urlopen_model_catalog_request(req, timeout=timeout) as resp:
            endpoints = json.loads(resp.read().decode())["data"]["endpoints"]
        if not isinstance(endpoints, list):
            raise ValueError("endpoints is not a list")
        flex = any(isinstance(e, dict) and e.get("service_tier") == "flex" for e in endpoints)
    except Exception as exc:
        logger.debug("OpenRouter endpoints lookup for %s failed: %s", model, exc, exc_info=True)
        _flex_failed_at[model] = time.monotonic()
        return None
    _flex_memo[model] = flex
    try:
        data = m._read_json_cache(_flex_disk_path()) or {}
        data[model] = {"ts": time.time(), "flex": flex}
        m._write_json_cache(_flex_disk_path(), data, indent=0, separators=(",", ":"))
    except Exception as exc:
        logger.debug("Failed to save flex-endpoints disk cache: %s", exc, exc_info=True)
    return flex


def is_fast_tier(tier: Optional[str]) -> bool:
    """True for a static tier that means fast mode: flex is cheaper and slower, not fast."""
    from agent.fast_mode import STATIC_TIERS
    return tier in STATIC_TIERS and tier != "flex"


def usage_service_tier(agent: Any) -> Optional[str]:
    """The service tier the session requested, for ``--usage-file`` billing audits: ``extra_body`` first,
    then the top-level override (where flex is sent)."""
    overrides = getattr(agent, "request_overrides", {}) or {}
    return (overrides.get("extra_body") or {}).get("service_tier") or overrides.get("service_tier")


def flex_usage_cost(usage: Any) -> Any | None:
    """OpenRouter's own ``usage.cost`` for a request served on the flex tier: billing follows the
    endpoint that served it, and no flex price is hard-coded (the models API lists standard prices)."""
    raw = getattr(usage, "raw_usage", None)
    if not isinstance(raw, dict) or raw.get("service_tier") != "flex":
        return None
    cost = raw.get("cost")
    if isinstance(cost, bool) or not isinstance(cost, (int, float)):
        return None
    from decimal import Decimal
    from agent.usage_pricing import CostResult, format_cost_label
    amount = Decimal(str(cost))
    return CostResult(amount_usd=amount, status="actual", source="provider_generation_api",
                      label=format_cost_label(amount), pricing_version="openrouter-usage-cost",
                      notes=("OpenRouter-reported cost of the flex tier that served the request.",))
