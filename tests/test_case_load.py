"""Case JSON loaded from --cases-dir must have an answer key that can fail.

A blank expected answer or token normalises to "", which every reply
contains, so the case would pass for any output.
"""
from __future__ import annotations

import json

import pytest

from pdfhell.case import HellCase
from pdfhell.scorer import score_case
from pdfhell.suite import iter_cases


def _raw(**over):
    raw = {
        "id": "user-0001",
        "trap_family": "hidden_ocr_mismatch",
        "seed": 1,
        "question": "What is the total?",
        "expected_answer": "$18,900.25",
    }
    raw.update(over)
    return raw


@pytest.mark.parametrize("answer", ["", "   ", "\n", "."])
def test_blank_expected_answer_without_tokens_is_rejected(answer):
    with pytest.raises(ValueError, match="expected_answer"):
        HellCase.from_dict(_raw(expected_answer=answer))


@pytest.mark.parametrize("tokens", [[""], ["clause 4", " "]])
def test_blank_expected_token_is_rejected(tokens):
    with pytest.raises(ValueError, match="expected_tokens"):
        HellCase.from_dict(_raw(expected_tokens=tokens))


@pytest.mark.parametrize("forbidden", [[""], ["$19,900.25", "  "]])
def test_blank_forbidden_answer_is_rejected(forbidden):
    with pytest.raises(ValueError, match="forbidden_answers"):
        HellCase.from_dict(_raw(forbidden_answers=forbidden))


def test_blank_expected_answer_is_allowed_when_tokens_decide():
    case = HellCase.from_dict(_raw(expected_answer="", expected_tokens=["clause 4"]))
    assert not score_case(case, "The footnote changes nothing.").correct
    assert score_case(case, "See clause 4.").correct


def test_valid_case_loads_and_a_wrong_reply_fails():
    case = HellCase.from_dict(_raw())
    assert not score_case(case, "The total is $19,900.25.").correct


def test_iter_cases_names_the_file(tmp_path):
    (tmp_path / "user-0001.json").write_text(
        json.dumps(_raw(expected_answer="")), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="user-0001.json"):
        list(iter_cases(tmp_path))


def test_run_loader_rejects_before_any_model_call(tmp_path):
    # run_suite lists every job before the first provider call, so a bad
    # case stops the run before anything is spent.
    from pdfhell.runner import _load_jobs

    (tmp_path / "user-0002.json").write_text(
        json.dumps(_raw(id="user-0002", forbidden_answers=[""])), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="user-0002.json"):
        list(_load_jobs(tmp_path))
