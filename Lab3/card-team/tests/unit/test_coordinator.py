"""Координатор: делегування, яке обирає модель (тут — сценарій)."""

import asyncio
from collections.abc import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from app.coordinator import build_coordinator
from run_cli import run_once


class CallingLlm(BaseLlm):
    """Координатор викликає balance_expert, експерт відповідає, координатор підсумовує."""

    turn: int = 0

    async def generate_content_async(
        self, req, stream=False
    ) -> AsyncGenerator[LlmResponse, None]:
        instruction = str(req.config.system_instruction or "")
        if "You are a balance analyst" in instruction:
            part = types.Part(text="- 6 Damage за 1 очко дії - нормально")
        elif self.turn == 0:
            self.turn += 1
            part = types.Part(
                function_call=types.FunctionCall(
                    name="balance_expert",
                    args={"request": "Чи збалансована карта 6 Damage за 1?"},
                )
            )
        else:
            part = types.Part(text="Підсумок: карта збалансована.")
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


def test_coordinator_delegates_to_one_expert():
    result = asyncio.run(
        run_once(
            build_coordinator(CallingLlm(model="scripted")),
            "Чи збалансована карта 6 Damage?",
        )
    )
    authors = [s["author"] for s in result["trace"]]
    assert "balance_expert" in authors
    assert "design_expert" not in authors and "text_expert" not in authors
    assert result["trace"][-1]["text"].startswith("Підсумок")
