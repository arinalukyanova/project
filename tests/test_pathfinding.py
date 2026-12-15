from __future__ import annotations

import pytest

from core.models import Archer, BattleMap, Knight, Position
from core.pathfinding import GridNavigator


@pytest.mark.unit
def test_navigator_plans_route_on_passable_terrain() -> None:
    bmap = BattleMap(6, 6)
    bmap.set_terrain(2, 1, "forest", move_cost=1, defense_bonus=4, is_blocked=False)
    nav = GridNavigator(battle_map=bmap)
    archer = Archer("a_nav", "Следопыт", "Лес", Position(1, 1))

    plan = nav.plan_maneuver(archer, Position(3, 1))

    assert plan.reachable is True
    assert len(plan.steps) == 2
    assert "Путь из (1, 1) в (3, 1)" in plan.summary()


@pytest.mark.unit
def test_navigator_executes_along_plan() -> None:
    bmap = BattleMap(6, 6)
    nav = GridNavigator(battle_map=bmap)
    archer = Archer("a_nav", "Следопыт", "Лес", Position(1, 1))
    plan = nav.plan_maneuver(archer, Position(3, 1))

    msgs = nav.execute_along_plan(archer, plan)

    assert len(msgs) >= 1
    assert archer.position.x > 1


@pytest.mark.unit
def test_navigator_blocks_mountain_and_occupied_tiles() -> None:
    bmap = BattleMap(5, 5)
    bmap.set_terrain(2, 2, "mountain", move_cost=99, defense_bonus=0, is_blocked=True)
    nav = GridNavigator(battle_map=bmap)

    archer = Archer("a_blk", "Лучник", "Лес", Position(1, 1))
    enemy = Knight("e_blk", "Враг", "Враг", Position(2, 1))

    assert nav.is_tile_free_for_unit(Position(2, 2), archer) is False
    assert nav.is_tile_free_for_unit(Position(2, 1), archer, [archer, enemy]) is False
    assert nav.plan_maneuver(archer, Position(2, 2)).reachable is False


@pytest.mark.unit
def test_navigator_edge_cases_same_pos_and_out_of_bounds() -> None:
    bmap = BattleMap(4, 4)
    nav = GridNavigator(battle_map=bmap)
    archer = Archer("a_edge", "Лучник", "Лес", Position(1, 1))

    same_plan = nav.plan_maneuver(archer, Position(1, 1))
    assert same_plan.reachable is True
    assert same_plan.steps == []

    assert nav.is_tile_free_for_unit(Position(-1, 0), archer) is False
    assert nav.plan_maneuver(archer, Position(9, 9)).reachable is False