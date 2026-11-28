from agent.environment import (
    NOT_FOUND,
    STATUSES,
    list_statuses_by_kind,
    lookup_status,
)


def test_existing_status():
    assert lookup_status("poison").startswith("poison:")


def test_name_is_normalized():
    assert lookup_status("  STUNNED ").startswith("stunned:")


def test_unknown_status():
    assert lookup_status("frozen").startswith(NOT_FOUND)


def test_environment_size():
    assert 5 <= len(STATUSES) <= 10


def test_kind_lists_statuses():
    result = list_statuses_by_kind("Periodic damage")
    assert result == "periodic-damage: poison, burning, bleeding"


def test_unknown_kind():
    assert list_statuses_by_kind("buffs").startswith(NOT_FOUND)
