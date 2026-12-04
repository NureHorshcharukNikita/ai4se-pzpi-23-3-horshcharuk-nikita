"""Фікстури: база знань на тестовому сховищі і сервіс із підмінними моделями."""

import shutil
from pathlib import Path

import chromadb
import pytest

from app.agent import build_workflow
from app.kb_assistant import build_kb_assistant
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import KnowledgeStore
from kb.tools import KnowledgeTools
from tests.fixtures import (
    APPROVE,
    BALANCE,
    BALANCE_OK,
    DESIGNER,
    EDITOR,
    GOOD,
    KB_ANSWER,
    KB_QUERY,
    LEAD,
    TEXT_OK,
)
from tests.scripted import ScriptedLlm, ToolCallingLlm
from workbench.service import WorkbenchService
from workbench.storage import HistoryStore

VAULT_NAME = "kb-vault"


@pytest.fixture
def vault(tmp_path) -> Path:
    """Копія tests/vault (9 нотаток з kb-vault): тести можуть у неї писати."""
    target = tmp_path / "vault"
    shutil.copytree(Path(__file__).parent / "vault", target)
    return target


@pytest.fixture
def kb_tools(vault, tmp_path) -> KnowledgeTools:
    """HashEmbedder замість Gemini: без мережі, детерміновано."""
    store = KnowledgeStore(
        HashEmbedder(),
        "test_kb",
        client=chromadb.PersistentClient(path=str(tmp_path / "chroma")),
    )
    index_vault(vault, store)
    return KnowledgeTools(store, vault, top_k=3, max_distance=0.9)


@pytest.fixture
def team_model() -> ScriptedLlm:
    return ScriptedLlm(
        model="scripted",
        script={
            DESIGNER: [GOOD],
            BALANCE: [BALANCE_OK],
            EDITOR: [TEXT_OK],
            LEAD: [APPROVE],
        },
    )


@pytest.fixture
def make_service(kb_tools, vault, tmp_path, team_model):
    """Фабрика сервісу: тест сам задає підмінну модель асистента бази знань."""

    def make(kb_model: ToolCallingLlm) -> WorkbenchService:
        return WorkbenchService(
            team_agent=build_workflow(team_model, kb_search=kb_tools.search_knowledge),
            kb_agent=build_kb_assistant(kb_model, kb_tools),
            history=HistoryStore(tmp_path / "history.db"),
            vault=vault,
            vault_name=VAULT_NAME,
        )

    return make


@pytest.fixture
def service(make_service) -> WorkbenchService:
    kb_model = ToolCallingLlm(
        model="scripted",
        calls=[("search_knowledge", {"query": KB_QUERY})],
        answer=KB_ANSWER,
    )
    return make_service(kb_model)
