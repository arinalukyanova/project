from __future__ import annotations

from dataclasses import dataclass
from core.models import BattleMap, GameObject, Position, TerrainTile, Unit


@dataclass
class PathStep:
    position: Position
    step_cost: int
    terrain_type: str

    def describe(self) -> str:
        return f"Шаг в {self.position.label()} [{self.terrain_type}], стоимость={self.step_cost}"


@dataclass
class RoutePlan:
    start: Position
    goal: Position
    steps: list[PathStep]
    total_cost: int
    reachable: bool

    def summary(self) -> str:
        if not self.reachable:
            return f"Путь из {self.start.label()} в {self.goal.label()} недоступен"
        return (
            f"Путь из {self.start.label()} в {self.goal.label()}: "
            f"шагов={len(self.steps)}, суммарная стоимость={self.total_cost}"
        )


@dataclass
class GridNavigator:
    """Навигатор по карте боя: проверяет проходимость и строит маршрут по сетке."""

    battle_map: BattleMap

    def is_tile_free_for_unit(self, pos: Position, unit: Unit, all_objects: list[GameObject] | None = None) -> bool:
        if not self.battle_map.in_bounds(pos):
            return False
        tile: TerrainTile | None = self.battle_map.get_tile(pos)
        if tile is None or not tile.is_walkable():
            return False
        if not all_objects:
            return True
        return not any(
            obj is not unit and obj.stats.is_alive() and obj.position == pos and obj.owner != unit.owner
            for obj in all_objects
        )

    def movement_cost_to_tile(self, pos: Position) -> int:
        tile = self.battle_map.get_tile(pos)
        if tile is None or tile.is_blocked:
            return 999
        return max(1, tile.move_cost)

    def plan_maneuver(self, unit: Unit, goal: Position, all_objects: list[GameObject] | None = None) -> RoutePlan:
        goal_tile = self.battle_map.get_tile(goal) if self.battle_map.in_bounds(goal) else None
        if goal_tile is None or goal_tile.is_blocked:
            return RoutePlan(start=unit.position, goal=goal, steps=[], total_cost=0, reachable=False)

        current, steps, total_cost = unit.position, [], 0
        visited: set[tuple[int, int]] = {(current.x, current.y)}
        for _ in range(max(1, self.battle_map.width * self.battle_map.height)):
            if current == goal:
                return RoutePlan(start=unit.position, goal=goal, steps=steps, total_cost=total_cost, reachable=True)
            candidates = [
                nb for nb in current.neighbors()
                if (nb.x, nb.y) not in visited and self.is_tile_free_for_unit(nb, unit, all_objects)
            ]
            if not candidates:
                break
            next_pos = min(candidates, key=lambda p: (p.distance_to(goal) + self.movement_cost_to_tile(p), p.x, p.y))
            tile = self.battle_map.get_tile(next_pos)
            cost = tile.move_cost if tile is not None else 1
            t_type = tile.terrain_type if tile is not None else "plains"
            steps.append(PathStep(position=next_pos, step_cost=cost, terrain_type=t_type))
            total_cost += cost
            visited.add((next_pos.x, next_pos.y))
            current = next_pos

        return RoutePlan(start=unit.position, goal=goal, steps=steps, total_cost=total_cost, reachable=current == goal)

    def execute_along_plan(self, unit: Unit, plan: RoutePlan) -> list[str]:
        if not plan.reachable or not plan.steps:
            return [f"{unit.name}: маршрут не построен или недоступен"]
        reports: list[str] = []
        for step in plan.steps:
            if unit.remaining_moves < step.step_cost:
                reports.append(
                    f"{unit.name}: остановка перед {step.position.label()} "
                    f"(нужно {step.step_cost} ОД, осталось {unit.remaining_moves})"
                )
                break
            reports.append(unit.move_to(step.position, self.battle_map.get_tile(step.position)))
        return reports

    def first_step_position(self, unit: Unit, goal: Position, all_objects: list[GameObject] | None = None) -> Position:
        plan = self.plan_maneuver(unit, goal, all_objects)
        return plan.steps[0].position if plan.reachable and plan.steps else unit.position

    def can_reach_in_turn(self, unit: Unit, goal: Position, all_objects: list[GameObject] | None = None) -> bool:
        plan = self.plan_maneuver(unit, goal, all_objects)
        return plan.reachable and plan.total_cost <= unit.remaining_moves

    def format_route_steps(self, plan: RoutePlan) -> list[str]:
        if not plan.reachable:
            return [plan.summary()]
        return [step.describe() for step in plan.steps] + [f"Итого шагов: {len(plan.steps)}, стоимость: {plan.total_cost}"]

    def estimate_turns_needed(self, unit: Unit, goal: Position, all_objects: list[GameObject] | None = None) -> int:
        plan = self.plan_maneuver(unit, goal, all_objects)
        if not plan.reachable or unit.move_points <= 0:
            return -1
        return max(1, (plan.total_cost + unit.move_points - 1) // unit.move_points)