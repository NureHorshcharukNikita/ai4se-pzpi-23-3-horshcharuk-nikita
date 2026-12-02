"""Експеримент: команда агентів проти одного агента на тих самих запитах.

uv run python -m eval.run_experiment -> eval/results.csv, eval/reports/*.md
"""

import asyncio
import csv
import json
from pathlib import Path

from app.nodes import WORTH_PER_AP_LIMIT, format_issues, render_report, worth_per_ap
from run_cli import run_once

HERE = Path(__file__).parent


def metrics(state: dict, result: dict) -> dict:
    """Детерміновані ознаки якості результату + вартість."""
    card = state.get("card") or {}
    balance = state.get("balance_review") or {}
    text = state.get("text_review") or {}
    per_ap = worth_per_ap(card) if card else None
    return {
        "effects": len(card.get("instant_effects", []))
        + len(card.get("status_effects", [])),
        "format_issues": len(format_issues(card)) if card else None,
        "worth_per_ap": per_ap,
        "within_budget": per_ap is not None and per_ap <= WORTH_PER_AP_LIMIT,
        "power": balance.get("power"),
        "balance_issues": len(balance.get("issues", [])),
        "clarity": text.get("clarity"),
        "assumptions": len(card.get("assumptions", [])),
        "drafts": state.get("drafts", 1),
        "stop_reason": state.get("stop_reason", "single call"),
        "llm_calls": sum(result["llm_calls"].values()),
        "tokens": sum(result["tokens"].values()),
        "seconds": result["seconds"],
    }


async def experiment(
    team, solo, requests: list[dict], pause: float = 20.0
) -> list[dict]:
    rows = []
    (HERE / "reports").mkdir(exist_ok=True)
    for item in requests:
        for system, agent in (("team", team), ("solo", solo)):
            result = await run_once(agent, item["request"])
            state = result["state"]
            if system == "solo":
                state = {
                    **(state.get("solo") or {}),
                    "drafts": 1,
                    "stop_reason": "single call",
                }
            report = state.get("report") or render_report(state)
            (HERE / "reports" / f"{item['id']}_{system}.md").write_text(
                report, encoding="utf-8"
            )
            rows.append({"id": item["id"], "system": system, **metrics(state, result)})
            print(rows[-1])
            await asyncio.sleep(
                pause
            )  # пауза між запусками: ліміти безкоштовного рівня
    return rows


def main() -> None:
    from google.adk.models import Gemini
    from google.genai import types

    from app.agent import MODEL, build_workflow
    from app.baseline import build_solo_agent

    model = Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3))
    requests = json.loads((HERE / "requests.json").read_text(encoding="utf-8"))
    rows = asyncio.run(
        experiment(build_workflow(model), build_solo_agent(model), requests)
    )
    with open(HERE / "results.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
