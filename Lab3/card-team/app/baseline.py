"""Базова лінія: один агент виконує роботу всієї команди за один виклик."""

from google.adk import Agent
from google.adk.models.base_llm import BaseLlm
from pydantic import BaseModel

from .agents import GAME_RULES, LANGUAGE
from .schemas import BalanceReview, CardSpec, TextReview


class SoloResult(BaseModel):
    card: CardSpec
    balance_review: BalanceReview
    text_review: TextReview


def build_solo_agent(model: BaseLlm | str) -> Agent:
    return Agent(
        name="solo",
        model=model,
        instruction=f"""
You are a whole card design team of the game InsideTheScreen in one person.
For the card idea:
1) as a card designer create ONE card: cost 0-3, 1-3 categories, 1-3 effects in total,
   rules text that names every effect with its number; ideas the game cannot do go
   into assumptions;
2) as a balance analyst rate its power for the cost, list issues and number changes;
3) as a rules text editor rate clarity 1-5, list issues and give an improved description.
{GAME_RULES}
{LANGUAGE}
""",
        output_schema=SoloResult,
        output_key="solo",
    )
