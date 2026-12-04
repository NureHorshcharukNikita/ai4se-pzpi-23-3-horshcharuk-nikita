"""Перетворення результату команди на артефакти етапу проєктування."""

import json
import re
from datetime import date
from pathlib import Path


def to_card_data(card: dict) -> dict:
    """Карта в полях CardData гри (cardID, cardName, description, icon, cost,
    conditions, effects). За цим файлом розробник створює ScriptableObject-ресурс
    карти в Unity на етапі конструювання."""
    effects = [
        {
            "type": e.get("kind"),
            "value": e.get("value"),
            "target": e.get("target"),
            "applyChance": 1.0,
        }
        for e in card.get("instant_effects") or []
    ] + [
        {
            "type": "status",
            "status": s.get("status"),
            "value": s.get("value"),
            "duration": s.get("duration"),
            "stacks": s.get("stacks"),
            "target": s.get("target"),
            "applyChance": 1.0,
        }
        for s in card.get("status_effects") or []
    ]
    return {
        "cardID": card.get("card_id", ""),
        "cardName": card.get("name", ""),
        "description": card.get("description", ""),
        "icon": None,  # іконку призначають у Unity Inspector
        "cost": card.get("cost", 0),
        "categories": card.get("categories", []),
        "conditions": [],  # команда не проєктує умов: лише загальні правила бою
        "effects": effects,
        "flavor": card.get("flavor", ""),
    }


def to_card_json(card: dict) -> str:
    """Файл .json для розробника: UTF-8, без екранування кирилиці."""
    return json.dumps(to_card_data(card), ensure_ascii=False, indent=2) + "\n"


def slugify(title: str) -> str:
    """Безпечне ім'я файла: літери (зокрема кирилиця), цифри, пробіли, дефіси."""
    cleaned = re.sub(r"[^\w\s-]", "", title, flags=re.UNICODE).strip()
    return re.sub(r"\s+", " ", cleaned)[:80] or "card"


def to_vault_note(card: dict, report: str, run_id: str, reviewer: str) -> str:
    """Нотатка для Obsidian: властивості, звіт команди і CardData для пошуку."""
    reviewer = reviewer.replace('"', "'")  # лапки зламали б YAML-властивість
    return (
        "---\n"
        "tags: [картка, generated, approved]\n"
        f'source: "workbench run {run_id}"\n'
        f'approved_by: "{reviewer}"\n'
        f"updated: {date.today().isoformat()}\n"
        "---\n"
        f"{report}\n\n"
        "## CardData\n\n"
        f"```json\n{to_card_json(card)}```\n"
    )


def save_to_vault(
    vault: Path, note_text: str, title: str, folder: str = "Inbox"
) -> Path:
    """Пише нотатку лише в папку Inbox сховища і ніколи не перезаписує наявну."""
    target_dir = (vault / folder).resolve()
    if not target_dir.is_relative_to(vault.resolve()):
        raise ValueError("folder outside the vault")
    target_dir.mkdir(parents=True, exist_ok=True)
    base = slugify(title)
    path, n = target_dir / f"{base}.md", 2
    while path.exists():
        path, n = target_dir / f"{base} ({n}).md", n + 1
    path.write_text(note_text, encoding="utf-8")
    return path
