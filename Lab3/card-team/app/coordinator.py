"""Альтернативна архітектура: координатор сам вирішує, кого з експертів залучити.

На відміну від графа маршрут тут обирає LLM під час виконання.
"""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm

from .agents import GAME_RULES, LANGUAGE


def build_coordinator(model: BaseLlm | str) -> Agent:
    def expert(name: str, description: str, focus: str) -> Agent:
        return Agent(
            name=name,
            model=model,
            description=description,
            mode="single_turn",
            instruction=f"You are a {focus} of the card game InsideTheScreen. Answer the "
            f"delegated request briefly and concretely, max 8 bullet points.\n{GAME_RULES}\n{LANGUAGE}",
        )

    experts = [
        expert(
            "design_expert",
            "Designs a card: cost, effects, numbers, rules text.",
            "card designer",
        ),
        expert(
            "balance_expert", "Checks the card power for its cost.", "balance analyst"
        ),
        expert(
            "text_expert",
            "Checks the rules text: clarity, keywords, numbers.",
            "rules text editor",
        ),
    ]
    return Agent(
        name="coordinator",
        model=model,
        instruction=f"""
You coordinate a card design team: design_expert, balance_expert, text_expert.
For the user's card idea call only the experts whose competence is needed,
pass each of them a focused request, then merge their answers into one
consistent card description. Do not do the experts' work yourself.
Call each expert at most once.
{LANGUAGE}
""",
        sub_agents=experts,
    )
