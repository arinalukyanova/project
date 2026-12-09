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

    def is_tile_free_for_unit(
        self,
        pos: Position,
        unit: Unit,
        all_objects: list[GameObject] | None = None,
    ) -> bool:
        if not self.battle_map.in_bounds(pos):
            return False
        tile: TerrainTile | None = self.battle_map.get_tile(pos)
        if tile is None or not tile.is_walkable():
            return False
        if all_objects:
            for obj in all_objects:
                if obj is unit or not obj.stats.is_alive():
                    continue
                if obj.position == pos and obj.owner != unit.owner:
                    return False
        return True

    def movement_cost_to_tile(self, pos: Position) -> int:
        tile = self.battle_map.get_tile(pos)
        if tile is None or tile.is_blocked:
            return 999
        return max(1, tile.move_cost)

    def plan_maneuver(
        self,
        unit: Unit,
        goal: Position,
        all_objects: list[GameObject] | None = None,
    ) -> RoutePlan:
        if not self.battle_map.in_bounds(goal):
            return RoutePlan(start=unit.position, goal=goal, steps=[], total_cost=0, reachable=False)

        goal_tile = self.battle_map.get_tile(goal)
        if goal_tile is None or goal_tile.is_blocked:
            return RoutePlan(start=unit.position, goal=goal, steps=[], total_cost=0, reachable=False)

        current = unit.position
        steps: list[PathStep] = []
        total_cost = 0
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

            next_pos = min(
                candidates,
                key=lambda p: (p.distance_to(goal) + self.movement_cost_to_tile(p), p.x, p.y),
            )
            tile = self.battle_map.get_tile(next_pos)
            cost = tile.move_cost if tile is not None else 1
            t_type = tile.terrain_type if tile is not None else "plains"

            steps.append(PathStep(position=next_pos, step_cost=cost, terrain_type=t_type))
            total_cost += cost
            visited.add((next_pos.x, next_pos.y))
            current = next_pos

        reached = current == goal
        return RoutePlan(start=unit.position, goal=goal, steps=steps, total_cost=total_cost, reachable=reached)

    def execute_along_plan(
        self,
        unit: Unit,
        plan: RoutePlan,
    ) -> list[str]:
        reports: list[str] = []
        if not plan.reachable or not plan.steps:
            reports.append(f"{unit.name}: маршрут не построен или недоступен")
            return reports

        for step in plan.steps:
            if unit.remaining_moves < step.step_cost:
                reports.append(
                    f"{unit.name}: остановка перед {step.position.label()} "
                    f"(нужно {step.step_cost} ОД, осталось {unit.remaining_moves})"
                )
                break
            tile = self.battle_map.get_tile(step.position)
            msg = unit.move_to(step.position, tile)
            reports.append(msg)
        return reports

    def first_step_position(self, unit: Unit, goal: Position, all_objects: list[GameObject] | None = None) -> Position:
        plan = self.plan_maneuver(unit, goal, all_objects)
        if not plan.reachable or not plan.steps:
            return unit.position
        return plan.steps[0].position

    def remaining_steps_cost(self, plan: RoutePlan, from_index: int = 0) -> int:
        return sum(step.step_cost for step in plan.steps[from_index:])

    def step_count(self, plan: RoutePlan) -> int:
        return len(plan.steps)

    def has_arrived(self, unit: Unit, goal: Position) -> bool:
        return unit.position == goal

    def can_reach_in_turn(self, unit: Unit, goal: Position, all_objects: list[GameObject] | None = None) -> bool:
        plan = self.plan_maneuver(unit, goal, all_objects)
        if not plan.reachable:
            return False
        return plan.total_cost <= unit.remaining_moves

    def format_route_steps(self, plan: RoutePlan) -> list[str]:
        if not plan.reachable:
            return [plan.summary()]
        lines = [step.describe() for step in plan.steps]
        lines.append(f"Итого шагов: {len(plan.steps)}, стоимость: {plan.total_cost}")
        return lines

    def estimate_turns_needed(self, unit: Unit, goal: Position, all_objects: list[GameObject] | None = None) -> int:
        plan = self.plan_maneuver(unit, goal, all_objects)
        if not plan.reachable or unit.move_points <= 0:
            return -1
        return max(1, (plan.total_cost + unit.move_points - 1) // unit.move_points)