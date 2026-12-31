"""Empty model output is scored as ``no_answer``, not as a refusal.

Before, any output under 4 characters counted as a refusal, so a provider
that returned an empty string with no API error looked like a model that
declined. An empty reply says nothing about whether the model declined, so
it gets its own rate, reported beside the API error rate, and a run above
``NO_ANSWER_LIMIT`` is flagged as not valid.
"""
from __future__ import annotations

import json

import pytest

from pdfhell import runner as runner_mod
from pdfhell.case import HellCase
from pdfhell.cli import main
from pdfhell.junit import report_to_junit
from pdfhell.scorer import NO_ANSWER_LIMIT, score_case, summarise


def _case(i: int = 1) -> HellCase:
    return HellCase(
        id=f"t-{i:04d}",
        trap_family="hidden_ocr_mismatch",
        seed=i,
        question="What is the total?",
        expected_answer="$18,900.25",
        forbidden_answers=["$81,900.25"],
    )


@pytest.mark.parametrize("output", ["", "   ", "\n\t "])
def test_empty_output_is_no_answer_not_refused(output):
    s = score_case(_case(), output)
    assert s.no_answer
    assert not s.refused
    assert not s.correct
    assert not s.api_error
    assert s.to_dict()["no_answer"] is True


@pytest.mark.parametrize("output", ["I cannot read the total.", "N/A", "no"])
def test_refusal_rules_for_non_empty_output_are_unchanged(output):
    s = score_case(_case(), output)
    assert s.refused
    assert not s.no_answer


def test_empty_reply_to_a_case_expecting_empty_is_correct_not_no_answer():
    # --cases-dir accepts user JSON, so expected_answer="" can occur.
    case = HellCase(id="t-empty", trap_family="hidden_ocr_mismatch", seed=1,
                    question="Is there a footnote?", expected_answer="")
    s = score_case(case, "")
    assert s.correct
    assert not s.no_answer
    assert not s.refused
    report = summarise("m", "s", [s])
    assert report.pass_rate == 1.0
    assert report.no_answer_rate == 0.0


def test_empty_reply_never_falls_for_a_trap_that_normalises_to_empty():
    # --cases-dir accepts user JSON, so a forbidden answer of "" can occur.
    case = HellCase(id="t-fb", trap_family="hidden_ocr_mismatch", seed=1,
                    question="What is the total?", expected_answer="$18,900.25",
                    forbidden_answers=[""])
    s = score_case(case, "")
    assert s.no_answer
    assert not s.fell_for_trap
    report = summarise("m", "s", [s])
    assert report.per_trap_fell_for_trap["hidden_ocr_mismatch"] == 0.0
    xml = report_to_junit(report)
    assert 'type="no_answer"' in xml
    assert 'type="fell_for_trap"' not in xml


def test_not_valid_line_prints_the_limit_with_one_decimal(monkeypatch, capsys):
    from pdfhell import cli as cli_mod
    monkeypatch.setattr(cli_mod, "NO_ANSWER_LIMIT", 0.005)
    scores = [score_case(_case(1), "")] + [score_case(_case(i), "$18,900.25") for i in range(2, 101)]
    report = summarise("m", "s", scores)
    monkeypatch.setattr(type(report), "exceeds_no_answer_limit", property(lambda self: True))
    cli_mod._print_no_answer(report)
    assert "more than 0.5% of the replies" in capsys.readouterr().out


def test_api_error_is_not_no_answer():
    s = score_case(_case(), "[error] BadRequestError: bad model")
    assert s.api_error
    assert not s.no_answer
    assert not s.refused


def test_three_empty_outputs_leave_refused_rate_counting_only_refusals():
    outputs = ["$18,900.25"] * 5 + ["I cannot determine it."] * 2 + [""] * 3
    scores = [score_case(_case(i), o) for i, o in enumerate(outputs)]
    report = summarise("m", "s", scores)
    assert report.n == 10
    assert report.no_answer_rate == pytest.approx(3 / 10)
    assert report.refused_rate == pytest.approx(2 / 10)
    assert report.pass_rate == pytest.approx(5 / 10)
    assert report.to_dict()["no_answer_rate"] == pytest.approx(0.3)
    assert report.exceeds_no_answer_limit


def test_limit_is_two_percent_and_strict():
    assert NO_ANSWER_LIMIT == 0.02
    at_limit = [score_case(_case(i), "") for i in range(1)] + [
        score_case(_case(i), "$18,900.25") for i in range(1, 50)
    ]
    over = [score_case(_case(i), "") for i in range(2)] + [
        score_case(_case(i), "$18,900.25") for i in range(2, 50)
    ]
    assert not summarise("m", "s", at_limit).exceeds_no_answer_limit  # 1/50 = 2%
    assert summarise("m", "s", over).exceeds_no_answer_limit  # 2/50 = 4%


def test_empty_summary_has_zero_no_answer_rate():
    report = summarise("m", "s", [])
    assert report.no_answer_rate == 0.0
    assert not report.exceeds_no_answer_limit


@pytest.fixture
def cases(tmp_path):
    out = tmp_path / "cases"
    for seed in (1, 2, 3):
        main(["make", "--trap", "hidden_ocr_mismatch", "--seed", str(seed), "--out", str(out)])
    return out


def _run(tmp_path, cases, monkeypatch, reply):
    monkeypatch.setattr(runner_mod, "call_vision", lambda **kw: reply)
    out = tmp_path / "run.json"
    code = main(["run", "--model", "anthropic:claude-haiku-4-5", "--cases-dir", str(cases),
                 "--workers", "1", "--quiet", "--out", str(out)])
    assert code == 0
    return out


def test_run_and_report_print_no_answer_and_flag_the_run(tmp_path, cases, monkeypatch, capsys):
    path = _run(tmp_path, cases, monkeypatch, "")
    raw = json.loads(path.read_text())
    assert raw["no_answer_rate"] == 1.0
    assert raw["refused_rate"] == 0.0
    run_out = capsys.readouterr().out
    assert "no answer: 3/3 (100.0%)" in run_out
    assert "not valid" in run_out
    assert main(["report", str(path)]) == 0
    out = capsys.readouterr().out
    assert "no answer: 3/3 (100.0%)" in out
    assert "not valid" in out


def test_report_is_quiet_when_every_case_answered(tmp_path, cases, monkeypatch, capsys):
    path = _run(tmp_path, cases, monkeypatch, "I cannot see a total.")
    capsys.readouterr()
    assert main(["report", str(path)]) == 0
    out = capsys.readouterr().out
    assert "no answer: 0/3 (0.0%)" in out
    assert "not valid" not in out


def test_report_on_an_old_run_file_says_no_answer_was_not_recorded(
        tmp_path, cases, monkeypatch, capsys):
    path = _run(tmp_path, cases, monkeypatch, "I cannot see a total.")
    raw = json.loads(path.read_text())
    del raw["no_answer_rate"]
    path.write_text(json.dumps(raw))
    capsys.readouterr()
    assert main(["report", str(path)]) == 0
    out = capsys.readouterr().out
    assert "no answer: not recorded in this run file" in out


def test_report_from_a_run_file_shows_api_errors(tmp_path, cases, monkeypatch, capsys):
    path = _run(tmp_path, cases, monkeypatch, "[error] BadRequestError: bad model")
    capsys.readouterr()
    assert main(["report", str(path)]) == 0
    out = capsys.readouterr().out
    assert "api errors: 3/3" in out


def test_junit_marks_an_empty_reply_as_no_answer_failure():
    report = summarise("m", "s", [score_case(_case(1), ""), score_case(_case(2), "$18,900.25")])
    xml = report_to_junit(report)
    assert 'failures="1"' in xml
    assert 'skipped="0"' in xml
    assert 'type="no_answer"' in xml
    assert "hallucination" not in xml
