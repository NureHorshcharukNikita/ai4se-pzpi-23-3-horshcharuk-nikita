"""Мультиагентна система «Команда проєктування карти» на графі ADK 2.x."""

import os

from google.adk import Workflow
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import (
    apply_human,
    ask_human,
    format_check,
    gate,
    intake,
    publish,
    reject,
    risk_check,
)

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")


def build_workflow(model: BaseLlm | str, human_in_loop: bool = False) -> Workflow:
    a = build_agents(model)
    reviews = JoinNode(name="reviews")  # чекає на обидві паралельні гілки
    if human_in_loop:  # просунуто: ризикові карти підтверджує людина
        finish = [
            (gate, {"revise": a["designer"], "publish": risk_check}),
            (risk_check, {"ask": ask_human, "publish": publish}),
            (ask_human, apply_human, publish),
        ]
    else:
        finish = [(gate, {"revise": a["designer"], "publish": publish})]
    return Workflow(
        name="card_team",
        max_concurrency=2,  # не більше двох агентів одночасно
        edges=[
            ("START", intake),
            (intake, {"ok": a["designer"], "reject": reject}),
            (a["designer"], format_check),
            (format_check, {"ok": (a["balance"], a["editor"]), "fix": a["designer"]}),
            (a["balance"], reviews),
            (a["editor"], reviews),
            (reviews, a["lead"], gate),
            *finish,
        ],
    )


root_agent = build_workflow(
    Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3))
)
app = App(root_agent=root_agent, name="app")
