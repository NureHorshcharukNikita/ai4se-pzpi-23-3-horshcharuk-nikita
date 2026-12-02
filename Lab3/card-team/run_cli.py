"""Запуск системи з термінала зі збереженням звіту і трасування.

uv run python run_cli.py "ідея карти" [--mode team|solo|coordinator] [--human]
"""

import argparse
import asyncio
import json
import time
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

from dotenv import load_dotenv
from google.adk import Workflow
from google.adk.apps import App, ResumabilityConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

load_dotenv(Path(__file__).parent / ".env")

APP_NAME = "card_team"
REQUEST_INPUT = "adk_request_input"  # виклик, яким граф просить відповідь людини

AnswerFn = Callable[[str], dict]


async def run_once(agent, request: str, answer: AnswerFn | None = None) -> dict:
    """Виконує агента або граф один раз і повертає стан, трасування і метрики.

    answer(повідомлення) -> відповідь людини; потрібна лише графу з human_in_loop.
    """
    # Пауза на відповідь людини потребує застосунку, який можна відновити
    resumable = ResumabilityConfig(is_resumable=True) if answer else None
    app = App(name=APP_NAME, root_agent=agent, resumability_config=resumable)
    runner = InMemoryRunner(app=app)
    session = await runner.session_service.create_session(
        app_name=APP_NAME, user_id="student"
    )
    trace, calls, tokens = [], defaultdict(int), defaultdict(int)
    started = time.perf_counter()
    message = types.Content(role="user", parts=[types.Part(text=request)])
    invocation_id = None
    while message is not None:
        pending = []
        async for event in runner.run_async(
            user_id="student",
            session_id=session.id,
            new_message=message,
            invocation_id=invocation_id,
        ):
            text = ""
            if event.content and event.content.parts:
                text = "".join(p.text or "" for p in event.content.parts)
            route = event.actions.route if event.actions else None
            # Події вузлів-функцій мають автором сам граф; їх не рахуємо як виклики LLM
            from_model = (
                text
                and event.author != "user"
                and not (isinstance(agent, Workflow) and event.author == agent.name)
            )
            if event.usage_metadata or from_model:
                calls[event.author] += 1
            if event.usage_metadata:
                tokens[event.author] += event.usage_metadata.total_token_count or 0
            node = (event.node_info.path or "") if event.node_info else ""
            trace.append(
                {
                    "t": round(time.perf_counter() - started, 2),
                    "author": event.author,
                    "node": node.split("/")[-1],
                    "route": route,
                    "text": text[:300],
                }
            )
            for call in event.get_function_calls():
                if call.name == REQUEST_INPUT:
                    pending.append((call.id, (call.args or {}).get("message", "")))
                    invocation_id = event.invocation_id
        message = None
        if pending and answer is not None:  # людина відповідає, граф продовжує роботу
            parts = [
                types.Part(
                    function_response=types.FunctionResponse(
                        id=call_id, name=REQUEST_INPUT, response=answer(prompt)
                    )
                )
                for call_id, prompt in pending
            ]
            message = types.Content(role="user", parts=parts)
    session = await runner.session_service.get_session(
        app_name=APP_NAME, user_id="student", session_id=session.id
    )
    return {
        "state": dict(session.state),
        "trace": trace,
        "llm_calls": dict(calls),
        "tokens": dict(tokens),
        "seconds": round(time.perf_counter() - started, 2),
    }


def ask_in_terminal(message: str) -> dict:
    """Відповідь людини з термінала для вузла ask_human."""
    reply = input(f"\n{message} [y/n]: ").strip().lower()
    comment = input("Коментар: ").strip()
    return {"approve": reply.startswith(("y", "т")), "comment": comment}


def main() -> None:
    from google.adk.models import Gemini

    from app.agent import MODEL, build_workflow
    from app.baseline import build_solo_agent
    from app.coordinator import build_coordinator
    from app.nodes import render_report

    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    parser.add_argument(
        "--mode", choices=["team", "solo", "coordinator"], default="team"
    )
    parser.add_argument(
        "--human", action="store_true", help="ризикові карти підтверджує людина"
    )
    args = parser.parse_args()

    model = Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3))
    if args.mode == "team":
        agent = build_workflow(model, human_in_loop=args.human)
    elif args.mode == "solo":
        agent = build_solo_agent(model)
    else:
        agent = build_coordinator(model)
    answer = ask_in_terminal if args.human else None
    result = asyncio.run(run_once(agent, args.request, answer=answer))

    if args.mode == "coordinator":
        for step in result["trace"]:
            print(f"{step['t']:>6}s {step['author']:<16} {step['text'][:90]!r}")
        print(f"\nLLM calls: {result['llm_calls']}, time: {result['seconds']} s")
        report = next((s["text"] for s in reversed(result["trace"]) if s["text"]), "")
    else:
        state = result["state"]
        if args.mode == "solo" and "solo" in state:
            state = {**state["solo"], "drafts": 1, "stop_reason": "single call"}
        report = state.get("report") or render_report(state)
        print(report)
        print(
            f"\n[{args.mode}] LLM calls: {result['llm_calls']}, "
            f"tokens: {sum(result['tokens'].values())}, time: {result['seconds']} s"
        )

    out = Path("runs") / time.strftime("%Y%m%d_%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.mode}_report.md").write_text(report, encoding="utf-8")
    (out / f"{args.mode}_trace.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    print(f"saved: {out}")


if __name__ == "__main__":
    main()
