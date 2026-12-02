"""Людина в циклі (просунуто): ризикова карта чекає на підтвердження."""

import asyncio

from app.agent import build_workflow
from run_cli import run_once
from tests.fixtures import (
    APPROVE,
    BALANCE,
    BALANCE_OK,
    DESIGNER,
    EDITOR,
    GOOD,
    LEAD,
    REQUEST,
    RISKY,
    TEXT_OK,
)
from tests.scripted import ScriptedLlm


def run(card, answer):
    asked = []

    def human(message):
        asked.append(message)
        return answer

    model = ScriptedLlm(
        model="scripted",
        script={
            DESIGNER: [card],
            BALANCE: [BALANCE_OK],
            EDITOR: [TEXT_OK],
            LEAD: [APPROVE],
        },
    )
    workflow = build_workflow(model, human_in_loop=True)
    return asyncio.run(run_once(workflow, REQUEST, answer=human)), asked


def test_risky_card_is_published_after_human_approval():
    result, asked = run(RISKY, {"approve": True, "comment": "ок для боса"})
    assert len(asked) == 1 and "оглушує" in asked[0]
    assert result["state"]["stop_reason"] == "approved"
    assert "Людина підтвердила" in result["state"]["report"]


def test_human_can_reject_risky_card():
    result, _ = run(RISKY, {"approve": False, "comment": "надто сильно"})
    assert result["state"]["stop_reason"] == "rejected_by_human"
    assert "Людина відхилила" in result["state"]["report"]


def test_safe_card_does_not_ask_human():
    result, asked = run(GOOD, {"approve": False})
    assert asked == []
    assert result["state"]["stop_reason"] == "approved"
