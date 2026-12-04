"""Демонстраційний режим без ключа API: підмінні моделі й лексичні ембединги.

PYTHONPATH=. uv run streamlit run tests/demo_app.py
"""

import shutil
import tempfile
from pathlib import Path

import chromadb
import streamlit as st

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

ROOT = Path(__file__).resolve().parents[1]


class DemoKb(ToolCallingLlm):
    """На кожне нове питання спершу шукає в базі знань, потім відповідає."""

    async def generate_content_async(self, llm_request, stream=False):
        if not self.calls and not llm_request.contents[-1].parts[0].function_response:
            self.calls.append(("search_knowledge", {"query": KB_QUERY}))
        async for response in super().generate_content_async(llm_request, stream):
            yield response


@st.cache_resource(show_spinner=False)
def demo_service() -> WorkbenchService:
    """Копія tests/vault у тимчасовому каталозі: справжнє сховище не змінюється."""
    tmp = Path(tempfile.mkdtemp(prefix="workbench-demo-"))
    vault = tmp / "kb-vault"
    shutil.copytree(ROOT / "tests" / "vault", vault)
    store = KnowledgeStore(
        HashEmbedder(),
        "demo_kb",
        client=chromadb.PersistentClient(path=str(tmp / "chroma")),
    )
    index_vault(vault, store)
    tools = KnowledgeTools(store, vault, top_k=3, max_distance=0.9)
    team = ScriptedLlm(
        model="demo",
        script={
            DESIGNER: [GOOD],
            BALANCE: [BALANCE_OK],
            EDITOR: [TEXT_OK],
            LEAD: [APPROVE],
        },
    )
    kb_model = DemoKb(model="demo", answer=KB_ANSWER)
    return WorkbenchService(
        build_workflow(team, kb_search=tools.search_knowledge),
        build_kb_assistant(kb_model, tools),
        HistoryStore(tmp / "history.db"),
        vault,
        "kb-vault",
    )


st.session_state.setdefault("service", demo_service())
exec((ROOT / "streamlit_app.py").read_text(encoding="utf-8"))
