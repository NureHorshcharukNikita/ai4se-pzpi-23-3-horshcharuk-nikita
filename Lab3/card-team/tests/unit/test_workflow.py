"""Тести оркестрації графа на підмінній моделі."""

import asyncio

from app.agent import build_workflow
from app.nodes import MAX_DRAFTS
from run_cli import run_once
from tests.fixtures import (
    APPROVE,
    BALANCE,
    BALANCE_OK,
    DESIGNER,
    EDITOR,
    GOOD,
    LEAD,
    OVERPOWERED,
    REQUEST,
    REVISE,
    TEXT_OK,
)
from tests.scripted import ScriptedLlm


def run(script, request=REQUEST):
    model = ScriptedLlm(model="scripted", script=script)
    return asyncio.run(run_once(build_workflow(model), request)), model


def test_approved_on_first_round():
    result, model = run(
        {DESIGNER: [GOOD], BALANCE: [BALANCE_OK], EDITOR: [TEXT_OK], LEAD: [APPROVE]}
    )
    state = result["state"]
    assert state["stop_reason"] == "approved" and state["drafts"] == 1
    assert state["worth"] == 7.8
    assert "## Баланс" in state["report"]
    assert sorted(model.calls) == sorted([DESIGNER, BALANCE, EDITOR, LEAD])


def test_revise_loop_then_approve():
    result, model = run(
        {
            DESIGNER: [GOOD, GOOD],
            BALANCE: [BALANCE_OK],
            EDITOR: [TEXT_OK],
            LEAD: [REVISE, APPROVE],
        }
    )
    assert result["state"]["drafts"] == 2
    assert result["state"]["stop_reason"] == "approved"
    assert model.calls.count(DESIGNER) == 2


def test_loop_is_bounded():
    result, model = run(
        {DESIGNER: [GOOD], BALANCE: [BALANCE_OK], EDITOR: [TEXT_OK], LEAD: [REVISE]}
    )
    assert result["state"]["stop_reason"] == "max_drafts"
    assert model.calls.count(LEAD) == MAX_DRAFTS


def test_card_without_numbers_goes_back_without_reviewers():
    bad = {**GOOD, "description": "Deal some damage and poison the enemy."}
    result, model = run(
        {
            DESIGNER: [bad, GOOD],
            BALANCE: [BALANCE_OK],
            EDITOR: [TEXT_OK],
            LEAD: [APPROVE],
        }
    )
    assert model.calls[:2] == [DESIGNER, DESIGNER]
    assert result["state"]["stop_reason"] == "approved"


def test_over_budget_card_goes_back_to_designer():
    result, model = run(
        {
            DESIGNER: [OVERPOWERED, GOOD],
            BALANCE: [BALANCE_OK],
            EDITOR: [TEXT_OK],
            LEAD: [APPROVE],
        }
    )
    assert model.calls[:2] == [DESIGNER, DESIGNER]
    assert result["state"]["worth_per_ap"] == 7.8


def test_short_request_is_rejected_without_llm():
    model = ScriptedLlm(model="scripted", script={})
    result = asyncio.run(run_once(build_workflow(model), "меч"))
    assert model.calls == []
    assert any("Запит відхилено" in r["text"] for r in result["trace"])
