"""Цикл агента з базою знань без звернень до LLM: рішення задає сценарій."""

from agent import loop
from agent.errors import ModelCallError
from agent.loop import run_agent


def scripted(decisions):
    queue = iter(decisions)

    def decide(goal, observations, step, max_steps):
        return next(queue)

    return decide


def test_search_read_finish(tools, notes, query_for):
    note = notes[0]
    decide = scripted(
        [
            {"action": "search_knowledge", "arguments": {"query": query_for(note)}},
            {"action": "read_note", "arguments": {"path": note.path}},
            {
                "action": "finish",
                "arguments": {"answer": f"Відповідь [[{note.title}]]"},
            },
        ]
    )
    state = run_agent("Тестове питання", tools, decide=decide)
    assert state.stop_reason == "finish" and state.llm_calls == 3
    assert state.observations[0].startswith("<fragment")
    assert state.observations[1].startswith("<note")


def test_rejected_action_becomes_observation(tools, notes):
    decide = scripted(
        [
            {"action": "delete_note", "arguments": {"path": notes[0].path}},
            {"action": "finish", "arguments": {"answer": "ok"}},
        ]
    )
    state = run_agent("Тест", tools, decide=decide)
    assert state.observations[0].startswith("ERROR: unknown action")
    assert (tools.vault / notes[0].path).exists()  # нотатку не видалено


def test_max_steps(tools):
    def endless(goal, observations, step, max_steps):
        return {"action": "search_knowledge", "arguments": {"query": "бій"}}

    state = run_agent("Цикл", tools, decide=endless, max_steps=3)
    assert state.stop_reason == "max_steps" and state.step == 3


def test_long_observation_is_truncated(tools, monkeypatch):
    monkeypatch.setattr(loop, "MAX_OBSERVATION_CHARS", 50)
    decide = scripted(
        [
            {"action": "search_knowledge", "arguments": {"query": "бій"}},
            {"action": "finish", "arguments": {"answer": "ok"}},
        ]
    )
    state = run_agent("Тест", tools, decide=decide)
    assert state.observations[0].endswith("[...truncated]")


def test_retry_after_api_error(tools, monkeypatch):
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

    state = run_agent("Тест", tools, decide=decide)
    assert state.stop_reason == "finish" and state.step == 1 and state.llm_calls == 2
