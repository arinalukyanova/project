from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class Position:
    x: int
    y: int

    def distance_to(self, other: Position) -> int:
        return abs(self.x - other.x) + abs(self.y - other.y)

@dataclass
class Stats:
    hp: int
    max_hp: int
    attack: int
    defense: int

    def is_alive(self) -> bool:
        return self.hp > 0

class GameObject(ABC):
    def __init__(self, name: str, owner: str, position: Position, stats: Stats) -> None:
        self.name = name
        self.owner = owner
        self.position = position
        self.stats = stats

    def take_damage(self, amount: int) -> int:
        actual = max(1, amount - self.stats.defense)
        self.stats.hp = max(0, self.stats.hp - actual)
        return actual

    @abstractmethod
    def summary(self) -> str:
        raise NotImplementedError

class Movable(ABC):
    @abstractmethod
    def move_to(self, new_position: Position) -> str:
        raise NotImplementedError

class Attacker(ABC):
    @abstractmethod
    def attack_target(self, target: GameObject) -> str:
        raise NotImplementedError

class Unit(GameObject, Movable, Attacker):
    def __init__(
        self, name: str, owner: str, position: Position, stats: Stats, move_points: int = 2
    ) -> None:
        super().__init__(name, owner, position, stats)
        self.move_points = move_points

    def move_to(self, new_position: Position) -> str:
        dist = self.position.distance_to(new_position)
        if dist > self.move_points:
            return f"{self.name}: слишком далеко ({dist} > {self.move_points})"
        self.position = new_position
        return f"{self.name} переместился в ({new_position.x}, {new_position.y})"

    def attack_target(self, target: GameObject) -> str:
        if not target.stats.is_alive():
            return f"{target.name} уже уничтожен"
        dealt = target.take_damage(self.stats.attack)
        return f"{self.name} атаковал {target.name} на {dealt} урона (HP цели: {target.stats.hp})"

    def summary(self) -> str:
        return f"[Юнит] {self.name} ({self.owner}) HP={self.stats.hp}/{self.stats.max_hp}"

class Archer(Unit):
    def __init__(self, name: str, owner: str, position: Position) -> None:
        super().__init__(
            name=name,
            owner=owner,
            position=position,
            stats=Stats(hp=70, max_hp=70, attack=22, defense=4),
            move_points=3,
        )

    def summary(self) -> str:
        return f"[Лучник] {self.name} ({self.owner}) HP={self.stats.hp}/{self.stats.max_hp}"

class Building(GameObject):
    def summary(self) -> str:
        return f"[Постройка] {self.name} ({self.owner}) HP={self.stats.hp}/{self.stats.max_hp}"

class Fort(Building):
    def __init__(self, name: str, owner: str, position: Position) -> None:
        super().__init__(
            name=name,
            owner=owner,
            position=position,
            stats=Stats(hp=250, max_hp=250, attack=0, defense=15),
        )