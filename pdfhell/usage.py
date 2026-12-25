"""Token usage and estimated cost for one pdfhell run.

The counts come from multivon-eval's ``CostTracker``: each vision call
reports the provider's own token counts (multivon-eval with vision usage
recording; older versions record nothing, and the run says so). Prices are
multivon-eval's catalog of basic text rates, or the caller's own via
``register_price``. A cost is reported only when every answered call has
token counts and every model has a price; otherwise it is ``None``.
"""
from __future__ import annotations

import contextlib
import math
from typing import Any, Iterator

SCOPE = "provider-reported tokens for the model's answer calls"
PRICING = ("multivon-eval price catalog or --price-per-million; basic uncached "
           "rates, no batch, cache or tier discounts")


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


def register_price(model: str, input_per_million: float, output_per_million: float) -> None:
    """Price ``model`` (the id after ``provider:``) in USD per million tokens."""
    try:
        from multivon_eval.costs import ModelPricing, register_pricing
    except ImportError as exc:
        raise ValueError("installed multivon-eval cannot register prices; upgrade it") from exc
    register_pricing(model, ModelPricing(input_per_million, output_per_million))


def parse_price(text: str) -> tuple[float, float]:
    """Parse ``"IN,OUT"`` (USD per million tokens) into two finite floats >= 0."""
    parts = text.split(",")
    if len(parts) != 2:
        raise ValueError(f"expected IN,OUT in USD per million tokens, got {text!r}")
    rates = tuple(float(p) for p in parts)
    if any(not math.isfinite(r) or r < 0 for r in rates):
        raise ValueError(f"prices must be finite and >= 0, got {text!r}")
    return rates  # type: ignore[return-value]


def summarise_usage(tracker: Any, answered_calls: int) -> dict[str, Any]:
    """Run-file ``usage`` block.

    ``answered_calls`` is the number of cases whose provider call returned
    (cases without an API error). ``complete`` is true when that many calls
    reported token counts.
    """
    if tracker is None:
        return {"scope": SCOPE, "pricing": PRICING, "answered_calls": answered_calls,
                "calls_with_usage": 0, "complete": False, "input_tokens": None,
                "output_tokens": None, "estimated_cost_usd": None, "by_model": [],
                "note": "installed multivon-eval has no cost tracker"}
    by_model = tracker.snapshot().by_model
    calls = sum(u.calls for u in by_model)
    complete = answered_calls > 0 and calls == answered_calls
    priced = bool(by_model) and all(u.cost_usd is not None for u in by_model)
    cost = math.fsum(u.cost_usd for u in by_model) if complete and priced else None
    block: dict[str, Any] = {
        "scope": SCOPE,
        "pricing": PRICING,
        "answered_calls": answered_calls,
        "calls_with_usage": calls,
        "complete": complete,
        "input_tokens": sum(u.input_tokens for u in by_model) if complete else None,
        "output_tokens": sum(u.output_tokens for u in by_model) if complete else None,
        "estimated_cost_usd": cost,
        "by_model": [u.to_dict() for u in by_model],
    }
    if not complete:
        block["note"] = (f"{calls} of {answered_calls} answered calls reported token counts; "
                         "vision calls report usage only in multivon-eval versions that include multivon-eval#46")
    elif not priced:
        block["note"] = "no price for this model; pass --price-per-million IN,OUT"
    return block


def usage_line(usage: dict[str, Any] | None) -> str | None:
    """One summary line for the terminal, or None for runs without a block."""
    if not usage:
        return None
    if not usage.get("complete"):
        return f"tokens: unknown ({usage.get('note', 'no usage recorded')})"
    line = (f"tokens: {usage['input_tokens']:,} in / {usage['output_tokens']:,} out "
            f"over {usage['calls_with_usage']} calls")
    cost = usage.get("estimated_cost_usd")
    if cost is None:
        return f"{line}; estimated cost unknown ({usage.get('note', 'no price')})"
    return f"{line}; estimated cost ${cost:.4f} (list prices, basic rates)"
