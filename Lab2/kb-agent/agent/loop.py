"""Цикл агента ЛР 1, у якому середовищем стала база знань.

Observe -> Reason -> Validate -> Act -> Update -> Evaluate.
Змінилися середовище (KnowledgeTools замість словника статусів) і диспетчер;
ліміти, повтори при збоях API і трасування залишилися з ЛР 1.
"""

import time
from collections.abc import Callable

from kb.tools import KnowledgeTools

from .errors import DecisionError, ModelCallError
from .reasoning import get_decision
from .state import AgentState
from .validator import validate_decision

# Найдовша очікувана траєкторія - порівняння трьох тем:
# 3 x search_knowledge + read_note + finish = 5 кроків; ще 3 - запас на
# переформулювання після NOT_FOUND і виправлення після ERROR.
MAX_STEPS = 8
# Бюджет звернень до моделі на один запуск, разом з повторами після збоїв API.
MAX_LLM_CALLS = 12
# Скільки разів повторити виклик у межах кроку при HTTP 429 / 5xx і пауза між спробами.
API_RETRIES = 2
RETRY_PAUSE_S = 10
# Довге спостереження обрізаємо: повна нотатка не повинна займати весь контекст.
MAX_OBSERVATION_CHARS = 6000

# Функцію рішень передають параметром: у тестах її замінює сценарій без LLM
DecideFn = Callable[[str, list[str], int, int], dict]


def execute_action(
    decision: dict, state: AgentState, tools: KnowledgeTools
) -> str | None:
    """Dispatcher: перевірене рішення -> виклик методу бази знань."""
    action = decision["action"]
    args = decision["arguments"]
    if action == "search_knowledge":
        return tools.search_knowledge(args["query"], args.get("tag"))
    if action == "read_note":
        return tools.read_note(args["path"])
    if action == "finish":
        state.final_answer = args["answer"]
        state.finished = True
        state.stop_reason = "finish"
        return None
    raise DecisionError(f"no handler for action {action!r}")


def ask_model(
    state: AgentState, decide: DecideFn, max_steps: int, max_llm_calls: int
) -> dict:
    """OBSERVE + REASON з повторами при тимчасових збоях API.

    Кожна спроба - окремий виклик LLM, тому llm_calls росте і на невдалих спробах.
    """
    for attempt in range(1, API_RETRIES + 2):
        if state.llm_calls >= max_llm_calls:
            break
        state.llm_calls += 1
        try:
            return decide(state.goal, state.observations, state.step, max_steps)
        except ModelCallError as exc:
            print(f"  RETRY {attempt}: {exc}")
            if attempt <= API_RETRIES:
                time.sleep(RETRY_PAUSE_S)
    raise DecisionError("no decision: model is unavailable or MAX_LLM_CALLS is reached")


def stop(state: AgentState, reason: str, message: str) -> None:
    state.finished = True
    state.stop_reason = reason
    state.final_answer = message


def print_step(record: dict) -> None:
    print(f"\nSTEP {record['step']}")
    print(f"  ACTION:      {record['action']} {record['arguments'] or ''}")
    if record.get("decision_summary"):
        print(f"  DECISION:    {record['decision_summary']}")
    if record["observation"] is not None:
        first = record["observation"].splitlines()[0][:110]
        print(f"  OBSERVATION: {first} ... ({len(record['observation'])} chars)")


def run_agent(
    goal: str,
    tools: KnowledgeTools,
    decide: DecideFn = get_decision,
    max_steps: int = MAX_STEPS,
    max_llm_calls: int = MAX_LLM_CALLS,
) -> AgentState:
    state = AgentState(goal=goal)
    while not state.finished:
        # EVALUATE (бюджет): обидва ліміти перевіряють до нового виклику LLM
        if state.step >= max_steps:
            stop(
                state,
                "max_steps",
                f"Агент зупинився: вичерпано ліміт кроків ({max_steps}) "
                "без фінальної відповіді.",
            )
            break
        if state.llm_calls >= max_llm_calls:
            stop(
                state,
                "max_llm_calls",
                f"Агент зупинився: вичерпано ліміт викликів LLM ({max_llm_calls}).",
            )
            break

        state.step += 1
        record: dict = {"step": state.step}
        decision: dict | None = None
        started = time.perf_counter()
        try:
            decision = ask_model(
                state, decide, max_steps, max_llm_calls
            )  # OBSERVE + REASON
            validate_decision(decision)  # VALIDATE
            observation = execute_action(decision, state, tools)  # ACT
            record.update(
                action=decision["action"],
                arguments=decision["arguments"],
                decision_summary=decision.get("decision_summary", ""),
            )
        except DecisionError as exc:
            # Помилка стає спостереженням, і модель отримує шанс виправитися
            observation = f"ERROR: {exc}"
            record.update(
                action="rejected",
                arguments=None,
                decision_summary="",
                rejected=decision,
            )

        if observation is not None and len(observation) > MAX_OBSERVATION_CHARS:
            observation = observation[:MAX_OBSERVATION_CHARS] + "\n[...truncated]"
        record["observation"] = observation
        record["seconds"] = round(time.perf_counter() - started, 2)
        state.trace.append(record)
        if observation is not None:
            state.observations.append(observation)  # UPDATE STATE
        print_step(record)
    return state
