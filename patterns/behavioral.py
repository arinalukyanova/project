from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator as PyIterator
from dataclasses import dataclass, field
from core.models import GameObject, Position, TerrainTile, Unit


class BattleStrategy(ABC):
    """Strategy — выбор цели и тактика поведения юнита."""

    @abstractmethod
    def choose_target(
        self,
        actor: Unit,
        enemies: list[GameObject],
        tiles: dict[tuple[int, int], TerrainTile] | None = None,
    ) -> GameObject | None:
        raise NotImplementedError

    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def description(self) -> str:
        raise NotImplementedError


class WeakestTargetStrategy(BattleStrategy):
    def name(self) -> str:
        return "Слабейшая цель"

    def description(self) -> str:
        return "Добивает врагов с наименьшим текущим запасом здоровья"

    def choose_target(
        self,
        actor: Unit,
        enemies: list[GameObject],
        tiles: dict[tuple[int, int], TerrainTile] | None = None,
    ) -> GameObject | None:
        alive = [e for e in enemies if e.stats.is_alive() and e.owner != actor.owner]
        if not alive:
            return None
        return min(alive, key=lambda e: (e.stats.hp, actor.position.distance_to(e.position)))


class NearestTargetStrategy(BattleStrategy):
    def name(self) -> str:
        return "Ближайшая цель"

    def description(self) -> str:
        return "Выбирает ближайшего по манхэттенскому расстоянию противника"

    def choose_target(
        self,
        actor: Unit,
        enemies: list[GameObject],
        tiles: dict[tuple[int, int], TerrainTile] | None = None,
    ) -> GameObject | None:
        alive = [e for e in enemies if e.stats.is_alive() and e.owner != actor.owner]
        if not alive:
            return None
        return min(alive, key=lambda e: (actor.position.distance_to(e.position), e.stats.hp))


class StrongestThreatStrategy(BattleStrategy):
    def name(self) -> str:
        return "Наибольшая угроза"

    def description(self) -> str:
        return "Фокусируется на самых опасных целях с высокой атакой"

    def choose_target(
        self,
        actor: Unit,
        enemies: list[GameObject],
        tiles: dict[tuple[int, int], TerrainTile] | None = None,
    ) -> GameObject | None:
        alive = [e for e in enemies if e.stats.is_alive() and e.owner != actor.owner]
        if not alive:
            return None
        return max(alive, key=lambda e: (e.stats.attack, -actor.position.distance_to(e.position)))


class DefensiveHoldStrategy(BattleStrategy):
    def name(self) -> str:
        return "Оборонительный рубеж"

    def description(self) -> str:
        return "Атакует только тех, кто уже вошёл в радиус поражения"

    def choose_target(
        self,
        actor: Unit,
        enemies: list[GameObject],
        tiles: dict[tuple[int, int], TerrainTile] | None = None,
    ) -> GameObject | None:
        in_range = [
            e
            for e in enemies
            if e.stats.is_alive() and e.owner != actor.owner and actor.can_attack(e)
        ]
        if not in_range:
            return None
        return min(in_range, key=lambda e: e.stats.hp)


class TacticianContext:
    """Контекст стратегии: применяет выбранную стратегию к юниту."""

    def __init__(self, strategy: BattleStrategy) -> None:
        self._strategy = strategy
        self.history: list[str] = []

    def set_strategy(self, strategy: BattleStrategy) -> None:
        self._strategy = strategy

    def current_strategy_name(self) -> str:
        return self._strategy.name()

    def execute_turn(
        self,
        actor: Unit,
        enemies: list[GameObject],
        tiles: dict[tuple[int, int], TerrainTile] | None = None,
    ) -> str:
        target = self._strategy.choose_target(actor, enemies, tiles)
        if target is None:
            msg = f"{actor.name} [{self._strategy.name()}]: целей для действия нет"
            self.history.append(msg)
            return msg
        tile = tiles.get((target.position.x, target.position.y)) if tiles else None
        if actor.can_attack(target):
            result = actor.attack_target(target, tile)
            msg = f"[{self._strategy.name()}] {result}"
            self.history.append(msg)
            return msg
        step_pos = self._step_toward(actor.position, target.position, tiles)
        step_tile = tiles.get((step_pos.x, step_pos.y)) if tiles else None
        move_msg = actor.move_to(step_pos, step_tile)
        msg = f"[{self._strategy.name()}] {move_msg}"
        self.history.append(msg)
        return msg

    def _step_toward(
        self,
        current: Position,
        goal: Position,
        tiles: dict[tuple[int, int], TerrainTile] | None = None,
    ) -> Position:
        dx = 1 if goal.x > current.x else -1 if goal.x < current.x else 0
        dy = 1 if goal.y > current.y else -1 if goal.y < current.y else 0
        candidates = [
            Position(current.x + dx, current.y),
            Position(current.x, current.y + dy),
        ]
        for cand in candidates:
            if cand != current:
                tile = tiles.get((cand.x, cand.y)) if tiles else None
                if tile is None or not tile.is_blocked:
                    return cand
        return current


@dataclass
class Order:
    kind: str
    payload: str
    priority: int = 1
    handled_by: list[str] = field(default_factory=list)


class OrderHandler(ABC):
    """Chain of Responsibility — цепочка обработки приказов."""

    def __init__(self, next_handler: OrderHandler | None = None) -> None:
        self._next = next_handler

    def set_next(self, next_handler: OrderHandler) -> OrderHandler:
        self._next = next_handler
        return next_handler

    def handle(self, order: Order) -> str:
        if self._next is not None:
            return self._next.handle(order)
        return f"Приказ '{order.kind}' ({order.payload}) не нашёл обработчика"


class ValidationOrderHandler(OrderHandler):
    def handle(self, order: Order) -> str:
        if not order.payload.strip():
            return f"Отклонён пустой приказ типа '{order.kind}'"
        if order.priority < 0:
            return f"Отклонён приказ с некорректным приоритетом {order.priority}"
        order.handled_by.append("ValidationOrderHandler")
        return super().handle(order)


class EconomyOrderHandler(OrderHandler):
    def handle(self, order: Order) -> str:
        if order.kind in ("economy", "build", "mine", "shop", "repair"):
            order.handled_by.append("EconomyOrderHandler")
            return f"Экономика выполнила приказ [{order.kind}]: {order.payload}"
        return super().handle(order)


class CombatOrderHandler(OrderHandler):
    def handle(self, order: Order) -> str:
        if order.kind in ("combat", "attack", "defend", "patrol", "siege"):
            order.handled_by.append("CombatOrderHandler")
            return f"Армия выполнила приказ [{order.kind}]: {order.payload}"
        return super().handle(order)


class DiplomacyOrderHandler(OrderHandler):
    def handle(self, order: Order) -> str:
        if order.kind in ("diplomacy", "trade", "alliance", "truce"):
            order.handled_by.append("DiplomacyOrderHandler")
            return f"Дипломатия выполнила приказ [{order.kind}]: {order.payload}"
        return super().handle(order)


def build_default_order_chain() -> OrderHandler:
    root = ValidationOrderHandler()
    root.set_next(EconomyOrderHandler()).set_next(CombatOrderHandler()).set_next(DiplomacyOrderHandler())
    return root


class SquadCollection:
    """Iterator — последовательный обход сущностей с фильтрацией по живости, фракции и типу."""

    def __init__(
        self,
        items: list[GameObject],
        only_alive: bool = True,
        owner: str | None = None,
        require_attack: bool = False,
    ) -> None:
        self._items = items
        self._only_alive = only_alive
        self._owner = owner
        self._require_attack = require_attack

    def _filtered(self) -> list[GameObject]:
        result: list[GameObject] = []
        for item in self._items:
            if self._only_alive and not item.stats.is_alive():
                continue
            if self._owner is not None and item.owner != self._owner:
                continue
            if self._require_attack and item.stats.attack <= 0:
                continue
            result.append(item)
        return result

    def __iter__(self) -> PyIterator[GameObject]:
        for item in self._filtered():
            yield item

    def __len__(self) -> int:
        return len(self._filtered())