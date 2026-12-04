"""Команда проєктування карти (ЛР 3) + вузол контексту з бази знань (ЛР 2)."""

import os
import re
from collections.abc import Callable

from google.adk import Context, Event, Workflow
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import JoinNode
from google.genai import types

from .agents import build_agents
from .nodes import format_check, gate, intake, publish, reject

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# Другий, сталий запит: загальні правила карт потрібні дизайнеру для будь-якої ідеї
RULES_QUERY = (
    "Як застосовуються ефекти карти, як обирається ціль ефекту "
    "і що відбувається, якщо очок дій не вистачає?"
)
FRAGMENT = re.compile(r"<fragment .*?</fragment>", re.DOTALL)

KbSearch = Callable[[str], str]


def collect_context(kb_search: KbSearch, request: str) -> str:
    """Фрагменти за ідеєю карти і за правилами карт, без повторів."""
    blocks: list[str] = []
    for query in (request, RULES_QUERY):
        for block in FRAGMENT.findall(kb_search(query)):
            if block not in blocks:
                blocks.append(block)
    return "\n".join(blocks) if blocks else "NOT_FOUND: no relevant notes"


def build_workflow(model: BaseLlm | str, kb_search: KbSearch | None = None) -> Workflow:
    a = build_agents(model)
    reviews = JoinNode(name="reviews")  # чекає на обидві паралельні гілки

    def retrieve_context(ctx: Context, node_input) -> Event:
        """Детермінований RAG-крок: правила гри з бази знань до дизайнера карти."""
        request = ctx.state.get("request", "")
        ctx.state["kb_context"] = (
            collect_context(kb_search, request)
            if kb_search
            else "NOT_FOUND: no knowledge base"
        )
        return Event(output=node_input)

    return Workflow(
        name="card_team",
        max_concurrency=2,  # не більше двох агентів одночасно
        edges=[
            ("START", intake),
            (intake, {"ok": retrieve_context, "reject": reject}),
            (retrieve_context, a["designer"]),
            (a["designer"], format_check),
            (format_check, {"ok": (a["balance"], a["editor"]), "fix": a["designer"]}),
            (a["balance"], reviews),
            (a["editor"], reviews),
            (reviews, a["lead"], gate),
            (gate, {"revise": a["designer"], "publish": publish}),
        ],
    )


def gemini() -> Gemini:
    """Модель з .env (читається під час виклику, після load_dotenv у сервісі)."""
    return Gemini(
        model=os.getenv("GEMINI_MODEL", MODEL),
        retry_options=types.HttpRetryOptions(attempts=3),
    )
