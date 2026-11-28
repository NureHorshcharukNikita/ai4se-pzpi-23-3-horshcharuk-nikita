"""Компонент прийняття рішень: LLM як політика policy(state) -> action."""

import json
import os

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from .errors import DecisionError, ModelCallError

load_dotenv()

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

AGENT_INSTRUCTION = """
You are the decision component of a small AI agent that explains battle statuses
of the turn-based card game InsideTheScreen.
You do not chat. On every call you choose exactly one action.

Available actions:
1. lookup_status
   Use it when verified information about a battle status of the game is needed.
   Arguments: {"name": string}  e.g. "poison", "stunned", "regeneration"
2. list_statuses_by_kind
   Use it when the goal asks about a group of statuses without naming them.
   Arguments: {"kind": string}  one of "periodic-damage", "control",
   "damage-modifier", "healing", "revive"
3. finish
   Use it when the verified observations are enough to reach the goal,
   or when the environment reported that the information does not exist.
   Arguments: {"answer": string}  final answer in Ukrainian

Return valid JSON only:
{"action": "lookup_status | list_statuses_by_kind | finish",
 "arguments": {...},
 "decision_summary": "one short sentence: why this action"}

Rules:
- Look up every status mentioned in the goal separately, one status per step.
- If the goal names a group of statuses, call list_statuses_by_kind first,
  then look up every status from the returned list.
- Use only facts from VERIFIED OBSERVATIONS in the final answer.
- If an observation starts with NOT_FOUND, say the information is missing; do not invent it.
- If an observation starts with ERROR, fix your previous decision.
- Do not repeat a lookup that is already present in the observations.
- A general question that does not name a specific status needs no lookup.
- decision_summary is one sentence; do not reveal hidden chain-of-thought.
"""

_client: genai.Client | None = None


def get_client() -> genai.Client:
    """Лінива ініціалізація: тести без мережі імпортують модуль без ключа."""
    global _client
    if _client is None:
        _client = genai.Client()  # читає GEMINI_API_KEY з оточення
    return _client


def build_observation(
    goal: str, observations: list[str], step: int, max_steps: int
) -> str:
    """OBSERVE: формує те, що бачить модель на поточному кроці."""
    known = "\n".join(f"- {item}" for item in observations) or "None yet."
    return (
        f"GOAL:\n{goal}\n\n"
        f"CURRENT STEP: {step} of {max_steps}\n\n"
        f"VERIFIED OBSERVATIONS:\n{known}\n\n"
        "AVAILABLE ACTIONS: lookup_status, list_statuses_by_kind, finish\n"
        "Choose the next action."
    )


def parse_decision(text: str | None) -> dict:
    """Перетворює текст відповіді моделі на словник або піднімає DecisionError."""
    try:
        decision = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise DecisionError(f"invalid JSON from model: {exc}") from exc
    if not isinstance(decision, dict):
        raise DecisionError("decision must be a JSON object")
    return decision


def get_decision(goal: str, observations: list[str], step: int, max_steps: int) -> dict:
    """REASON: один виклик LLM повертає одне структуроване рішення."""
    prompt = build_observation(goal, observations, step, max_steps)
    try:
        response = get_client().models.generate_content(
            model=MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=AGENT_INSTRUCTION,
                response_mime_type="application/json",
            ),
        )
    except genai_errors.APIError as exc:
        # 429 (ліміт запитів) і 5xx (збій сервера) минають самі: виклик варто повторити
        if exc.code == 429 or (exc.code or 0) >= 500:
            raise ModelCallError(f"HTTP {exc.code} from Gemini API") from exc
        raise
    return parse_decision(response.text)
