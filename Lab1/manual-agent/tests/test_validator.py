import pytest

from agent.errors import DecisionError
from agent.validator import validate_decision


def test_valid_lookup():
    validate_decision({"action": "lookup_status", "arguments": {"name": "poison"}})


def test_valid_list_by_kind():
    validate_decision(
        {"action": "list_statuses_by_kind", "arguments": {"kind": "control"}}
    )


@pytest.mark.parametrize(
    "decision",
    [
        {"action": "delete_save", "arguments": {}},  # дії немає у whitelist
        {"action": "lookup_status", "arguments": {}},  # бракує аргументу
        {"action": "lookup_status", "arguments": {"name": 42}},  # хибний тип
        {"action": "lookup_status", "arguments": {"name": "   "}},  # порожній рядок
        {"action": "finish"},  # немає arguments
    ],
)
def test_invalid_decisions(decision):
    with pytest.raises(DecisionError):
        validate_decision(decision)
