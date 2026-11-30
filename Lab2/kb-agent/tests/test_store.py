"""Колекція Chroma та інкрементна індексація на копії власних нотаток."""

import chromadb
import pytest

from kb.embedder import HashEmbedder
from kb.indexer import index_vault
from kb.store import EmbedderMismatch, KnowledgeStore


def test_index_then_search(vault, store, notes, query_for):
    report = index_vault(vault, store)
    assert report.added == len(notes) and store.count() == report.chunks
    hits = store.search(query_for(notes[0]), k=3)
    assert hits[0].path == notes[0].path


def test_incremental_reindex(vault, store, notes):
    index_vault(vault, store)
    assert index_vault(vault, store).unchanged == len(notes)  # нічого не змінилося
    edited, removed = notes[0].path, notes[1].path
    file = vault / edited
    file.write_text(
        file.read_text(encoding="utf-8") + "\nНовий абзац.\n", encoding="utf-8"
    )
    (vault / removed).unlink()
    report = index_vault(vault, store)
    assert (report.added, report.updated, report.deleted) == (0, 1, 1)
    assert report.unchanged == len(notes) - 2
    assert removed not in store.indexed_hashes()


def test_tag_filter(vault, store, notes):
    index_vault(vault, store)
    tag = notes[0].tags[0]
    tags_by_path = {n.path: n.tags for n in notes}
    hits = store.search("основні положення", k=5, tag=tag)
    assert hits and all(tag in tags_by_path[h.path] for h in hits)


def test_embedder_mismatch_is_detected(tmp_path):
    client = chromadb.PersistentClient(path=str(tmp_path / "db"))
    KnowledgeStore(HashEmbedder(dim=256), "kb_one", client=client)
    with pytest.raises(EmbedderMismatch):
        KnowledgeStore(HashEmbedder(dim=128), "kb_one", client=client)
