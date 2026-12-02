"""Модульні тести детермінованих функцій."""

from app.nodes import WORTH_PER_AP_LIMIT, card_worth, format_issues, render_report
from tests.fixtures import GOOD, OVERPOWERED


def card(instants=(), statuses=(), cost=1):
    return {
        "cost": cost,
        "instant_effects": list(instants),
        "status_effects": list(statuses),
    }


def test_card_worth_matches_game_cards():
    # Blunt Spear: 6 Damage
    assert card_worth(card([{"kind": "damage", "value": 6, "target": "enemy"}])) == 6.0
    # Iron Spear: 9 Damage + Bleeding 1 на 2 ходи
    iron_spear = card(
        [{"kind": "damage", "value": 9, "target": "enemy"}],
        [
            {
                "status": "bleeding",
                "value": 1,
                "duration": 2,
                "stacks": 1,
                "target": "enemy",
            }
        ],
        cost=2,
    )
    assert card_worth(iron_spear) == 10.6
    # Healing Salve: Heal 10 усім союзникам
    assert (
        card_worth(card([{"kind": "heal", "value": 10, "target": "all_allies"}]))
        == 21.6
    )


def test_good_card_has_no_issues():
    assert format_issues(GOOD) == []


def test_missing_number_and_budget_are_reported():
    issues = format_issues({**GOOD, "description": "Deal damage."})
    assert any("Число 3" in i for i in issues) and any("Число 2" in i for i in issues)
    issues = format_issues(OVERPOWERED)
    assert any(f"межу {WORTH_PER_AP_LIMIT}" in i for i in issues)


def test_report_contains_card_and_decision():
    report = render_report(
        {
            "card": GOOD,
            "verdict": {"decision": "APPROVE"},
            "drafts": 1,
            "stop_reason": "approved",
        }
    )
    assert report.startswith("# Poisoned Dagger (`poisoned_dagger`)")
    assert "APPROVE після 1 чернеток" in report
