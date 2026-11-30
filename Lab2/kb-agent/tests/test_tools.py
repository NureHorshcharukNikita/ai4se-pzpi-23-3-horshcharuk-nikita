"""Дії search_knowledge і read_note: формат спостережень, поріг, захист шляхів."""

from pathlib import Path

from kb.tools import KnowledgeTools


def test_search_returns_fragments_with_sources(tools, notes, query_for):
    result = tools.search_knowledge(query_for(notes[0]))
    assert result.startswith("<fragment")
    assert f'source="[[{notes[0].title}#' in result
    assert f'path="{notes[0].path}"' in result


def test_threshold_gives_not_found(tools):
    strict = KnowledgeTools(tools.store, tools.vault, max_distance=0.01)
    assert strict.search_knowledge("рецепт борщу").startswith("NOT_FOUND")


def test_read_note_and_errors(tools, notes):
    stem = Path(notes[0].path).stem
    assert f'path="{notes[0].path}"' in tools.read_note(stem)  # за назвою
    assert tools.read_note(notes[0].path).startswith("<note")  # за шляхом
    assert tools.read_note("Неіснуюча нотатка").startswith("NOT_FOUND")
    assert tools.read_note("../../.ssh/id_rsa").startswith("ERROR")
    assert tools.read_note("/etc/passwd").startswith("ERROR")
