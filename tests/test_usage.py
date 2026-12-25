"""Token usage and estimated cost in run files (backlog E26).

The vision call is replaced by a stand-in that reports fixed token counts
through multivon-eval's usage hook, as multivon-eval's own vision calls do.
Expected costs are worked out by hand from published list prices.
"""
from __future__ import annotations

import json

import pytest

from multivon_eval.costs import CostTracker
from pdfhell import runner as runner_mod
from pdfhell.cli import main
from pdfhell.usage import parse_price, summarise_usage, usage_line


def _record(provider, model, inp, out):
    from multivon_eval.judge import _record_usage
    _record_usage(provider=provider, model=model, input_tokens=inp, output_tokens=out)


@pytest.fixture
def cases(tmp_path):
    out = tmp_path / "cases"
    for seed in (1, 2, 3):
        main(["make", "--trap", "hidden_ocr_mismatch", "--seed", str(seed), "--out", str(out)])
    return out


def _run(tmp_path, cases, model, *extra):
    out = tmp_path / "run.json"
    code = main(["run", "--model", model, "--cases-dir", str(cases), "--workers", "2",
                 "--quiet", "--out", str(out), *extra])
    assert code == 0
    return json.loads(out.read_text())["usage"]


def test_run_file_records_tokens_and_cost_across_worker_threads(tmp_path, cases, monkeypatch, capsys):
    def fake_vision(*, judge, **kw):
        _record(judge.provider, judge.model, 1500, 40)
        return "no answer"

    monkeypatch.setattr(runner_mod, "call_vision", fake_vision)
    usage = _run(tmp_path, cases, "anthropic:claude-haiku-4-5")
    assert (usage["answered_calls"], usage["calls_with_usage"], usage["complete"]) == (3, 3, True)
    assert (usage["input_tokens"], usage["output_tokens"]) == (4500, 120)
    # claude-haiku-4-5 list price: $1 per million input, $5 per million output.
    assert usage["estimated_cost_usd"] == pytest.approx(4500 * 1 / 1e6 + 120 * 5 / 1e6)
    assert "tokens: 4,500 in / 120 out over 3 calls; estimated cost $0.0051" in capsys.readouterr().out


def test_price_flag_prices_a_model_missing_from_the_catalog(tmp_path, cases, monkeypatch):
    def fake_vision(*, judge, **kw):
        _record(judge.provider, judge.model, 2000, 500)
        return "no answer"

    monkeypatch.setattr(runner_mod, "call_vision", fake_vision)
    usage = _run(tmp_path, cases, "google:vision-test-model-a")
    assert usage["complete"] is True
    assert usage["estimated_cost_usd"] is None
    assert "--price-per-million" in usage["note"]

    usage = _run(tmp_path, cases, "google:vision-test-model-b", "--price-per-million", "0.30,2.50")
    assert usage["estimated_cost_usd"] == pytest.approx(6000 * 0.30 / 1e6 + 1500 * 2.50 / 1e6)


def test_calls_without_usage_leave_tokens_and_cost_unknown(tmp_path, cases, monkeypatch):
    monkeypatch.setattr(runner_mod, "call_vision", lambda **kw: "no answer")
    usage = _run(tmp_path, cases, "anthropic:claude-haiku-4-5")
    assert (usage["calls_with_usage"], usage["complete"]) == (0, False)
    assert usage["input_tokens"] is None and usage["estimated_cost_usd"] is None
    assert usage_line(usage).startswith("tokens: unknown (0 of 3 answered calls")


def test_api_errors_are_not_counted_as_answered(tmp_path, cases, monkeypatch):
    calls = iter(range(3))

    def fake_vision(*, judge, **kw):
        if next(calls) == 0:
            raise RuntimeError("provider rejected the call")
        _record(judge.provider, judge.model, 100, 10)
        return "no answer"

    monkeypatch.setattr(runner_mod, "call_vision", fake_vision)
    usage = _run(tmp_path, cases, "anthropic:claude-haiku-4-5")
    assert (usage["answered_calls"], usage["calls_with_usage"], usage["complete"]) == (2, 2, True)


def test_summary_sums_models_and_needs_every_price():
    tracker = CostTracker()
    tracker.record(provider="openai", model="gpt-4o", input_tokens=1_000_000, output_tokens=100_000)
    tracker.record(provider="openai", model="gpt-4o-mini", input_tokens=2_000_000, output_tokens=0)
    usage = summarise_usage(tracker, answered_calls=2)
    # gpt-4o $2.50/$10, gpt-4o-mini $0.15/$0.60 per million.
    assert usage["estimated_cost_usd"] == pytest.approx(2.50 + 1.00 + 0.30)
    tracker.record(provider="google", model="vision-test-unpriced", input_tokens=10, output_tokens=1)
    usage = summarise_usage(tracker, answered_calls=3)
    assert usage["complete"] is True and usage["estimated_cost_usd"] is None


def test_no_tracker_and_old_run_files():
    usage = summarise_usage(None, answered_calls=3)
    assert usage["complete"] is False and usage["input_tokens"] is None
    assert usage_line(None) is None


@pytest.mark.parametrize("text", ["1", "1,2,3", "-1,2", "nan,1", "a,b"])
def test_bad_price_is_rejected(text):
    with pytest.raises(ValueError):
        parse_price(text)


def test_bad_price_flag_exits_2(tmp_path, cases, capsys):
    code = main(["run", "--model", "google:x", "--cases-dir", str(cases),
                 "--price-per-million", "1", "--quiet", "--out", str(tmp_path / "r.json")])
    assert code == 2
    assert "--price-per-million" in capsys.readouterr().err
