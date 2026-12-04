"""Детерміновані вузли графа: перевірки, баланс і маршрутизація без LLM."""

import re

from google.adk import Context, Event
from google.adk.events.request_input import RequestInput

from .schemas import HumanDecision

MAX_DRAFTS = 3  # скільки разів дизайнер може переробити карту
MAX_REQUEST_CHARS = 1500
WORTH_PER_AP_LIMIT = 18  # 63 з 64 карт гри вкладаються в цю межу
RISK_PER_AP = 14  # сильніші карти публікують лише після підтвердження людини

# Коефіцієнти з BalanceConfig гри InsideTheScreen (Balance.EffectsWorth)
INSTANT_WORTH = {"damage": 1.0, "armor": 0.8, "heal": 1.2, "draw_cards": 0.0}
DOT_STATUSES = {"poison", "burning", "bleeding"}
ALL_TARGETS = {"all_enemies", "all_allies"}
ALL_TARGETS_MULTIPLIER = 1.8

VALUE_LIMITS = {"stunned": (1, 3), "weakened": (5, 75)}  # інші статуси: 1-20
SNAKE_CASE = re.compile(r"^[a-z][a-z0-9_]*$")


def as_text(node_input) -> str:
    """Перше повідомлення графа надходить як types.Content, а не рядок."""
    if hasattr(node_input, "parts"):
        return "".join(p.text or "" for p in node_input.parts or [])
    return str(node_input or "")


def card_worth(card: dict) -> float:
    """Цінність ефектів карти за формулою Balance.EffectsWorth гри."""
    worth = 0.0
    for effect in card.get("instant_effects") or []:
        mult = ALL_TARGETS_MULTIPLIER if effect.get("target") in ALL_TARGETS else 1.0
        worth += (
            effect.get("value", 0) * INSTANT_WORTH.get(effect.get("kind"), 0.0) * mult
        )
    for status in card.get("status_effects") or []:
        name = status.get("status")
        value = status.get("value", 0)
        turns = max(1, status.get("duration", 1))
        stacks = max(1, status.get("stacks", 1))
        if name in DOT_STATUSES:
            points = value * turns * stacks * 0.8
        elif name == "regeneration":
            points = value * turns * stacks * 1.0
        elif name == "stunned":
            points = max(1, value) * stacks * 6.0
        else:  # weakened, sharpened: у формулі гри цінності не мають
            points = 0.0
        mult = ALL_TARGETS_MULTIPLIER if status.get("target") in ALL_TARGETS else 1.0
        worth += points * mult
    return round(worth, 1)


def worth_per_ap(card: dict) -> float:
    return round(card_worth(card) / max(1, card.get("cost", 1)), 1)


def intake(ctx: Context, node_input) -> Event:
    """Перевіряє ідею карти і готує стан."""
    text = as_text(node_input).strip()
    ctx.state["drafts"] = 0
    ctx.state["feedback"] = ""
    ctx.state["format_issues"] = []
    if len(text) < 15:
        return Event(
            route="reject", output="Опишіть ідею карти щонайменше одним реченням."
        )
    if len(text) > MAX_REQUEST_CHARS:
        return Event(
            route="reject",
            output=f"Опис довший за {MAX_REQUEST_CHARS} символів; скоротіть його.",
        )
    ctx.state["request"] = text
    return Event(route="ok", output=text)


def format_issues(card: dict) -> list[str]:
    """Формальні вимоги до карти, які перевіряє код, а не модель."""
    issues = []
    if not SNAKE_CASE.match(str(card.get("card_id", ""))):
        issues.append("card_id має бути у snake_case латиницею.")
    cost = card.get("cost")
    if not isinstance(cost, int) or not 0 <= cost <= 3:
        issues.append(f"Вартість має бути від 0 до 3, отримано {cost}.")
    if not 1 <= len(card.get("categories") or []) <= 3:
        issues.append("Потрібно 1-3 категорії.")
    instants = card.get("instant_effects") or []
    statuses = card.get("status_effects") or []
    if not 1 <= len(instants) + len(statuses) <= 3:
        issues.append(f"Потрібно 1-3 ефекти, отримано {len(instants) + len(statuses)}.")
    for effect in instants:
        if not 1 <= effect.get("value", 0) <= 30:
            issues.append(f"Значення ефекту {effect.get('kind')} має бути від 1 до 30.")
    for status in statuses:
        low, high = VALUE_LIMITS.get(status.get("status"), (1, 20))
        if not low <= status.get("value", 0) <= high:
            issues.append(
                f"Значення статусу {status.get('status')} має бути від {low} до {high}."
            )
        if not 1 <= status.get("duration", 0) <= 5:
            issues.append(
                f"Тривалість статусу {status.get('status')} має бути від 1 до 5 ходів."
            )
        if not 1 <= status.get("stacks", 0) <= 3:
            issues.append(f"Стеків статусу {status.get('status')} має бути від 1 до 3.")
    numbers = set(re.findall(r"\d+", str(card.get("description", ""))))
    for item in instants + statuses:
        if str(item.get("value")) not in numbers:
            name = item.get("kind") or item.get("status")
            issues.append(
                f"Число {item.get('value')} ефекту {name} відсутнє в тексті карти."
            )
    per_ap = worth_per_ap(card)
    if per_ap > WORTH_PER_AP_LIMIT:
        issues.append(
            f"Цінність {per_ap} на очко дії перевищує межу {WORTH_PER_AP_LIMIT}: "
            "зменшіть значення або збільште вартість."
        )
    return issues


def format_check(ctx: Context, node_input) -> Event:
    """Guardrail після дизайнера: невалідну карту повертаємо без витрат на рецензентів."""
    card = node_input or {}
    ctx.state["drafts"] = ctx.state.get("drafts", 0) + 1
    ctx.state["worth"] = card_worth(card)
    ctx.state["worth_per_ap"] = worth_per_ap(card)
    issues = format_issues(card)
    if issues and ctx.state["drafts"] < MAX_DRAFTS:
        ctx.state["feedback"] = "Виправ карту: " + " ".join(issues)
        return Event(route="fix", output=issues)
    ctx.state["format_issues"] = issues  # на останній спробі лише фіксуємо
    return Event(route="ok", output=card)


def gate(ctx: Context, node_input) -> Event:
    """Рішення провідного дизайнера + ліміт ітерацій -> куди йти далі."""
    verdict = node_input or {}
    if verdict.get("decision") == "APPROVE":
        ctx.state["stop_reason"] = "approved"
        return Event(route="publish", output=verdict)
    if ctx.state.get("drafts", 0) >= MAX_DRAFTS:
        ctx.state["stop_reason"] = "max_drafts"
        return Event(route="publish", output=verdict)
    ctx.state["feedback"] = "; ".join(verdict.get("comments", []))
    return Event(route="revise", output=verdict)


def risk_reasons(card: dict) -> list[str]:
    """Чому карту варто показати людині перед публікацією."""
    reasons = []
    if any(s.get("status") == "stunned" for s in card.get("status_effects") or []):
        reasons.append("карта оглушує, тобто забирає в противника ходи")
    if worth_per_ap(card) > RISK_PER_AP:
        reasons.append(
            f"цінність {worth_per_ap(card)} на очко дії більша за {RISK_PER_AP}"
        )
    if card.get("cost") == 0:
        reasons.append("карта нічого не коштує")
    return reasons


def risk_check(ctx: Context, node_input) -> Event:
    """Людина в циклі (просунуто): ризикові карти йдуть на підтвердження."""
    reasons = risk_reasons(ctx.state.get("card") or {})
    if reasons:
        ctx.state["risk_reasons"] = reasons
        return Event(route="ask", output=reasons)
    return Event(route="publish", output=node_input)


def ask_human(ctx: Context, node_input) -> RequestInput:
    card = ctx.state.get("card") or {}
    return RequestInput(
        message=f"Карта {card.get('name', '?')}: "
        + "; ".join(node_input or [])
        + ". Опублікувати?",
        response_schema=HumanDecision,
    )


def apply_human(ctx: Context, node_input) -> Event:
    """Відповідь людини стає входом цього вузла."""
    decision = node_input or {}
    ctx.state["human_decision"] = decision
    if not decision.get("approve"):
        ctx.state["stop_reason"] = "rejected_by_human"
    return Event(output=decision)


def render_report(state: dict) -> str:
    """Збирає підсумковий Markdown зі стану сесії."""
    card = state.get("card") or {}
    balance = state.get("balance_review") or {}
    text = state.get("text_review") or {}
    verdict = state.get("verdict") or {}
    effects = [
        f"- {e.get('kind')} {e.get('value')} → {e.get('target')}"
        for e in card.get("instant_effects", [])
    ] + [
        f"- {s.get('status')} {s.get('value')} × {s.get('stacks')} на {s.get('duration')} ход. → {s.get('target')}"
        for s in card.get("status_effects", [])
    ]
    lines = [
        f"# {card.get('name', 'Card')} (`{card.get('card_id', '?')}`)",
        "",
        f"**Вартість:** {card.get('cost', '?')} • **Категорії:** {', '.join(card.get('categories', []))}",
        "",
        f"> {card.get('description', '')}",
        "",
        f"*{card.get('flavor', '')}*",
        "",
        "## Ефекти",
        *effects,
        "",
        f"## Баланс (цінність {card_worth(card)}, {worth_per_ap(card)} на очко дії)",
        f"Оцінка аналітика: {balance.get('power', '?')}",
        *[f"- {i}" for i in balance.get("issues", [])],
        "",
        f"## Текст карти (зрозумілість {text.get('clarity', '?')}/5)",
        *[f"- {i}" for i in text.get("issues", [])],
        "",
        "## Припущення",
        *[f"- {a}" for a in card.get("assumptions", [])],
        "",
        "## Рішення",
        (
            f"{verdict.get('decision', '?')}, чернеток: {state.get('drafts', 0)} "
            f"(причина зупинки: {state.get('stop_reason', '?')})."
        ),
    ]
    if verdict.get("decision") != "APPROVE" and verdict.get("comments"):
        lines += [
            "",
            "Невиконані зауваження:",
            *[f"- {c}" for c in verdict["comments"]],
        ]
    if state.get("format_issues"):
        lines += ["", "Порушення формату:", *[f"- {i}" for i in state["format_issues"]]]
    human = state.get("human_decision")
    if human is not None:
        verdict_text = "підтвердила" if human.get("approve") else "відхилила"
        lines += [
            "",
            f"Людина {verdict_text} публікацію: {human.get('comment') or 'без коментаря'}.",
        ]
    return "\n".join(lines)


def publish(ctx: Context, node_input) -> Event:
    report = render_report(ctx.state.to_dict())
    ctx.state["report"] = report
    return Event(message=report, output=report)


def reject(ctx: Context, node_input) -> Event:
    return Event(message=f"Запит відхилено: {node_input}", output=None)
