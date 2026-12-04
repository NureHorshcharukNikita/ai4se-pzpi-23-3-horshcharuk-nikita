"""Журнал запусків SQLite: метрики, оцінки, обмеження схеми."""

import sqlite3

import pytest

from workbench.storage import HistoryStore


def test_history_metrics_and_rating(tmp_path):
    history = HistoryStore(tmp_path / "workbench.db")
    team = history.add("team", "ідея карти", "звіт", 5, 7000, 80.0, "approved")
    ask = history.add("ask", "питання", "відповідь", 2, 3000, 10.0)
    history.rate(team, 1)
    history.rate(ask, 0)
    history.mark_saved(team, "Inbox/Poisoned Dagger.md")
    summary = history.summary()
    assert summary["runs"] == 2 and summary["avg_calls"] == 3.5
    assert summary["positive_share"] == 0.5 and summary["saved"] == 1
    assert history.get(team)["stop_reason"] == "approved"
    assert {row["kind"] for row in history.list()} == {"team", "ask"}


def test_schema_rejects_invalid_values(tmp_path):
    history = HistoryStore(tmp_path / "workbench.db")
    with pytest.raises(sqlite3.IntegrityError):
        history.add("deploy", "x", "y", 1, 1, 1.0)  # невідомий тип запуску
    run = history.add("ask", "x", "y", 1, 1, 1.0)
    with pytest.raises(sqlite3.IntegrityError):
        history.rate(run, 5)  # оцінка лише 0 або 1
