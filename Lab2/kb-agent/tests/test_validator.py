import pytest

from agent.errors import DecisionError
from agent.validator import validate_decision


@pytest.mark.parametrize(
    "decision",
    [
        {"action": "search_knowledge", "arguments": {"query": "покроковий бій"}},
        {"action": "search_knowledge", "arguments": {"query": "бій", "tag": "unity"}},
        {"action": "search_knowledge", "arguments": {"query": "бій", "tag": None}},
        {"action": "read_note", "arguments": {"path": "Папка/Нотатка.md"}},
        {"action": "finish", "arguments": {"answer": "Відповідь [[Нотатка#Розділ]]"}},
    ],
)
def test_valid_decisions(decision):
    validate_decision(decision)


@pytest.mark.parametrize(
    "decision",
    [
        {
            "action": "delete_note",
            "arguments": {"path": "a.md"},
        },  # дії немає у whitelist
        {"action": "write_note", "arguments": {"path": "a.md"}},  # запис не дозволено
        {"action": "search_knowledge", "arguments": {}},  # бракує query
        {"action": "search_knowledge", "arguments": {"query": "x", "k": "9"}},  # зайвий
        {"action": "read_note", "arguments": {"path": 42}},  # хибний тип
        {"action": "read_note", "arguments": {"path": "   "}},  # порожній рядок
        {"action": "finish"},  # немає arguments
    ],
)
def test_invalid_decisions(decision):
    with pytest.raises(DecisionError):
        validate_decision(decision)
