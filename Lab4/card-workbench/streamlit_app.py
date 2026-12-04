"""Робоче місце геймдизайнера InsideTheScreen: база знань + команда агентів.

Запуск: uv run streamlit run streamlit_app.py
"""

import pandas as pd
import streamlit as st

from workbench.service import TeamRun, WorkbenchService, build_service

MAX_TEAM_RUNS = 10  # захист квоти: запусків команди за сесію
NODE_LABELS = {
    "intake": "Перевірка ідеї",
    "retrieve_context": "Пошук правил гри в базі знань",
    "card_designer": "Дизайнер створює карту",
    "format_check": "Перевірка формату і цінності",
    "balance_analyst": "Аналітик балансу",
    "rules_editor": "Редактор тексту правил",
    "reviews": "Збирання рецензій",
    "lead_designer": "Провідний дизайнер",
    "gate": "Рішення",
    "publish": "Формування звіту",
    "reject": "Запит відхилено",
}

st.set_page_config(
    page_title="Робоче місце геймдизайнера", page_icon="🃏", layout="wide"
)


@st.cache_resource
def cached_service() -> WorkbenchService:
    return build_service()


def get_service() -> WorkbenchService | None:
    if "service" in st.session_state:  # тести і демо підставляють свій сервіс
        return st.session_state["service"]
    try:
        return cached_service()
    except Exception as exc:  # немає ключа, сховища чи індексу
        st.error(f"Не вдалося запустити сервіс: {exc}")
        st.info(
            "Перевірте .env (GEMINI_API_KEY, OBSIDIAN_VAULT, CHROMA_PATH) "
            "і індекс бази знань: uv run python -m kb.indexer"
        )
        return None


service = get_service()
if service is None:
    st.stop()

state = st.session_state
state.setdefault("messages", [])
state.setdefault("team_runs", 0)
state.setdefault("saved", {})  # {run_id: ім'я файла}: повторно не зберігаємо


def save_rating(run_id: str) -> None:
    """Оцінка користувача (👍 = 1, 👎 = 0) потрапляє в журнал запусків."""
    value = st.session_state.get(f"rate_{run_id}")
    if value is not None:
        service.rate(run_id, positive=bool(value))


def card_preview(run: TeamRun, limit: int) -> None:
    """Попередній перегляд карти і її цінність на очко дії відносно межі балансу."""
    card = run.card
    with st.container(border=True):
        st.markdown(f"#### {card.get('name', '?')} · {card.get('cost', '?')} ОД")
        st.caption(" · ".join(card.get("categories", [])))
        st.markdown(card.get("description", ""))
        if card.get("flavor"):
            st.caption(card["flavor"])
        st.progress(
            min(run.worth_per_ap / limit, 1.0),
            text=f"Цінність на очко дії: {run.worth_per_ap} (межа {limit})",
        )


tab_ask, tab_team, tab_history = st.tabs(
    ["Питання до бази знань", "Команда агентів", "Історія і метрики"]
)

# ---------------------------------------------------------------- База знань
with tab_ask:
    for message in state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("run_id"):
                st.feedback(
                    "thumbs",
                    key=f"rate_{message['run_id']}",
                    on_change=save_rating,
                    args=(message["run_id"],),
                )
    question = st.chat_input("Запитайте про правила і механіки гри")
    if question:
        state.messages.append({"role": "user", "content": question})
        with st.status("Асистент шукає в базі знань…", expanded=False) as status:

            def log(event: dict) -> None:
                for call in event["calls"]:
                    status.write(f"Інструмент: {call}")
                if event["author"] != "user" and event["text"]:
                    status.write(f"{event['author']}: {event['text'][:80]}")

            answer = service.ask(question, on_event=log)
            status.update(label="Відповідь готова", state="complete")
        sources = "\n".join(f"- [{s['label']}]({s['url']})" for s in answer.sources)
        content = answer.linked_text + (
            f"\n\n**Фрагменти, знайдені агентом:**\n{sources}" if sources else ""
        )
        if answer.invalid_citations:
            content += "\n\n:warning: Посилання без підтвердження: " + ", ".join(
                answer.invalid_citations
            )
        state.messages.append(
            {"role": "assistant", "content": content, "run_id": answer.run_id}
        )
        st.rerun()

# ---------------------------------------------------------------- Команда агентів
with tab_team:
    with st.form("team_form"):
        idea = st.text_area(
            "Ідея карти",
            height=120,
            placeholder="Отруйний кинджал: слабкий удар, який накладає на ворога отруту.",
        )
        submitted = st.form_submit_button(
            "Запустити команду", disabled=state.team_runs >= MAX_TEAM_RUNS
        )
    if state.team_runs >= MAX_TEAM_RUNS:
        st.warning(f"Ліміт {MAX_TEAM_RUNS} запусків команди за сесію вичерпано.")
    status_area = st.container()
    # Порожнє місце одразу замінює попередній результат: поки команда працює,
    # на екрані немає старих кнопок, натискання яких перезапускає скрипт.
    result_area = st.empty()
    if submitted and idea.strip():
        # Якщо Streamlit перервав запуск (дія з віджетом під час роботи), форма
        # надсилається повторно: такий повтор не рахуємо як новий запуск.
        replay = state.get("pending_idea") == idea.strip()
        if not replay:
            state.team_runs += 1
        state.pending_idea = idea.strip()
        label = (
            "Попередній запуск перервано, команда працює знову…"
            if replay
            else "Команда працює…"
        )
        with status_area, st.status(label, expanded=True) as status:

            def show(event: dict) -> None:
                base = event["node"].split("@")[0]
                if base in NODE_LABELS:
                    route = f" → {event['route']}" if event["route"] else ""
                    status.write(f"{NODE_LABELS[base]}{route}")

            try:
                state.last_run = service.run_team(idea.strip(), on_event=show)
            except Exception:  # помилка API: наступне натискання — новий запуск
                state.pending_idea = None
                raise
            state.pending_idea = None
            status.update(label="Готово", state="complete", expanded=False)

    run = state.get("last_run")
    if run:
        with result_area.container():
            cols = st.columns(5)
            cols[0].metric("Чернеток", run.result.state.get("drafts", "—"))
            cols[1].metric("Викликів LLM", sum(run.result.llm_calls.values()))
            cols[2].metric("Токенів", run.result.tokens)
            cols[3].metric("Час, с", run.result.seconds)
            cols[4].metric("Зупинка", run.stop_reason or "—")
            if run.card:
                card_preview(run, service.worth_limit)
            st.markdown(run.report)
            if run.kb_sources:
                with st.expander("Фрагменти бази знань, які отримав дизайнер"):
                    for s in run.kb_sources:
                        st.markdown(f"- [{s['label']}]({s['url']})")
            if run.card:
                name = run.card.get("card_id") or "card"
                c1, c2 = st.columns(2)
                c1.download_button(
                    "Завантажити специфікацію .md", run.report, file_name=f"{name}.md"
                )
                c2.download_button(
                    "Завантажити CardData .json",
                    run.card_json,
                    file_name=f"{name}.json",
                    mime="application/json",
                )
                st.subheader("Перевірка людиною")
                reviewer = st.text_input("Ваше ім'я")
                confirmed = st.checkbox("Я перевірив ефекти, числа і текст карти")
                saved = state.saved.get(run.run_id)
                if st.button(
                    "Зберегти в Obsidian (Inbox)",
                    disabled=bool(saved) or not (confirmed and reviewer.strip()),
                ):
                    saved = service.save_card(run, reviewer).name
                    state.saved[run.run_id] = saved
                if not saved and not (confirmed and reviewer.strip()):
                    # Знахідка оцінювання з умовними персонами: неактивна кнопка без пояснення
                    st.caption(
                        "Щоб зберегти карту, вкажіть ім'я і підтвердьте перевірку."
                    )
                if saved:
                    st.success(
                        f"Збережено: Inbox/{saved}. "
                        "Переіндексуйте базу знань: uv run python -m kb.indexer"
                    )
            st.feedback(
                "thumbs",
                key=f"rate_{run.run_id}",
                on_change=save_rating,
                args=(run.run_id,),
            )

# ---------------------------------------------------------------- Історія
with tab_history:
    summary = service.summary()
    cols = st.columns(5)
    cols[0].metric("Запусків", summary["runs"] or 0)
    cols[1].metric("Сер. викликів LLM", round(summary["avg_calls"] or 0, 1))
    cols[2].metric("Сер. час, с", round(summary["avg_seconds"] or 0, 1))
    share = summary["positive_share"]
    cols[3].metric("Позитивних оцінок", "—" if share is None else f"{share:.0%}")
    cols[4].metric("Збережено в базу знань", summary["saved"] or 0)
    rows = service.runs()
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.download_button(
            "Експорт CSV", service.history_csv(), file_name="runs.csv", mime="text/csv"
        )
    else:
        st.caption("Запусків ще немає.")

# Бічну панель малюємо останньою, щоб лічильник уже враховував поточний запуск
with st.sidebar:
    st.header("Робоче місце геймдизайнера")
    st.caption("Гра InsideTheScreen · етап ЖЦ ПЗ: 3 Проєктування (ігровий контент)")
    st.metric("Запусків команди в сесії", f"{state.team_runs} / {MAX_TEAM_RUNS}")
    st.caption(f"Сховище Obsidian: {service.vault_name or 'не налаштовано'}")
