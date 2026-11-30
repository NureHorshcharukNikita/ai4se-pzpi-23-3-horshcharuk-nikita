"""Спільні фікстури: тестове сховище і Chroma у тимчасовому каталозі.

tests/vault - копія 5-6 власних нотаток зі сховища kb-vault (МВ, крок 12).
Тести не прив'язані до назв нотаток: шляхи, заголовки і теги беруть із самих
нотаток, тому після заміни копій тести не треба переписувати.
"""

import shutil
from pathlib import Path

import chromadb
import pytest

from kb.chunker import chunk_note
from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import KnowledgeStore
from kb.tools import KnowledgeTools
from kb.vault import Note, iter_notes

FIXTURE_VAULT = Path(__file__).parent / "vault"


@pytest.fixture
def vault(tmp_path) -> Path:
    """Копія tests/vault у тимчасовому каталозі: тести можуть її змінювати."""
    found = list(iter_notes(FIXTURE_VAULT)) if FIXTURE_VAULT.is_dir() else []
    if len(found) < 4:
        pytest.fail("Скопіюйте щонайменше 4 (краще 5-6) власні нотатки у tests/vault")
    target = tmp_path / "vault"
    shutil.copytree(FIXTURE_VAULT, target)
    return target


@pytest.fixture
def notes(vault) -> list[Note]:
    return list(iter_notes(vault))


@pytest.fixture
def store(tmp_path) -> KnowledgeStore:
    """HashEmbedder замість Gemini: без мережі, детерміновано."""
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    return KnowledgeStore(HashEmbedder(), "test_kb", client=client)


@pytest.fixture
def tools(vault, store) -> KnowledgeTools:
    index_vault(vault, store)
    return KnowledgeTools(store, vault, top_k=3, max_distance=0.9)


@pytest.fixture
def query_for():
    """Запит з тексту першого фрагмента нотатки: пошук має знайти саме її."""
    return lambda note: chunk_note(note)[0].text[:300]
