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


class GameConfig:
    """Singleton — единые настройки игры, баланса и генерации идентификаторов."""

    _instance: GameConfig | None = None
    _id_counter: int = 0

    def __new__(cls) -> GameConfig:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.turn_limit = 25
            cls._instance.gold_per_turn = 50
            cls._instance.starting_gold = 250
            cls._instance.map_size = (10, 10)
            cls._instance.difficulty = "normal"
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
        if turn_limit is not None:
            self.turn_limit = turn_limit
        if gold_per_turn is not None:
            self.gold_per_turn = gold_per_turn
        if starting_gold is not None:
            self.starting_gold = starting_gold
        if difficulty is not None:
            self.difficulty = difficulty
        if map_size is not None:
            self.map_size = map_size

    def summary(self) -> str:
        w, h = self.map_size
        return (
            f"Конфиг [{self.difficulty}]: ходов={self.turn_limit}, "
            f"доход/ход={self.gold_per_turn}, старт={self.starting_gold}, карта={w}x{h}"
        )


class UnitFactory(ABC):
    """Factory Method — создание конкретного типа юнита."""

    @abstractmethod
    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        raise NotImplementedError

    @abstractmethod
    def unit_type_label(self) -> str:
        raise NotImplementedError


class ArcherFactory(UnitFactory):
    def unit_type_label(self) -> str:
        return "Лучник"

    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        return Archer(GameConfig().next_id("arc"), name=name, owner=owner, position=pos)


class KnightFactory(UnitFactory):
    def unit_type_label(self) -> str:
        return "Рыцарь"

    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        return Knight(GameConfig().next_id("knt"), name=name, owner=owner, position=pos)


class HealerFactory(UnitFactory):
    def __init__(self, heal_power: int = 22) -> None:
        self.heal_power = heal_power

    def unit_type_label(self) -> str:
        return "Целитель"

    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        return Healer(GameConfig().next_id("hlr"), name=name, owner=owner, position=pos, heal_power=self.heal_power)


class CatapultFactory(UnitFactory):
    def unit_type_label(self) -> str:
        return "Катапульта"

    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        return Catapult(GameConfig().next_id("cat"), name=name, owner=owner, position=pos)


class MilitiaFactory(UnitFactory):
    def unit_type_label(self) -> str:
        return "Ополчение"

    def create_unit(self, name: str, owner: str, pos: Position) -> Unit:
        return Unit(
            obj_id=GameConfig().next_id("mlt"),
            name=name,
            owner=owner,
            position=pos,
            stats=Stats(hp=110, max_hp=110, attack=18, defense=8, armor_pierce=1),
            move_points=2,
            attack_range=1,
            gold_cost=60,
        )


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


class ForestFactionFactory(FactionFactory):
    def faction_name(self) -> str:
        return "Лес"

    def create_scout(self, pos: Position) -> Unit:
        return Archer(GameConfig().next_id("for_sct"), "Лесной следопыт", self.faction_name(), pos)

    def create_heavy_unit(self, pos: Position) -> Unit:
        return Knight(GameConfig().next_id("for_knt"), "Страж чащи", self.faction_name(), pos)

    def create_support_unit(self, pos: Position) -> Unit:
        return Healer(GameConfig().next_id("for_hlr"), "Друид рощи", self.faction_name(), pos, heal_power=25)

    def create_siege_unit(self, pos: Position) -> Unit:
        return Catapult(GameConfig().next_id("for_cat"), "Корневой метатель", self.faction_name(), pos)

    def create_base(self, pos: Position) -> Building:
        return Fort(GameConfig().next_id("for_frt"), "Древний форт", self.faction_name(), pos)

    def create_resource_building(self, pos: Position) -> Building:
        return GoldMine(GameConfig().next_id("for_min"), "Янтарная шахта", self.faction_name(), pos, income_gold=45)

    def create_defense_building(self, pos: Position) -> Building:
        return WatchTower(GameConfig().next_id("for_twr"), "Башня ветров", self.faction_name(), pos, fire_power=18)


class IronFactionFactory(FactionFactory):
    def faction_name(self) -> str:
        return "Железный союз"

    def create_scout(self, pos: Position) -> Unit:
        return Unit(
            obj_id=GameConfig().next_id("irn_sct"),
            name="Дозорный",
            owner=self.faction_name(),
            position=pos,
            stats=Stats(hp=100, max_hp=100, attack=17, defense=8),
            move_points=3,
            attack_range=1,
            gold_cost=65,
        )

    def create_heavy_unit(self, pos: Position) -> Unit:
        return Knight(GameConfig().next_id("irn_knt"), "Железный рыцарь", self.faction_name(), pos)

    def create_support_unit(self, pos: Position) -> Unit:
        return Healer(GameConfig().next_id("irn_hlr"), "Полевой лекарь", self.faction_name(), pos, heal_power=20)

    def create_siege_unit(self, pos: Position) -> Unit:
        return Catapult(GameConfig().next_id("irn_cat"), "Осадный требушет", self.faction_name(), pos)

    def create_base(self, pos: Position) -> Building:
        return Fort(GameConfig().next_id("irn_frt"), "Цитадель стали", self.faction_name(), pos)

    def create_resource_building(self, pos: Position) -> Building:
        return GoldMine(GameConfig().next_id("irn_min"), "Рудный рудник", self.faction_name(), pos, income_gold=50)

    def create_defense_building(self, pos: Position) -> Building:
        return WatchTower(GameConfig().next_id("irn_twr"), "Бастионная башня", self.faction_name(), pos, fire_power=20)


@dataclass
class ArmyBundle:
    owner: str
    units: list[Unit] = field(default_factory=list)
    buildings: list[Building] = field(default_factory=list)

    def all_objects(self) -> list[Unit | Building]:
        return [*self.buildings, *self.units]

    def total_gold_value(self) -> int:
        u_cost = sum(u.gold_cost for u in self.units)
        b_cost = sum(b.build_cost for b in self.buildings)
        return u_cost + b_cost


class ArmyBuilder:
    """Builder — поэтапная сборка армии и построек."""

    def __init__(self, owner: str) -> None:
        self.owner = owner
        self._units: list[Unit] = []
        self._buildings: list[Building] = []

    def add_archer(self, name: str, x: int, y: int) -> ArmyBuilder:
        self._units.append(Archer(GameConfig().next_id("arc"), name, self.owner, Position(x, y)))
        return self

    def add_knight(self, name: str, x: int, y: int) -> ArmyBuilder:
        self._units.append(Knight(GameConfig().next_id("knt"), name, self.owner, Position(x, y)))
        return self

    def add_healer(self, name: str, x: int, y: int, heal_power: int = 22) -> ArmyBuilder:
        self._units.append(Healer(GameConfig().next_id("hlr"), name, self.owner, Position(x, y), heal_power=heal_power))
        return self

    def add_catapult(self, name: str, x: int, y: int) -> ArmyBuilder:
        self._units.append(Catapult(GameConfig().next_id("cat"), name, self.owner, Position(x, y)))
        return self

    def add_militia(self, name: str, x: int, y: int) -> ArmyBuilder:
        self._units.append(
            Unit(
                obj_id=GameConfig().next_id("mlt"),
                name=name,
                owner=self.owner,
                position=Position(x, y),
                stats=Stats(hp=110, max_hp=110, attack=18, defense=8),
                move_points=2,
                attack_range=1,
                gold_cost=60,
            )
        )
        return self

    def add_fort(self, name: str, x: int, y: int) -> ArmyBuilder:
        self._buildings.append(Fort(GameConfig().next_id("frt"), name, self.owner, Position(x, y)))
        return self

    def add_mine(self, name: str, x: int, y: int, income_gold: int = 45) -> ArmyBuilder:
        self._buildings.append(GoldMine(GameConfig().next_id("min"), name, self.owner, Position(x, y), income_gold=income_gold))
        return self

    def add_tower(self, name: str, x: int, y: int, fire_power: int = 18) -> ArmyBuilder:
        self._buildings.append(WatchTower(GameConfig().next_id("twr"), name, self.owner, Position(x, y), fire_power=fire_power))
        return self

    def build_units(self) -> list[Unit]:
        return list(self._units)

    def build_bundle(self) -> ArmyBundle:
        return ArmyBundle(
            owner=self.owner,
            units=list(self._units),
            buildings=list(self._buildings),
        )


class MapBuilder:
    """Builder — поэтапное конструирование карты боя."""

    def __init__(self, width: int = 8, height: int = 8) -> None:
        self._map = BattleMap(width=width, height=height)

    def add_forest_patch(self, coords: list[tuple[int, int]]) -> MapBuilder:
        for x, y in coords:
            self._map.set_terrain(x, y, "forest", move_cost=2, defense_bonus=4, is_blocked=False)
        return self

    def add_hills(self, coords: list[tuple[int, int]]) -> MapBuilder:
        for x, y in coords:
            self._map.set_terrain(x, y, "hill", move_cost=2, defense_bonus=6, is_blocked=False)
        return self

    def add_obstacles(self, coords: list[tuple[int, int]]) -> MapBuilder:
        for x, y in coords:
            self._map.set_terrain(x, y, "mountain", move_cost=99, defense_bonus=0, is_blocked=True)
        return self

    def build(self) -> BattleMap:
        return self._map