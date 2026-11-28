# ruff: noqa: RUF001, RUF002
"""Середовище агента: статусні ефекти бойової системи гри InsideTheScreen.

Детермінований код без LLM. Факти перевірено за кодом і даними дипломного
проєкту InsideTheScreen (Unity):
- Assets/_Project/ScriptableObjects/Effects/Statuses/*.asset - налаштування статусів;
- Assets/_Project/Scripts/Effects/Status/*.cs - поведінка типів статусів;
- Assets/_Project/Scripts/Effects/Status/ActiveBattleStatus.cs - повторне накладання;
- Assets/_Project/Scripts/Characters/Components/StatusController.cs - зменшення тривалості;
- Assets/_Project/Scripts/Battle/Effects/Services/DefaultDamageService.cs - шкода;
- Assets/_Project/ScriptableObjects/Enemies/SkeletonWarrior/SkeletonWarriorData.asset.
Групи статусів (KINDS) відповідають класам поведінки: PeriodicDamageStatus, StunStatus,
DamageBoostStatus і WeakenedStatus, RegenerationStatus, DeathWardStatus.
"""

STATUSES: dict[str, str] = {
    "poison": (
        "Poison (отрута): періодична шкода - у кінці кожного ходу носія завдає "
        "Value × Stacks шкоди. Повторне накладання додає тривалість, а не стеки; "
        "Sharpened і Weakened на цю шкоду не впливають."
    ),
    "burning": (
        "Burning (горіння): періодична шкода - у кінці кожного ходу носія завдає "
        "Value × Stacks шкоди. Повторне накладання додає тривалість, а не стеки; "
        "Sharpened і Weakened на цю шкоду не впливають."
    ),
    "bleeding": (
        "Bleeding (кровотеча): періодична шкода - у кінці кожного ходу носія "
        "завдає Value × Stacks шкоди. Повторне накладання додає стеки, а тривалість "
        "стає більшою з двох значень."
    ),
    "stunned": (
        "Stunned (оглушення): на початку свого ходу носій втрачає Value × Stacks "
        "очок дії. Гравець починає хід з меншим запасом очок, а ворог скасовує "
        "частину запланованих дій; повторне накладання додає стеки."
    ),
    "weakened": (
        "Weakened (ослаблення): прямі удари носія завдають на Value відсотків менше "
        "шкоди. Періодичну шкоду (Poison, Burning, Bleeding), яку накладає носій, "
        "статус не зменшує; повторне накладання додає тривалість."
    ),
    "sharpened": (
        "Sharpened (загострення): кожен прямий удар носія завдає на Value × Stacks "
        "більше шкоди. Періодичну шкоду статус не підсилює; повторне накладання "
        "додає тривалість."
    ),
    "regeneration": (
        "Regeneration (регенерація): у кінці кожного ходу носія відновлює "
        "Value × Stacks здоров'я. Повторне накладання додає тривалість."
    ),
    "undying": (
        "Undying (невмирущість): постійний статус, який діє весь бій; з ним "
        "починає бій ворог Skeleton Warrior. Коли здоров'я носія мало б упасти "
        "до нуля, він повертається з 40 % максимального здоров'я і втрачає всі "
        "статуси, разом з Undying."
    ),
}

KINDS: dict[str, list[str]] = {
    "periodic-damage": ["poison", "burning", "bleeding"],
    "control": ["stunned"],
    "damage-modifier": ["sharpened", "weakened"],
    "healing": ["regeneration"],
    "revive": ["undying"],
}

NOT_FOUND = "NOT_FOUND"


def normalize_name(name: str) -> str:
    """Зводить ' Poison ', 'POISON', 'death_ward' до вигляду 'poison', 'death-ward'."""
    return name.strip().lower().replace(" ", "-").replace("_", "-")


def lookup_status(name: str) -> str:
    """Return verified information about one battle status of the InsideTheScreen game.

    Use it when the user asks about a specific status effect such as poison,
    burning, bleeding, stunned, weakened, sharpened, regeneration or undying.

    Args:
        name: identifier of the status in English, for example "poison" or "stunned".

    Returns:
        "<id>: <description>" or a line starting with NOT_FOUND.
    """
    key = normalize_name(name)
    if key not in STATUSES:
        return f"{NOT_FOUND}: no verified information about '{name}'."
    return f"{key}: {STATUSES[key]}"


def list_statuses_by_kind(kind: str) -> str:
    """Return identifiers of InsideTheScreen battle statuses that belong to one kind.

    Use it when the user asks about a group of statuses without naming them,
    for example statuses that deal damage over time; then look up each status.

    Args:
        kind: one of "periodic-damage", "control", "damage-modifier", "healing",
            "revive".

    Returns:
        "<kind>: <id>, <id>, ..." or a line starting with NOT_FOUND that lists
        the known kinds.
    """
    key = normalize_name(kind)
    if key not in KINDS:
        known = ", ".join(KINDS)
        return f"{NOT_FOUND}: unknown kind '{kind}'. Known kinds: {known}."
    return f"{key}: {', '.join(KINDS[key])}"


def list_statuses() -> str:
    """Return identifiers of all statuses known to the environment."""
    return ", ".join(sorted(STATUSES))
