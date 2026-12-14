from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from core.models import (
    Archer,
    BattleMap,
    Building,
    Catapult,
    Fort,
    GoldMine,
    Healer,
    Knight,
    Position,
    Stats,
    Unit,
    WatchTower,
)


def _make_unit(kind: str, name: str, owner: str, pos: Position, heal_power: int = 22) -> Unit:
    nid = GameConfig().next_id
    if kind == "archer":
        return Archer(nid("arc"), name, owner, pos)
    if kind == "knight":
        return Knight(nid("knt"), name, owner, pos)
    if kind == "healer":
        return Healer(nid("hlr"), name, owner, pos, heal_power=heal_power)
    if kind == "catapult":
        return Catapult(nid("cat"), name, owner, pos)
    if kind == "militia":
        return Unit(nid("mlt"), name, owner, pos, Stats(110, 110, 18, 8, 1), move_points=2, gold_cost=60)
    if kind == "scout":
        return Unit(nid("sct"), name, owner, pos, Stats(100, 100, 17, 8), move_points=3, gold_cost=65)
    raise ValueError(f"Неизвестный тип юнита: {kind}")


def _make_building(kind: str, name: str, owner: str, pos: Position, val: int | None = None) -> Building:
    nid = GameConfig().next_id
    if kind == "fort":
        return Fort(nid("frt"), name, owner, pos)
    if kind == "mine":
        return GoldMine(nid("min"), name, owner, pos, income_gold=45 if val is None else val)
    if kind == "tower":
        return WatchTower(nid("twr"), name, owner, pos, fire_power=18 if val is None else val)
    raise ValueError(f"Неизвестный тип постройки: {kind}")


class GameConfig:
    """Singleton — единые настройки игры, баланса и генерации идентификаторов."""

    _instance: GameConfig | None = None
    _id_counter: int = 0

    def __new__(cls) -> GameConfig:
        if cls._instance is None:
            inst = cls._instance = super().__new__(cls)
            inst.turn_limit, inst.gold_per_turn, inst.starting_gold = 25, 50, 250
            inst.map_size, inst.difficulty = (10, 10), "normal"
        return cls._instance

    def next_id(self, prefix: str = "obj") -> str:
        self._id_counter += 1
        return f"{prefix}_{self._id_counter:04d}"

    def configure(
        self,
        turn_limit: int | None = None,
        gold_per_turn: int | None = None,
        starting_gold: int | None = None,
        difficulty: str | None = None,
        map_size: tuple[int, int] | None = None,
    ) -> None:
        for k, v in (
            ("turn_limit", turn_limit),
            ("gold_per_turn", gold_per_turn),
            ("starting_gold", starting_gold),
            ("difficulty", difficulty),
            ("map_size", map_size),
        ):
            if v is not None:
                setattr(self, k, v)

    def summary(self) -> str:
        w, h = self.map_size
        return (
            f"Конфиг [{self.difficulty}]: ходов={self.turn_limit}, "
            f"доход/ход={self.gold_per_turn}, старт={self.starting_gold}, карта={w}x{h}"
        )


class UnitFactory(ABC):
    """Factory Method — создание конкретного типа юнита."""

    def __init__(self, label: str, kind: str, heal_power: int = 22) -> None:
        self._label, self._kind, self._heal_power = label, kind, heal_power

    def unit_type_label(self) -> str:
        return self._label

    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        return _make_unit(self._kind, name, owner, pos, heal_power=self._heal_power)


class ArcherFactory(UnitFactory):
    def __init__(self) -> None:
        super().__init__("Лучник", "archer")


class KnightFactory(UnitFactory):
    def __init__(self) -> None:
        super().__init__("Рыцарь", "knight")


class HealerFactory(UnitFactory):
    def __init__(self, heal_power: int = 22) -> None:
        super().__init__("Целитель", "healer", heal_power=heal_power)


class CatapultFactory(UnitFactory):
    def __init__(self) -> None:
        super().__init__("Катапульта", "catapult")


class MilitiaFactory(UnitFactory):
    def __init__(self) -> None:
        super().__init__("Ополчение", "militia")


class FactionFactory(ABC):
    """Abstract Factory — согласованный набор юнитов и построек фракции."""

    @abstractmethod
    def faction_name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def create_scout(self, pos: Position) -> Unit:
        raise NotImplementedError

    @abstractmethod
    def create_heavy_unit(self, pos: Position) -> Unit:
        raise NotImplementedError

    @abstractmethod
    def create_support_unit(self, pos: Position) -> Unit:
        raise NotImplementedError

    @abstractmethod
    def create_siege_unit(self, pos: Position) -> Unit:
        raise NotImplementedError

    @abstractmethod
    def create_base(self, pos: Position) -> Building:
        raise NotImplementedError

    @abstractmethod
    def create_resource_building(self, pos: Position) -> Building:
        raise NotImplementedError

    @abstractmethod
    def create_defense_building(self, pos: Position) -> Building:
        raise NotImplementedError


class _ConfiguredFactionFactory(FactionFactory):
    def __init__(self, fname: str, specs: dict[str, tuple[str, str, int | None]]) -> None:
        self._fname, self._specs = fname, specs

    def faction_name(self) -> str:
        return self._fname

    def _u(self, slot: str, pos: Position) -> Unit:
        kind, name, extra = self._specs[slot]
        return _make_unit(kind, name, self._fname, pos, heal_power=extra or 22)

    def _b(self, slot: str, pos: Position) -> Building:
        kind, name, extra = self._specs[slot]
        return _make_building(kind, name, self._fname, pos, val=extra)

    def create_scout(self, pos: Position) -> Unit:
        return self._u("scout", pos)

    def create_heavy_unit(self, pos: Position) -> Unit:
        return self._u("heavy", pos)

    def create_support_unit(self, pos: Position) -> Unit:
        return self._u("support", pos)

    def create_siege_unit(self, pos: Position) -> Unit:
        return self._u("siege", pos)

    def create_base(self, pos: Position) -> Building:
        return self._b("base", pos)

    def create_resource_building(self, pos: Position) -> Building:
        return self._b("resource", pos)

    def create_defense_building(self, pos: Position) -> Building:
        return self._b("defense", pos)


class ForestFactionFactory(_ConfiguredFactionFactory):
    def __init__(self) -> None:
        super().__init__(
            "Лес",
            {
                "scout": ("archer", "Лесной следопыт", None),
                "heavy": ("knight", "Страж чащи", None),
                "support": ("healer", "Друид рощи", 25),
                "siege": ("catapult", "Корневой метатель", None),
                "base": ("fort", "Древний форт", None),
                "resource": ("mine", "Янтарная шахта", 45),
                "defense": ("tower", "Башня ветров", 18),
            },
        )


class IronFactionFactory(_ConfiguredFactionFactory):
    def __init__(self) -> None:
        super().__init__(
            "Железный союз",
            {
                "scout": ("scout", "Дозорный", None),
                "heavy": ("knight", "Железный рыцарь", None),
                "support": ("healer", "Полевой лекарь", 20),
                "siege": ("catapult", "Осадный требушет", None),
                "base": ("fort", "Цитадель стали", None),
                "resource": ("mine", "Рудный рудник", 50),
                "defense": ("tower", "Бастионная башня", 20),
            },
        )


@dataclass
class ArmyBundle:
    owner: str
    units: list[Unit] = field(default_factory=list)
    buildings: list[Building] = field(default_factory=list)

    def all_objects(self) -> list[Unit | Building]:
        return [*self.buildings, *self.units]

    def total_gold_value(self) -> int:
        return sum(u.gold_cost for u in self.units) + sum(b.build_cost for b in self.buildings)


class ArmyBuilder:
    """Builder — поэтапная сборка армии и построек."""

    def __init__(self, owner: str) -> None:
        self.owner, self._units, self._buildings = owner, [], []

    def _u(self, kind: str, name: str, x: int, y: int, heal_power: int = 22) -> ArmyBuilder:
        self._units.append(_make_unit(kind, name, self.owner, Position(x, y), heal_power=heal_power))
        return self

    def _b(self, kind: str, name: str, x: int, y: int, val: int | None = None) -> ArmyBuilder:
        self._buildings.append(_make_building(kind, name, self.owner, Position(x, y), val=val))
        return self

    def add_archer(self, name: str, x: int, y: int) -> ArmyBuilder:
        return self._u("archer", name, x, y)

    def add_knight(self, name: str, x: int, y: int) -> ArmyBuilder:
        return self._u("knight", name, x, y)

    def add_healer(self, name: str, x: int, y: int, heal_power: int = 22) -> ArmyBuilder:
        return self._u("healer", name, x, y, heal_power=heal_power)

    def add_catapult(self, name: str, x: int, y: int) -> ArmyBuilder:
        return self._u("catapult", name, x, y)

    def add_militia(self, name: str, x: int, y: int) -> ArmyBuilder:
        return self._u("militia", name, x, y)

    def add_fort(self, name: str, x: int, y: int) -> ArmyBuilder:
        return self._b("fort", name, x, y)

    def add_mine(self, name: str, x: int, y: int, income_gold: int = 45) -> ArmyBuilder:
        return self._b("mine", name, x, y, income_gold)

    def add_tower(self, name: str, x: int, y: int, fire_power: int = 18) -> ArmyBuilder:
        return self._b("tower", name, x, y, fire_power)

    def build_units(self) -> list[Unit]:
        return list(self._units)

    def build_bundle(self) -> ArmyBundle:
        return ArmyBundle(self.owner, list(self._units), list(self._buildings))


class MapBuilder:
    """Builder — поэтапное конструирование карты боя."""

    def __init__(self, width: int = 8, height: int = 8) -> None:
        self._map = BattleMap(width=width, height=height)

    def _paint(self, coords: list[tuple[int, int]], terrain: str, cost: int, defense: int, blocked: bool) -> MapBuilder:
        for x, y in coords:
            self._map.set_terrain(x, y, terrain, move_cost=cost, defense_bonus=defense, is_blocked=blocked)
        return self

    def add_forest_patch(self, coords: list[tuple[int, int]]) -> MapBuilder:
        return self._paint(coords, "forest", 2, 4, False)

    def add_hills(self, coords: list[tuple[int, int]]) -> MapBuilder:
        return self._paint(coords, "hill", 2, 6, False)

    def add_obstacles(self, coords: list[tuple[int, int]]) -> MapBuilder:
        return self._paint(coords, "mountain", 99, 0, True)

    def build(self) -> BattleMap:
        return self._map