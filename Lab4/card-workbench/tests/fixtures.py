"""Готові відповіді агентів для тестів і демонстраційного режиму."""

REQUEST = "Отруйний кинджал: слабкий удар, який накладає на ворога отруту."

DESIGNER = "card designer of the card game"
BALANCE = "balance analyst"
EDITOR = "rules text editor"
LEAD = "lead game designer"

GOOD = {
    "card_id": "poisoned_dagger",
    "name": "Poisoned Dagger",
    "cost": 1,
    "categories": ["Damage", "Poison"],
    "instant_effects": [{"kind": "damage", "value": 3, "target": "enemy"}],
    "status_effects": [
        {"status": "poison", "value": 2, "duration": 3, "stacks": 1, "target": "enemy"}
    ],
    "description": "Deal 3 Damage. Apply 2 Poison for 3 turns.",
    "flavor": "A rusty blade dipped in swamp venom.",
    "assumptions": [],
}
# Оглушення всіх ворогів за 1 очко дії: 3 x 6 x 1.8 = 32.4 > 18
OVERPOWERED = {
    **GOOD,
    "card_id": "fishing_net",
    "instant_effects": [],
    "status_effects": [
        {
            "status": "stunned",
            "value": 3,
            "duration": 1,
            "stacks": 1,
            "target": "all_enemies",
        }
    ],
    "description": "Stun all enemies: they lose 3 action points.",
}
BALANCE_OK = {"power": "fair", "issues": [], "suggestions": []}
TEXT_OK = {"clarity": 5, "issues": [], "suggested_description": GOOD["description"]}
APPROVE = {"decision": "APPROVE", "comments": []}
REVISE = {"decision": "REVISE", "comments": ["зменш шкоду отрути до 1"]}
# Оглушення одного ворога на 2 очки дії за 2 очки: 12 / 2 = 6 на очко, але це ризик
RISKY = {
    **GOOD,
    "card_id": "rope",
    "cost": 2,
    "instant_effects": [],
    "status_effects": [
        {"status": "stunned", "value": 2, "duration": 1, "stacks": 1, "target": "enemy"}
    ],
    "description": "The enemy is Stunned and loses 2 action points.",
}

# Асистент бази знань: питання з тестового сховища tests/vault
KB_QUESTION = "Які дані описує CardData?"
KB_QUERY = "Які дані описує CardData"
KB_LABEL = "Дані у ScriptableObject#Які дані описує CardData?"
KB_ANSWER = (
    "CardData містить ідентифікатор, назву, опис, іконку, вартість, умови "
    f"та список ефектів карти [[{KB_LABEL}]]."
)
