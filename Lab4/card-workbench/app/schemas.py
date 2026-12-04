"""Контракти даних між агентами: кожен агент повертає JSON за схемою."""

from typing import Literal

from pydantic import BaseModel, Field

EffectKind = Literal["damage", "armor", "heal", "draw_cards"]
StatusId = Literal[
    "poison", "burning", "bleeding", "stunned", "weakened", "sharpened", "regeneration"
]
Target = Literal["enemy", "all_enemies", "self", "all_allies"]
Category = Literal[
    "Damage",
    "Healing",
    "Armor",
    "Burning",
    "Poison",
    "Bleeding",
    "Regeneration",
    "Mind",
    "Resource",
    "Misc",
]


class InstantEffect(BaseModel):
    kind: EffectKind = Field(description="What happens at once when the card is played")
    value: int = Field(
        description="Damage, armor or heal points, or the number of cards to draw"
    )
    target: Target


class StatusEffect(BaseModel):
    status: StatusId
    value: int = Field(
        description="Damage or heal per turn, action points lost (stunned), "
        "percent of damage (weakened) or extra damage per hit (sharpened)"
    )
    duration: int = Field(description="Number of turns the status lasts")
    stacks: int = Field(description="Number of stacks applied")
    target: Target


class CardSpec(BaseModel):
    card_id: str = Field(description="snake_case identifier, e.g. poisoned_dagger")
    name: str = Field(description="Card name in English, e.g. Poisoned Dagger")
    cost: int = Field(description="Action points needed to play the card, 0-3")
    categories: list[Category] = Field(description="1-3 categories of the card")
    instant_effects: list[InstantEffect] = Field(description="Effects applied at once")
    status_effects: list[StatusEffect] = Field(description="Statuses the card applies")
    description: str = Field(
        description="Rules text in English with every number, e.g. 'Deal 4 Damage. Apply 2 Poison for 3 turns.'"
    )
    flavor: str = Field(description="One-sentence shop description in English")
    assumptions: list[str] = Field(
        description="Assumptions and open questions about the idea"
    )


class BalanceReview(BaseModel):
    power: Literal["weak", "fair", "strong", "overpowered"] = Field(
        description="Power of the card for its cost compared to typical cards"
    )
    issues: list[str] = Field(description="Balance problems: numbers, cost, targets")
    suggestions: list[str] = Field(description="Concrete number or cost changes")


class TextReview(BaseModel):
    clarity: int = Field(ge=1, le=5, description="1 = confusing, 5 = clear at a glance")
    issues: list[str] = Field(
        description="Mismatches between the text and the effects, unclear wording"
    )
    suggested_description: str = Field(description="Improved rules text in English")


class Verdict(BaseModel):
    decision: Literal["APPROVE", "REVISE"]
    comments: list[str] = Field(
        description="Specific changes the card designer must make"
    )


class HumanDecision(BaseModel):
    approve: bool = Field(description="true - publish the card, false - reject it")
    comment: str = Field(default="", description="Why the card is approved or rejected")
