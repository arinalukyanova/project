from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator as PyIterator
from dataclasses import dataclass, field

from core.models import GameObject, Position, TerrainTile, Unit

TilesMap = dict[tuple[int, int], TerrainTile] | None


class BattleStrategy(ABC):
    """Strategy — выбор цели и тактика поведения юнита."""

    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def choose_target(self, actor: Unit, enemies: list[GameObject], tiles: TilesMap = None) -> GameObject | None:
        raise NotImplementedError

    def _enemies(self, actor: Unit, enemies: list[GameObject], *, in_range: bool = False) -> list[GameObject]:
        return [
            e for e in enemies
            if e.stats.is_alive() and e.owner != actor.owner and (not in_range or actor.can_attack(e))
        ]


class WeakestTargetStrategy(BattleStrategy):
    def name(self) -> str:
        return "Слабейшая цель"

    def choose_target(self, actor: Unit, enemies: list[GameObject], tiles: TilesMap = None) -> GameObject | None:
        alive = self._enemies(actor, enemies)
        return min(alive, key=lambda e: (e.stats.hp, actor.position.distance_to(e.position))) if alive else None


class NearestTargetStrategy(BattleStrategy):
    def name(self) -> str:
        return "Ближайшая цель"

    def choose_target(self, actor: Unit, enemies: list[GameObject], tiles: TilesMap = None) -> GameObject | None:
        alive = self._enemies(actor, enemies)
        return min(alive, key=lambda e: (actor.position.distance_to(e.position), e.stats.hp)) if alive else None


class StrongestThreatStrategy(BattleStrategy):
    def name(self) -> str:
        return "Наибольшая угроза"

    def choose_target(self, actor: Unit, enemies: list[GameObject], tiles: TilesMap = None) -> GameObject | None:
        alive = self._enemies(actor, enemies)
        return max(alive, key=lambda e: (e.stats.attack, -actor.position.distance_to(e.position))) if alive else None


class DefensiveHoldStrategy(BattleStrategy):
    def name(self) -> str:
        return "Оборонительный рубеж"

    def choose_target(self, actor: Unit, enemies: list[GameObject], tiles: TilesMap = None) -> GameObject | None:
        in_range = self._enemies(actor, enemies, in_range=True)
        return min(in_range, key=lambda e: e.stats.hp) if in_range else None


class TacticianContext:
    """Контекст стратегии: применяет выбранную стратегию к юниту."""

    def __init__(self, strategy: BattleStrategy) -> None:
        self._strategy, self.history = strategy, []

    def set_strategy(self, strategy: BattleStrategy) -> None:
        self._strategy = strategy

    def current_strategy_name(self) -> str:
        return self._strategy.name()

    def execute_turn(self, actor: Unit, enemies: list[GameObject], tiles: TilesMap = None) -> str:
        s_name = self._strategy.name()
        target = self._strategy.choose_target(actor, enemies, tiles)
        if target is None:
            msg = f"{actor.name} [{s_name}]: целей для действия нет"
        elif actor.can_attack(target):
            tile = tiles.get((target.position.x, target.position.y)) if tiles else None
            msg = f"[{s_name}] {actor.attack_target(target, tile)}"
        else:
            step = self._step_toward(actor.position, target.position, tiles)
            tile = tiles.get((step.x, step.y)) if tiles else None
            msg = f"[{s_name}] {actor.move_to(step, tile)}"
        self.history.append(msg)
        return msg

    def _step_toward(self, cur: Position, goal: Position, tiles: TilesMap = None) -> Position:
        dx = (1 if goal.x > cur.x else -1) if goal.x != cur.x else 0
        dy = (1 if goal.y > cur.y else -1) if goal.y != cur.y else 0
        for cand in (Position(cur.x + dx, cur.y), Position(cur.x, cur.y + dy)):
            if cand != cur:
                tile = tiles.get((cand.x, cand.y)) if tiles else None
                if tile is None or not tile.is_blocked:
                    return cand
        return cur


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


class KeywordOrderHandler(OrderHandler):
    def __init__(self, kinds: tuple[str, ...], label: str, next_handler: OrderHandler | None = None) -> None:
        super().__init__(next_handler)
        self._kinds, self._label = kinds, label

    def handle(self, order: Order) -> str:
        if order.kind in self._kinds:
            order.handled_by.append(type(self).__name__)
            return f"{self._label} выполнила приказ [{order.kind}]: {order.payload}"
        return super().handle(order)


class EconomyOrderHandler(KeywordOrderHandler):
    def __init__(self, next_handler: OrderHandler | None = None) -> None:
        super().__init__(("economy", "build", "mine", "shop", "repair"), "Экономика", next_handler)


class CombatOrderHandler(KeywordOrderHandler):
    def __init__(self, next_handler: OrderHandler | None = None) -> None:
        super().__init__(("combat", "attack", "defend", "patrol", "siege"), "Армия", next_handler)


class DiplomacyOrderHandler(KeywordOrderHandler):
    def __init__(self, next_handler: OrderHandler | None = None) -> None:
        super().__init__(("diplomacy", "trade", "alliance", "truce"), "Дипломатия", next_handler)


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
        self._items, self._only_alive, self._owner, self._require_attack = items, only_alive, owner, require_attack

    def _filtered(self) -> list[GameObject]:
        return [
            i for i in self._items
            if (not self._only_alive or i.stats.is_alive())
            and (self._owner is None or i.owner == self._owner)
            and (not self._require_attack or i.stats.attack > 0)
        ]

    def __iter__(self) -> PyIterator[GameObject]:
        yield from self._filtered()

    def __len__(self) -> int:
        return len(self._filtered())