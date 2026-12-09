from __future__ import annotations

from abc import ABC, abstractmethod
from core.models import Archer, Building, Fort, Position, Stats, Unit


class GameConfig:
    """Singleton — единые настройки игры."""

    _instance: GameConfig | None = None

    def __new__(cls) -> GameConfig:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.turn_limit = 20
            cls._instance.gold_per_turn = 50
        return cls._instance


class UnitFactory(ABC):
    """Factory Method."""

    @abstractmethod
    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        raise NotImplementedError


class ArcherFactory(UnitFactory):
    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        return Archer(name=name, owner=owner, position=pos)


class MilitiaFactory(UnitFactory):
    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        return Unit(
            name=name,
            owner=owner,
            position=pos,
            stats=Stats(hp=100, max_hp=100, attack=18, defense=8),
            move_points=2,
        )


class FactionFactory(ABC):
    """Abstract Factory — связка юнита и постройки фракции."""

    @abstractmethod
    def create_scout(self, pos: Position) -> Unit:
        raise NotImplementedError

    @abstractmethod
    def create_base(self, pos: Position) -> Building:
        raise NotImplementedError


class ForestFactionFactory(FactionFactory):
    def create_scout(self, pos: Position) -> Unit:
        return Archer("Лесной следопыт", "Лес", pos)

    def create_base(self, pos: Position) -> Building:
        return Fort("Древний форт", "Лес", pos)


class ArmyBuilder:
    """Builder — поэтапная сборка отряда."""

    def __init__(self, owner: str) -> None:
        self.owner = owner
        self.units: list[Unit] = []

    def add_archer(self, name: str, x: int, y: int) -> ArmyBuilder:
        self.units.append(Archer(name, self.owner, Position(x, y)))
        return self

    def add_militia(self, name: str, x: int, y: int) -> ArmyBuilder:
        self.units.append(
            Unit(
                name=name,
                owner=self.owner,
                position=Position(x, y),
                stats=Stats(hp=100, max_hp=100, attack=18, defense=8),
                move_points=2,
            )
        )
        return self

    def build(self) -> list[Unit]:
        return list(self.units)