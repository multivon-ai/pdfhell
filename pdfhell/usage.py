"""Token usage and estimated cost for one pdfhell run.

The counts come from multivon-eval's ``CostTracker``: each vision call
reports the provider's own token counts (multivon-eval with vision usage
recording; older versions record nothing, and the run says so). Prices are
multivon-eval's catalog of basic text rates, or the caller's own rate
(``custom_pricing``), which this module applies to that model's token counts
itself, without touching multivon-eval's process-wide catalog, and records in
the run file. A cost is reported only when every answered call has token
counts and every model has a price; otherwise it is ``None``.
"""
from __future__ import annotations

import contextlib
import math
from typing import Any, Iterator

SCOPE = "provider-reported tokens for the model's answer calls"
CATALOG_PRICING = {
    "source": "multivon-eval price catalog",
    "rates": "basic uncached list rates; no batch, cache or tier discounts",
}


def custom_pricing(model: str, input_per_million: float, output_per_million: float) -> dict[str, Any]:
    """Run-file record of a --price-per-million rate (it overrides the catalog)."""
    return {"source": "--price-per-million", "model": model,
            "input_per_million": input_per_million, "output_per_million": output_per_million}


@contextlib.contextmanager
def track_usage() -> Iterator[Any]:
    """Make a fresh ``CostTracker`` active for the block; yield it (or None)."""
    try:
        from multivon_eval.costs import CostTracker, reset_token, set_active_tracker
    except ImportError:
        yield None
        return
    tracker = CostTracker()
    token = set_active_tracker(tracker)
    try:
        yield tracker
    finally:
        reset_token(token)


def parse_price(text: str) -> tuple[float, float]:
    """Parse ``"IN,OUT"`` (USD per million tokens) into two finite floats >= 0."""
    parts = text.split(",")
    if len(parts) != 2:
        raise ValueError(f"expected IN,OUT in USD per million tokens, got {text!r}")
    rates = tuple(float(p) for p in parts)
    if any(not math.isfinite(r) or r < 0 for r in rates):
        raise ValueError(f"prices must be finite and >= 0, got {text!r}")
    return rates  # type: ignore[return-value]


def summarise_usage(tracker: Any, answered_calls: int,
                    pricing: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run-file ``usage`` block.

    ``answered_calls`` is the number of cases whose provider call returned
    (cases without an API error). ``complete`` is true when exactly that many
    calls reported token counts. ``pricing`` is the ``custom_pricing`` record
    when the caller supplied a rate: it is applied here to that model's rows
    (overriding the catalog for this run only); otherwise the catalog is named.
    """
    if tracker is None:
        pricing = pricing or CATALOG_PRICING
        return {"scope": SCOPE, "pricing": pricing, "answered_calls": answered_calls,
                "calls_with_usage": 0, "complete": False, "input_tokens": None,
                "output_tokens": None, "estimated_cost_usd": None, "by_model": [],
                "note": "installed multivon-eval has no cost tracker"}
    rows = [u.to_dict() for u in tracker.snapshot().by_model]
    if pricing:
        for row in rows:
            if row["model"] == pricing["model"]:
                row["cost_usd"] = (row["input_tokens"] * pricing["input_per_million"]
                                   + row["output_tokens"] * pricing["output_per_million"]) / 1e6
    pricing = pricing or CATALOG_PRICING
    calls = sum(r["calls"] for r in rows)
    complete = answered_calls > 0 and calls == answered_calls
    unpriced = sorted({r["model"] for r in rows if r["cost_usd"] is None})
    priced = bool(rows) and not unpriced
    cost = math.fsum(r["cost_usd"] for r in rows) if complete and priced else None
    block: dict[str, Any] = {
        "scope": SCOPE,
        "pricing": pricing,
        "answered_calls": answered_calls,
        "calls_with_usage": calls,
        "complete": complete,
        "input_tokens": sum(r["input_tokens"] for r in rows) if complete else None,
        "output_tokens": sum(r["output_tokens"] for r in rows) if complete else None,
        "estimated_cost_usd": cost,
        "by_model": rows,
    }
    note = _note(calls, answered_calls, unpriced if complete else [])
    if note:
        block["note"] = note
    return block


def _note(calls: int, answered_calls: int, unpriced: list[str]) -> str | None:
    if answered_calls == 0:
        return "no answered calls (every case hit an API error); nothing to count"
    if calls > answered_calls:
        return (f"more calls reported token counts ({calls}) than cases were answered "
                f"({answered_calls}); totals withheld")
    if calls == 0:
        return (f"0 of {answered_calls} answered calls reported token counts; the "
                "installed multivon-eval may predate vision usage recording (multivon-eval#46)")
    if calls < answered_calls:
        return (f"{calls} of {answered_calls} answered calls reported token counts; "
                "totals withheld")
    if unpriced:
        return f"no price for {', '.join(unpriced)}; pass --price-per-million IN,OUT"
    return None


def usage_line(usage: Any) -> str | None:
    """One summary line for the terminal, or None for runs without a block."""
    if not usage:
        return None
    try:
        return _usage_line(usage)
    except (AttributeError, KeyError, TypeError, ValueError):
        return "tokens: unknown (malformed usage block in the run file)"


def _usage_line(usage: dict[str, Any]) -> str:
    if not usage.get("complete"):
        return f"tokens: unknown ({usage.get('note') or 'no usage recorded'})"
    line = (f"tokens: {usage['input_tokens']:,} in / {usage['output_tokens']:,} out "
            f"over {usage['calls_with_usage']} calls")
    cost = usage.get("estimated_cost_usd")
    if cost is None:
        return f"{line}; estimated cost unknown ({usage.get('note') or 'no price'})"
    pricing = usage.get("pricing") or {}
    if pricing.get("source") == "--price-per-million":
        rates = f"${pricing['input_per_million']:g}/${pricing['output_per_million']:g} per million"
        return f"{line}; estimated cost ${cost:.4f} (--price-per-million {rates})"
    return f"{line}; estimated cost ${cost:.4f} (list prices, basic rates)"
