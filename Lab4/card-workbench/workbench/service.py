"""Сервісний шар: усе, що вміє робоче місце, без залежності від інтерфейсу."""

import csv
import io
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from app.nodes import WORTH_PER_AP_LIMIT

from .exporters import save_to_vault, to_card_json, to_vault_note
from .runner import OnEvent, RunResult, run_agent
from .storage import HistoryStore

SOURCE = re.compile(r'source="\[\[([^\]]+)\]\]" path="([^"]+)"')
CITATION = re.compile(r"\[\[([^\]]+)\]\]")
ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Answer:
    run_id: str
    text: str
    # [{"label": "Очки дій#...", "path": "...", "url": "obsidian://..."}]
    sources: list[dict]
    invalid_citations: list[str]
    result: RunResult

    @property
    def linked_text(self) -> str:
        """[[Нотатка#Розділ]] у відповіді -> посилання, що відкриває нотатку в Obsidian."""
        urls = {s["label"]: s["url"] for s in self.sources}
        notes = {s["label"].split("#")[0]: s["url"] for s in self.sources}

        def link(match: re.Match) -> str:
            label = match.group(1)
            url = urls.get(label) or notes.get(label.split("#")[0])
            return f"[{label}]({url})" if url else match.group(0)

        return CITATION.sub(link, self.text)


@dataclass
class TeamRun:
    run_id: str
    card: dict  # CardSpec зі стану графа
    report: str  # Markdown-звіт команди
    card_json: str  # артефакт для етапу конструювання (поля CardData)
    kb_sources: list[dict]  # фрагменти бази знань, які отримав дизайнер
    result: RunResult

    @property
    def stop_reason(self) -> str:
        return self.result.state.get("stop_reason") or (
            "rejected" if not self.card else ""
        )

    @property
    def worth_per_ap(self) -> float:
        return float(self.result.state.get("worth_per_ap") or 0.0)


class WorkbenchService:
    worth_limit = WORTH_PER_AP_LIMIT

    def __init__(
        self,
        team_agent,
        kb_agent,
        history: HistoryStore,
        vault: Path | None = None,
        vault_name: str = "",
    ):
        self.team_agent, self.kb_agent = team_agent, kb_agent
        self.history, self.vault, self.vault_name = history, vault, vault_name

    # ------------------------------------------------------------ джерела
    def obsidian_url(self, path: str) -> str:
        """URI, що відкриває нотатку в застосунку Obsidian."""
        return f"obsidian://open?vault={quote(self.vault_name)}&file={quote(path)}"

    def _sources(self, text: str) -> list[dict]:
        found = dict(SOURCE.findall(text))  # {мітка: шлях}, без повторів
        return [
            {"label": label, "path": path, "url": self.obsidian_url(path)}
            for label, path in found.items()
        ]

    # ------------------------------------------------------------ UC1
    def ask(self, question: str, on_event: OnEvent | None = None) -> Answer:
        """Відповідь асистента бази знань; джерела — лише з результатів інструментів."""
        result = run_agent(self.kb_agent, question, on_event)
        sources = {
            s["label"]: s for out in result.tool_outputs for s in self._sources(out)
        }
        text = result.final_text or "Асистент не дав відповіді."
        known_notes = {label.split("#")[0] for label in sources}
        invalid = sorted(
            {
                c
                for c in CITATION.findall(text)
                if c not in sources and c.split("#")[0] not in known_notes
            }
        )
        run_id = self.history.add(
            "ask",
            question,
            text,
            sum(result.llm_calls.values()),
            result.tokens,
            result.seconds,
            details={"sources": list(sources), "invalid": invalid},
        )
        return Answer(run_id, text, list(sources.values()), invalid, result)

    # ------------------------------------------------------------ UC2, UC3
    def run_team(self, idea: str, on_event: OnEvent | None = None) -> TeamRun:
        """Команда агентів ЛР 3 з контекстом бази знань: ідея -> карта і звіт."""
        result = run_agent(self.team_agent, idea, on_event)
        state = result.state
        card = state.get("card") or {}
        report = state.get("report") or result.final_text
        kb_sources = self._sources(str(state.get("kb_context") or ""))
        run_id = self.history.add(
            "team",
            idea,
            report,
            sum(result.llm_calls.values()),
            result.tokens,
            result.seconds,
            state.get("stop_reason") or ("rejected" if not card else ""),
            details={
                "drafts": state.get("drafts"),
                "worth_per_ap": state.get("worth_per_ap"),
                "kb_sources": [s["label"] for s in kb_sources],
                "llm_calls": result.llm_calls,
            },
        )
        card_json = to_card_json(card) if card else ""
        return TeamRun(run_id, card, report, card_json, kb_sources, result)

    # ------------------------------------------------------------ UC4
    def save_card(self, run: TeamRun, reviewer: str) -> Path:
        """Людина підтвердила результат: карта стає нотаткою бази знань (Inbox)."""
        if not self.vault:
            raise RuntimeError("vault is not configured")
        if not run.card:
            raise ValueError("there is no card to save")
        if not reviewer.strip():
            raise ValueError("reviewer name is required")
        note = to_vault_note(run.card, run.report, run.run_id, reviewer.strip())
        path = save_to_vault(self.vault, note, run.card.get("name") or "Card")
        self.history.mark_saved(
            run.run_id, path.relative_to(self.vault.resolve()).as_posix()
        )
        return path

    # ------------------------------------------------------------ UC5
    def rate(self, run_id: str, positive: bool) -> None:
        self.history.rate(run_id, int(positive))

    def summary(self) -> dict:
        return self.history.summary()

    def runs(self, limit: int = 100) -> list[dict]:
        return self.history.list(limit)

    def history_csv(self) -> str:
        """Журнал запусків у CSV (з BOM, щоб Excel правильно показав кирилицю)."""
        rows = self.history.list(limit=10_000)
        buffer = io.StringIO()
        if rows:
            writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return "﻿" + buffer.getvalue()


def build_service() -> WorkbenchService:
    """Робоча конфігурація з .env: Gemini, Chroma, сховище Obsidian, SQLite."""
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")  # ключ і шляхи лише з .env, інтерфейс їх не бачить

    from app.agent import build_workflow, gemini
    from app.kb_assistant import build_kb_assistant
    from kb.tools import build_tools

    tools = build_tools()  # без сховища чи індексу зупиняємось тут, до звернень до API
    if tools.store.count() == 0:
        raise RuntimeError(
            "індекс бази знань порожній: перевірте CHROMA_PATH або виконайте "
            "uv run python -m kb.indexer"
        )
    team = build_workflow(gemini(), kb_search=tools.search_knowledge)
    assistant = build_kb_assistant(gemini(), tools)
    history = HistoryStore(os.getenv("WORKBENCH_DB", "workbench.db"))
    return WorkbenchService(
        team,
        assistant,
        history,
        tools.vault,
        os.getenv("OBSIDIAN_VAULT_NAME", tools.vault.name),
    )
