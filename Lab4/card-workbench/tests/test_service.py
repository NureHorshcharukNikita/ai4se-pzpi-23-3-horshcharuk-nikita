"""Сервіс без мережі: підмінні моделі, лексичні ембединги, тимчасові БД."""

import json

import pytest

from tests.fixtures import DESIGNER, KB_LABEL, KB_QUERY, KB_QUESTION, REQUEST
from tests.scripted import ToolCallingLlm


def test_team_gets_knowledge_base_context(service, team_model):
    events = []
    run = service.run_team(REQUEST, on_event=events.append)
    assert run.card["card_id"] == "poisoned_dagger" and run.stop_reason == "approved"
    assert run.result.state["kb_context"].startswith("<fragment")
    assert any(e["node"].startswith("retrieve_context") for e in events)
    designer_prompt = next(i for i in team_model.instructions if DESIGNER in i)
    assert '<fragment source="[[' in designer_prompt  # дизайнер бачив правила гри
    assert run.kb_sources[0]["url"].startswith("obsidian://open?vault=kb-vault&file=")
    assert json.loads(run.card_json)["cardName"] == "Poisoned Dagger"
    assert service.history.get(run.run_id)["stop_reason"] == "approved"


def test_ask_returns_verified_sources(service):
    answer = service.ask(KB_QUESTION)
    assert answer.invalid_citations == []
    assert KB_LABEL in [s["label"] for s in answer.sources]
    assert f"[{KB_LABEL}](obsidian://open?vault=kb-vault&file=" in answer.linked_text
    assert service.history.get(answer.run_id)["kind"] == "ask"


def test_unconfirmed_citation_is_flagged(make_service):
    kb_model = ToolCallingLlm(
        model="scripted",
        calls=[("search_knowledge", {"query": KB_QUERY})],
        answer="У колоді 40 карт [[Правила турнірів#Колода]].",
    )
    answer = make_service(kb_model).ask("Скільки карт у колоді?")
    assert answer.invalid_citations == ["Правила турнірів#Колода"]


def test_save_card_requires_reviewer(service):
    run = service.run_team(REQUEST)
    with pytest.raises(ValueError):
        service.save_card(run, reviewer="  ")
    path = service.save_card(run, reviewer="Горщарук Н.")
    assert path.parent.name == "Inbox"
    assert 'approved_by: "Горщарук Н."' in path.read_text(encoding="utf-8")
    assert service.history.get(run.run_id)["saved_path"] == "Inbox/Poisoned Dagger.md"
