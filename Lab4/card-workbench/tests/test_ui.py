"""Тести інтерфейсу Streamlit без браузера (streamlit.testing.v1.AppTest)."""

from streamlit.testing.v1 import AppTest

from tests.fixtures import KB_LABEL, KB_QUESTION, REQUEST

APP = "../streamlit_app.py"  # шлях рахується від файла тесту
RUN = "Запустити команду"
SAVE = "Зберегти в Obsidian (Inbox)"
HINT = "вкажіть ім'я і підтвердьте перевірку"


def start(service, **state) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["service"] = service  # підмінний сервіс замість Gemini
    for key, value in state.items():
        at.session_state[key] = value
    return at.run()


def button(at: AppTest, label: str):
    return next(b for b in at.button if b.label == label)


def test_three_tabs_and_no_errors(service):
    at = start(service)
    assert not at.exception
    assert [t.label for t in at.tabs] == [
        "Питання до бази знань",
        "Команда агентів",
        "Історія і метрики",
    ]


def test_chat_answer_with_obsidian_links(service):
    at = start(service)
    at.chat_input[0].set_value(KB_QUESTION).run()
    assistant = [m for m in at.chat_message if m.name == "assistant"]
    text = assistant[-1].markdown[0].value
    assert f"[{KB_LABEL}](obsidian://open?vault=kb-vault" in text
    assert "Фрагменти, знайдені агентом" in text


def test_team_run_and_human_approval(service):
    at = start(service)
    at.text_area[0].input(REQUEST)
    button(at, RUN).click().run()
    assert not at.exception
    assert any("## Баланс" in md.value for md in at.markdown)
    assert button(at, SAVE).disabled  # без підтвердження зберегти не можна
    assert any(HINT in c.value for c in at.caption)  # і пояснено, чого бракує
    at.text_input[0].input("Горщарук Н.")
    at.checkbox[0].check().run()
    button(at, SAVE).click().run()
    assert any("Збережено" in s.value for s in at.success)
    assert not any(HINT in c.value for c in at.caption)
    assert len(list((service.vault / "Inbox").glob("*.md"))) == 1


def test_two_team_runs_are_counted(service):
    at = start(service)
    at.text_area[0].input(REQUEST)
    button(at, RUN).click().run()
    button(at, RUN).click().run()
    assert at.session_state["team_runs"] == 2
    assert len(service.runs()) == 2


def test_interrupted_team_run_is_not_counted_twice(service):
    # Запуск перервано натисканням віджета: форма надходить повторно з тією ж ідеєю
    at = start(service, team_runs=1, pending_idea=REQUEST.strip())
    at.text_area[0].input(REQUEST)
    button(at, RUN).click().run()
    assert not at.exception
    assert at.session_state["team_runs"] == 1
    assert at.session_state["pending_idea"] is None
    assert len(service.runs()) == 1


def test_run_limit_disables_team_button(service):
    at = start(service, team_runs=10)
    assert button(at, RUN).disabled
    assert "Ліміт" in at.warning[0].value


def test_missing_configuration_is_reported(monkeypatch, tmp_path):
    monkeypatch.setenv("OBSIDIAN_VAULT", str(tmp_path / "no-vault"))
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert "Не вдалося запустити сервіс" in at.error[0].value
