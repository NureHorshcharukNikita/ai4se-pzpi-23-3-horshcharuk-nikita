"""Артефакти етапу: CardData .json для Unity і нотатка для сховища Obsidian."""

import json

import pytest

from tests.fixtures import GOOD
from workbench.exporters import save_to_vault, to_card_json, to_vault_note


def test_card_json_has_card_data_fields():
    data = json.loads(to_card_json(GOOD))
    assert data["cardID"] == "poisoned_dagger"
    assert data["cardName"] == "Poisoned Dagger" and data["cost"] == 1
    assert set(data) >= {"description", "icon", "conditions", "effects"}
    damage, poison = data["effects"]
    assert damage == {
        "type": "damage",
        "value": 3,
        "target": "enemy",
        "applyChance": 1.0,
    }
    assert poison["status"] == "poison" and poison["duration"] == 3


def test_save_to_vault_only_inbox_without_overwrite(vault):
    note = to_vault_note(GOOD, "# Poisoned Dagger", "run1", 'Нікіта "N"')
    first = save_to_vault(vault, note, "Poisoned Dagger")
    second = save_to_vault(vault, note, "Poisoned Dagger")
    assert first.parent.name == second.parent.name == "Inbox"
    assert second.name == "Poisoned Dagger (2).md"  # наявний файл не перезаписано
    text = first.read_text(encoding="utf-8")
    assert (
        "approved_by: \"Нікіта 'N'\"" in text and '"cardID": "poisoned_dagger"' in text
    )
    with pytest.raises(ValueError):
        save_to_vault(vault, note, "Poisoned Dagger", folder="../outside")
