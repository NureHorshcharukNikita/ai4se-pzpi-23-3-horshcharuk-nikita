"""Тести циклу без звернень до API: рішення моделі підміняє сценарій."""

from agent import loop
from agent.errors import ModelCallError
from agent.loop import run_agent


def scripted(decisions):
    queue = iter(decisions)

    def decide(goal, observations, step, max_steps):
        return next(queue)

    return decide


def test_lookup_then_finish():
    decide = scripted(
        [
            {
                "action": "lookup_status",
                "arguments": {"name": "bleeding"},
                "decision_summary": "Потрібні дані про Bleeding.",
            },
            {
                "action": "finish",
                "arguments": {"answer": "Bleeding додає стеки."},
                "decision_summary": "Даних достатньо.",
            },
        ]
    )
    state = run_agent("Що робить Bleeding?", decide=decide)
    assert state.stop_reason == "finish"
    assert state.llm_calls == 2
    assert state.observations[0].startswith("bleeding:")


def test_stops_at_max_steps():
    def endless(goal, observations, step, max_steps):
        return {"action": "lookup_status", "arguments": {"name": "poison"}}

    state = run_agent("Зациклитися", decide=endless, max_steps=3)
    assert state.stop_reason == "max_steps"
    assert state.step == 3


def test_invalid_action_becomes_observation():
    decide = scripted(
        [
            {"action": "rm_rf", "arguments": {}},
            {"action": "finish", "arguments": {"answer": "ok"}},
        ]
    )
    state = run_agent("Тест", decide=decide)
    assert state.observations[0].startswith("ERROR: unknown action")
    assert state.stop_reason == "finish"


def test_retry_after_api_error(monkeypatch):
    monkeypatch.setattr(loop, "RETRY_PAUSE_S", 0)
    answers = iter(
        [
            ModelCallError("HTTP 429"),
            {"action": "finish", "arguments": {"answer": "ok"}},
        ]
    )

    def decide(goal, observations, step, max_steps):
        item = next(answers)
        if isinstance(item, Exception):
            raise item
        return item

    state = run_agent("Тест", decide=decide)
    assert state.stop_reason == "finish"
    assert state.step == 1
    assert state.llm_calls == 2


def test_stops_at_max_llm_calls(monkeypatch):
    monkeypatch.setattr(loop, "RETRY_PAUSE_S", 0)

    def broken(goal, observations, step, max_steps):
        raise ModelCallError("HTTP 503")

    state = run_agent("Тест", decide=broken, max_llm_calls=4)
    assert state.stop_reason == "max_llm_calls"
    assert state.llm_calls == 4
    assert state.step == 2
