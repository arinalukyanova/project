from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator as PyIterator
from dataclasses import dataclass
from core.models import GameObject, Unit


class BattleStrategy(ABC):
    """Strategy — выбор цели."""

    @abstractmethod
    def choose_target(self, actor: Unit, enemies: list[GameObject]) -> GameObject | None:
        raise NotImplementedError


class WeakestTargetStrategy(BattleStrategy):
    def choose_target(self, actor: Unit, enemies: list[GameObject]) -> GameObject | None:
        alive = [e for e in enemies if e.stats.is_alive()]
        if not alive:
            return None
        return min(alive, key=lambda e: e.stats.hp)


class NearestTargetStrategy(BattleStrategy):
    def choose_target(self, actor: Unit, enemies: list[GameObject]) -> GameObject | None:
        alive = [e for e in enemies if e.stats.is_alive()]
        if not alive:
            return None
        return min(alive, key=lambda e: actor.position.distance_to(e.position))


@dataclass
class Order:
    kind: str
    payload: str


class OrderHandler(ABC):
    """Chain of Responsibility."""

    def __init__(self, next_handler: OrderHandler | None = None) -> None:
        self._next = next_handler

    def handle(self, order: Order) -> str:
        if self._next:
            return self._next.handle(order)
        return f"Приказ '{order.kind}' не обработан"


class EconomyOrderHandler(OrderHandler):
    def handle(self, order: Order) -> str:
        if order.kind == "economy":
            return f"Экономика выполнила: {order.payload}"
        return super().handle(order)


class CombatOrderHandler(OrderHandler):
    def handle(self, order: Order) -> str:
        if order.kind == "combat":
            return f"Армия выполнила: {order.payload}"
        return super().handle(order)


class SquadCollection:
    """Iterator — обход живых сущностей."""

    def __init__(self, items: list[GameObject]) -> None:
        self._items = items

    def __iter__(self) -> PyIterator[GameObject]:
        for item in self._items:
            if item.stats.is_alive():
                yield item