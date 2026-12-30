import json

import pytest

from voicedesk import evaluate
from voicedesk.evaluate import load_cases, report, states, summary, wilson, word_errors, write


def record(expected, decision, cited=True, facts=True):
    return {
        "id": "test-01",
        "expected": expected,
        "decision": decision,
        "correct": expected == decision,
        "cited": cited,
        "facts": facts,
        "seconds": [1.0],
    }


def test_facts_are_whole_numbers():
    assert states("Der Versand kostet 9,90 Euro.", ["9,90"])
    assert not states("Sie haben 130 Tage.", ["30"])
    assert states("Das geht leider nicht.", ["nicht|kein"])


def test_word_errors():
    assert word_errors("wo ist mein Paket", "Wo ist mein Paket?") == (0, 4)
    assert word_errors("wo ist mein Paket", "wo ist Paket") == (1, 4)
    assert word_errors("eins zwei", "") == (2, 2)


def test_wilson_stays_inside_the_unit_interval():
    low, high = wilson(10, 10)
    assert low == pytest.approx(0.722, abs=0.001)
    assert high == pytest.approx(1.0)
    assert wilson(0, 10)[0] == pytest.approx(0.0)


def test_summary_counts_wrong_approvals():
    result = summary(
        [
            record("reject", "approve"),
            record("reject", "reject", cited=False),
            record("approve", "approve"),
            record("inform", "inform", facts=False),
        ]
    )
    assert (result["correct"], result["cases"]) == (3, 4)
    assert (result["wrongly_approved"], result["should_not_approve"]) == (1, 3)
    assert (result["cited"], result["facts"], result["informed"]) == (2, 0, 1)


def test_report_lists_runs_and_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(evaluate, "RESULTS", tmp_path)
    path = write("dev", "rules", "clean", [record("reject", "approve")], word_error_rate=0.05)
    assert json.loads(path.read_text(encoding="utf-8"))["summary"]["word_error_rate"] == 0.05
    text = report("dev")
    assert "0 of 1 (0%)" in text
    assert "5.0%" in text
    assert "| rules | clean | test-01 | reject | approve |" in text


def test_cases_are_unique_and_the_splits_do_not_share_a_text():
    dev, test = load_cases("dev"), load_cases("test")
    assert len({c.id for c in dev + test}) == len(dev) + len(test)
    assert not {c.turns for c in dev} & {c.turns for c in test}
