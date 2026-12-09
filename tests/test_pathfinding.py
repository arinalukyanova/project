from core.models import Archer, BattleMap, Knight, Position
from core.pathfinding import GridNavigator


def test_navigator_plans_and_executes_route():
    bmap = BattleMap(6, 6)
    bmap.set_terrain(2, 1, "forest", move_cost=1, defense_bonus=4, is_blocked=False)
    nav = GridNavigator(battle_map=bmap)

    archer = Archer("a_nav", "Следопыт", "Лес", Position(1, 1))
    plan = nav.plan_maneuver(archer, Position(3, 1))

    assert plan.reachable is True
    assert len(plan.steps) == 2
    assert "Путь из (1, 1) в (3, 1)" in plan.summary()

    msgs = nav.execute_along_plan(archer, plan)
    assert len(msgs) >= 1
    assert archer.position.x > 1


def test_navigator_blocks_enemy_occupied_or_mountain_tile():
    bmap = BattleMap(5, 5)
    bmap.set_terrain(2, 2, "mountain", move_cost=99, defense_bonus=0, is_blocked=True)
    nav = GridNavigator(battle_map=bmap)

    archer = Archer("a_blk", "Лучник", "Лес", Position(1, 1))
    enemy = Knight("e_blk", "Враг", "Враг", Position(2, 1))

    assert nav.is_tile_free_for_unit(Position(2, 2), archer) is False
    assert nav.is_tile_free_for_unit(Position(2, 1), archer, [archer, enemy]) is False

    blocked_plan = nav.plan_maneuver(archer, Position(2, 2))
    assert blocked_plan.reachable is False
    