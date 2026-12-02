"""Метрики експерименту рахуються однаково для команди і одного агента."""

from eval.run_experiment import metrics
from tests.fixtures import BALANCE_OK, GOOD, TEXT_OK


def test_metrics_for_solo_result():
    state = {"card": GOOD, "balance_review": BALANCE_OK, "text_review": TEXT_OK}
    result = {"llm_calls": {"solo": 1}, "tokens": {"solo": 900}, "seconds": 4.2}
    row = metrics(state, result)
    assert row["effects"] == 2 and row["format_issues"] == 0
    assert row["worth_per_ap"] == 7.8 and row["within_budget"]
    assert row["llm_calls"] == 1 and row["stop_reason"] == "single call"
