from __future__ import annotations

import pytest

from core.models import Archer, BattleMap, Fort, Knight, Position
from core.tactics import TacticalAdvisor


@pytest.mark.unit
def test_advisor_estimates_damage_and_ranks_targets() -> None:
    bmap = BattleMap(6, 6)
    advisor = TacticalAdvisor(battle_map=bmap)

    archer = Archer("a_adv", "Лучник", "Лес", Position(1, 1))
    weak_enemy = Knight("k_weak", "Раненый рыцарь", "Враг", Position(2, 1))
    weak_enemy.stats.hp = 15
    far_fort = Fort("f_far", "Дальний форт", "Враг", Position(5, 5))

    assert advisor.estimate_damage(archer, weak_enemy) > 0

    ranked = advisor.assess_targets(archer, [far_fort, weak_enemy])
    assert len(ranked) == 2
    assert ranked[0].target is weak_enemy
    assert ranked[0].can_eliminate is True
    assert advisor.best_target(archer, [far_fort, weak_enemy]) is weak_enemy
    assert advisor.best_target(archer, []) is None


@pytest.mark.unit
def test_advisor_safest_neighbor_and_formation_report() -> None:
    bmap = BattleMap(5, 5)
    bmap.set_terrain(1, 2, "hill", move_cost=1, defense_bonus=6, is_blocked=False)
    advisor = TacticalAdvisor(battle_map=bmap)

    u1 = Archer("u_f1", "Стрелок 1", "Лес", Position(1, 1))
    u2 = Knight("u_f2", "Рыцарь 2", "Лес", Position(2, 1))
    u2.kills = 2
    enemy = Knight("u_en", "Враг", "Враг", Position(4, 4))
    enemy_fort = Fort("f_en", "Форт врага", "Враг", Position(4, 3))

    safe_pos = advisor.safest_neighbor(Position(1, 1), [enemy])
    assert bmap.in_bounds(safe_pos)

    report = advisor.build_formation_report("Лес", [u1, u2, enemy, enemy_fort])
    assert report.total_units == 2
    assert report.alive_units == 2
    assert report.total_kills == 2
    assert "Строй [Лес]" in report.summary_text()
    assert advisor.count_enemy_buildings("Лес", [u1, enemy, enemy_fort]) == 1