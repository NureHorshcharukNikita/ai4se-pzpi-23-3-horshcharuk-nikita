"""Просунуто: граф проти координатора на трьох запитах у трьох повторах.

uv run python -m eval.compare_coordinator -> eval/coordinator.csv
"""

import asyncio
import csv
import json
from pathlib import Path

from run_cli import run_once

HERE = Path(__file__).parent
REQUEST_IDS = ["R1", "R3", "R5"]
REPEATS = 3
EXPERTS = {"design_expert", "balance_expert", "text_expert"}


def experts_used(result: dict) -> str:
    """Кого з експертів залучив координатор (за авторами подій)."""
    return ",".join(sorted({s["author"] for s in result["trace"]} & EXPERTS)) or "-"


async def compare(
    team, coordinator, requests: list[dict], pause: float = 20.0
) -> list[dict]:
    rows = []
    for item in requests:
        for repeat in range(1, REPEATS + 1):
            for system, agent in (("graph", team), ("coordinator", coordinator)):
                result = await run_once(agent, item["request"])
                rows.append(
                    {
                        "id": item["id"],
                        "repeat": repeat,
                        "system": system,
                        "experts": experts_used(result)
                        if system == "coordinator"
                        else "all",
                        "drafts": result["state"].get("drafts", ""),
                        "llm_calls": sum(result["llm_calls"].values()),
                        "tokens": sum(result["tokens"].values()),
                        "seconds": result["seconds"],
                    }
                )
                print(rows[-1])
                await asyncio.sleep(pause)
    return rows


def main() -> None:
    from google.adk.models import Gemini
    from google.genai import types

    from app.agent import MODEL, build_workflow
    from app.coordinator import build_coordinator

    model = Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3))
    all_requests = json.loads((HERE / "requests.json").read_text(encoding="utf-8"))
    requests = [r for r in all_requests if r["id"] in REQUEST_IDS]
    rows = asyncio.run(
        compare(build_workflow(model), build_coordinator(model), requests)
    )
    with open(HERE / "coordinator.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    for request_id in REQUEST_IDS:
        choices = {
            r["experts"]
            for r in rows
            if r["id"] == request_id and r["system"] == "coordinator"
        }
        print(f"{request_id}: вибір експертів у {REPEATS} повторах - {sorted(choices)}")


if __name__ == "__main__":
    main()
