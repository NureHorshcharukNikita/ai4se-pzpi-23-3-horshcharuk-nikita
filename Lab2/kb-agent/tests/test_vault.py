"""Читання сховища і розбиття на фрагменти: дані задаються прямо в тесті."""

import pytest

from kb.chunker import chunk_note, split_sections
from kb.vault import parse_note, resolve_note_path

NOTE = """---
tags: [unity, архітектура]
aliases: [Тестова]
source: "https://example.com"
updated: 2026-11-28
---
# Тест

Вступ до нотатки з #патерн і посиланням [[Інша нотатка|підпис]].

## Перший розділ

Текст першого розділу, див. [[Третя#Розділ]].

```python
# це коментар у коді, а не заголовок
```

### Підрозділ

Текст підрозділу.

## Другий розділ

Текст другого розділу.
"""


def write(tmp_path, rel: str, text: str = NOTE):
    file = tmp_path / rel
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")
    return file


def test_parse_note_reads_properties_and_links(tmp_path):
    note = parse_note(tmp_path, write(tmp_path, "Папка/Тест.md"))
    assert note.path == "Папка/Тест.md" and note.title == "Тест"
    assert note.tags == ["unity", "архітектура", "патерн"]  # YAML + тег у тексті
    assert note.aliases == ["Тестова"]
    assert note.links == ["Інша нотатка", "Третя"]
    assert note.properties["source"] == "https://example.com"


def test_split_by_headings_ignores_code(tmp_path):
    sections = split_sections(parse_note(tmp_path, write(tmp_path, "Тест.md")).body)
    headings = [h for h, _ in sections]
    assert headings == [
        "Тест",
        "Тест > Перший розділ",
        "Тест > Перший розділ > Підрозділ",
        "Тест > Другий розділ",
    ]
    assert "# це коментар у коді" in sections[1][1]  # рядок у ``` не є заголовком


def test_chunks_have_stable_ids_and_context(tmp_path):
    note = parse_note(tmp_path, write(tmp_path, "Папка/Тест.md"))
    chunks = chunk_note(note, max_chars=1200)
    assert [c.id for c in chunks] == [f"Папка/Тест.md::{i}" for i in range(4)]
    assert chunks[1].embed_text.startswith(
        "Нотатка: Тест\nРозділ: Тест > Перший розділ"
    )
    assert "[[" not in chunks[1].embed_text  # вікі-посилання прибрано для ембединга


def test_long_section_is_split_by_chunk_chars(tmp_path):
    long_text = "# Довга\n\n## Розділ\n\n" + "\n\n".join(["слово " * 60] * 5)
    note = parse_note(tmp_path, write(tmp_path, "Довга.md", long_text))
    chunks = chunk_note(note, max_chars=500)
    assert len(chunks) > 1 and all(len(c.text) <= 500 for c in chunks)


def test_resolve_rejects_path_outside_vault(tmp_path):
    vault = tmp_path / "vault"
    write(vault, "Папка/Тест.md")
    write(tmp_path, "secret.md", "secret")  # файл поруч зі сховищем
    assert resolve_note_path(vault, "Тест").name == "Тест.md"  # пошук за назвою
    for bad in ["../secret.md", "../../etc/passwd", "/etc/passwd"]:
        with pytest.raises(ValueError):
            resolve_note_path(vault, bad)
