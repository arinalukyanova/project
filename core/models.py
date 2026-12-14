from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class Position:
    x: int
    y: int

    def distance_to(self, other: Position) -> int:
        return abs(self.x - other.x) + abs(self.y - other.y)

    def neighbors(self) -> list[Position]:
        return [Position(self.x + dx, self.y + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))]

    def label(self) -> str:
        return f"({self.x}, {self.y})"


@dataclass
class Stats:
    hp: int
    max_hp: int
    attack: int
    defense: int
    armor_pierce: int = 0
    crit_chance: int = 10

    def is_alive(self) -> bool:
        return self.hp > 0

    def heal(self, amount: int) -> int:
        if amount <= 0 or not self.is_alive():
            return 0
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    def boost_attack(self, delta: int) -> None:
        self.attack = max(1, self.attack + delta)

    def boost_defense(self, delta: int) -> None:
        self.defense = max(0, self.defense + delta)

    def boost_max_hp(self, delta: int, heal_diff: bool = True) -> None:
        if delta > 0:
            self.max_hp += delta
            if heal_diff:
                self.hp += delta


@dataclass
class StatusEffect:
    name: str
    duration: int
    attack_mod: int = 0
    defense_mod: int = 0
    dot_damage: int = 0
    heal_per_turn: int = 0

    def tick(self) -> tuple[int, int]:
        self.duration -= 1
        return max(0, self.dot_damage), max(0, self.heal_per_turn)

    def is_expired(self) -> bool:
        return self.duration <= 0

    def describe(self) -> str:
        parts = [f"{self.name} (ходов: {self.duration})"]
        for label, val in (("ATK", self.attack_mod), ("DEF", self.defense_mod)):
            if val:
                parts.append(f"{label} {val:+d}")
        if self.dot_damage:
            parts.append(f"урон/ход {self.dot_damage}")
        if self.heal_per_turn:
            parts.append(f"лечение/ход +{self.heal_per_turn}")
        return ", ".join(parts)


@dataclass
class TerrainTile:
    x: int
    y: int
    terrain_type: str = "plains"
    move_cost: int = 1
    defense_bonus: int = 0
    is_blocked: bool = False

    def is_walkable(self) -> bool:
        return not self.is_blocked

    def describe(self) -> str:
        if self.is_blocked:
            return f"Клетка ({self.x}, {self.y}) [{self.terrain_type}]: непроходима"
        return (
            f"Клетка ({self.x}, {self.y}) [{self.terrain_type}]: "
            f"цена перемещения {self.move_cost}, бонус защиты +{self.defense_bonus}"
        )


class GameObject(ABC):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position, stats: Stats) -> None:
        self.obj_id, self.name, self.owner = obj_id, name, owner
        self.position, self.stats, self.effects = position, stats, []

    def has_effect(self, effect_name: str) -> bool:
        return any(e.name == effect_name for e in self.effects)

    def apply_effect(self, effect: StatusEffect) -> str:
        for existing in self.effects:
            if existing.name == effect.name:
                existing.duration = max(existing.duration, effect.duration)
                existing.attack_mod, existing.defense_mod = effect.attack_mod, effect.defense_mod
                existing.dot_damage, existing.heal_per_turn = effect.dot_damage, effect.heal_per_turn
                return f"Обновлён эффект '{effect.name}' на {self.name} (ходов: {existing.duration})"
        self.effects.append(effect)
        return f"На {self.name} наложен эффект '{effect.name}' на {effect.duration} ход(а)"

    def process_effects(self) -> list[str]:
        logs: list[str] = []
        active: list[StatusEffect] = []
        for eff in self.effects:
            dot, hot = eff.tick()
            if dot > 0 and self.stats.is_alive():
                self.stats.hp = max(0, self.stats.hp - dot)
                logs.append(f"{self.name} получает {dot} урона от эффекта '{eff.name}' (HP: {self.stats.hp})")
            if hot > 0 and self.stats.is_alive() and (restored := self.stats.heal(hot)) > 0:
                logs.append(f"{self.name} восстанавливает +{restored} HP от эффекта '{eff.name}' (HP: {self.stats.hp})")
            if eff.is_expired():
                logs.append(f"Эффект '{eff.name}' на {self.name} закончился")
            else:
                active.append(eff)
        self.effects = active
        return logs

    def take_damage(self, amount: int, extra_defense: int = 0, pierce: int = 0) -> int:
        eff_mod = sum(e.defense_mod for e in self.effects)
        eff_def = max(0, self.stats.defense + extra_defense + eff_mod - pierce)
        actual = max(1, amount - eff_def)
        self.stats.hp = max(0, self.stats.hp - actual)
        return actual

    @abstractmethod
    def summary(self) -> str:
        raise NotImplementedError


class Movable(ABC):
    @abstractmethod
    def move_to(self, new_position: Position, tile: TerrainTile | None = None) -> str:
        raise NotImplementedError


class Attacker(ABC):
    @abstractmethod
    def attack_target(self, target: GameObject, target_tile: TerrainTile | None = None) -> str:
        raise NotImplementedError


class Unit(GameObject, Movable, Attacker):
    def __init__(
        self,
        obj_id: str,
        name: str,
        owner: str,
        position: Position,
        stats: Stats,
        move_points: int = 2,
        attack_range: int = 1,
        gold_cost: int = 60,
    ) -> None:
        super().__init__(obj_id, name, owner, position, stats)
        self.move_points = self.remaining_moves = move_points
        self.attack_range, self.gold_cost = attack_range, gold_cost
        self.has_acted = False
        self.kills = self.damage_dealt_total = 0
        self.equipped_items: list[str] = []

    def refresh_turn(self) -> None:
        self.remaining_moves, self.has_acted = self.move_points, False

    def move_to(self, new_position: Position, tile: TerrainTile | None = None) -> str:
        if not self.stats.is_alive():
            return f"{self.name} не может двигаться: юнит выбыл из боя"
        if tile is not None and tile.is_blocked:
            return f"{self.name}: клетка {new_position.label()} непроходима ({tile.terrain_type})"
        dist = self.position.distance_to(new_position) * (tile.move_cost if tile is not None else 1)
        if dist > self.remaining_moves:
            return f"{self.name}: не хватает очков движения в {new_position.label()} (требуется {dist}, доступно {self.remaining_moves})"
        old_pos, self.position = self.position, new_position
        self.remaining_moves -= dist
        return f"{self.name} прошёл из {old_pos.label()} в {new_position.label()} (затрачено {dist} ОД, осталось {self.remaining_moves})"

    def can_attack(self, target: GameObject) -> bool:
        return (
            self.stats.is_alive()
            and target.stats.is_alive()
            and target.owner != self.owner
            and self.position.distance_to(target.position) <= self.attack_range
        )

    def attack_target(self, target: GameObject, target_tile: TerrainTile | None = None, bonus_attack: int = 0) -> str:
        if not self.stats.is_alive():
            return f"{self.name} не может атаковать: юнит повержен"
        if not target.stats.is_alive():
            return f"{target.name} уже уничтожен"
        if target.owner == self.owner:
            return f"{self.name}: нельзя атаковать союзника {target.name}"
        if not self.can_attack(target):
            return f"{self.name}: цель {target.name} вне дальности атаки (дистанция {self.position.distance_to(target.position)}, дальность {self.attack_range})"
        atk_bonus = sum(e.attack_mod for e in self.effects) + bonus_attack
        total_attack = max(1, self.stats.attack + atk_bonus)
        tile_bonus = target_tile.defense_bonus if target_tile is not None else 0
        dealt = target.take_damage(total_attack, extra_defense=tile_bonus, pierce=self.stats.armor_pierce)
        self.damage_dealt_total += dealt
        self.has_acted = True
        if not target.stats.is_alive():
            self.kills += 1
        note = " — цель уничтожена!" if not target.stats.is_alive() else ""
        return f"{self.name} атаковал {target.name} на {dealt} урона (HP цели: {target.stats.hp}/{target.stats.max_hp}){note}"

    def summary(self) -> str:
        items_str = f", вещи={', '.join(self.equipped_items)}" if self.equipped_items else ""
        eff_str = f", эффекты={[e.name for e in self.effects]}" if self.effects else ""
        return (
            f"[{type(self).__name__} #{self.obj_id}] {self.name} ({self.owner}) pos={self.position.label()} "
            f"HP={self.stats.hp}/{self.stats.max_hp} ATK={self.stats.attack} DEF={self.stats.defense} "
            f"ОД={self.remaining_moves}/{self.move_points} убийств={self.kills}{items_str}{eff_str}"
        )


class Archer(Unit):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position) -> None:
        super().__init__(obj_id, name, owner, position, Stats(75, 75, 24, 4, 2, 20), move_points=3, attack_range=3, gold_cost=75)

    def volley_shot(self, targets: list[GameObject], max_targets: int = 2) -> list[str]:
        return [self.attack_target(t) for t in targets if self.can_attack(t)][:max_targets] or [f"{self.name}: нет подходящих целей для залпа"]


class Knight(Unit):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position) -> None:
        super().__init__(obj_id, name, owner, position, Stats(135, 135, 28, 10, 4, 15), move_points=4, attack_range=1, gold_cost=110)

    def charge_attack(self, target: GameObject, target_tile: TerrainTile | None = None) -> str:
        if not self.can_attack(target):
            return f"{self.name}: цель {target.name} слишком далеко для тарана"
        return f"[Таран] {self.attack_target(target, target_tile, bonus_attack=6)}"

    def rally_cry(self, allies: list[Unit]) -> list[str]:
        eff = StatusEffect("Боевой дух", 2, attack_mod=4, defense_mod=2)
        return [a.apply_effect(eff) for a in allies if a.stats.is_alive() and self.position.distance_to(a.position) <= 2]


class Healer(Unit):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position, heal_power: int = 22) -> None:
        super().__init__(obj_id, name, owner, position, Stats(85, 85, 12, 5, 0, 5), move_points=3, attack_range=2, gold_cost=85)
        self.heal_power = heal_power

    def heal_ally(self, ally: GameObject) -> str:
        if not self.stats.is_alive():
            return f"{self.name} повержен и не может лечить"
        if not ally.stats.is_alive():
            return f"{self.name}: союзник {ally.name} уже пал"
        if (dist := self.position.distance_to(ally.position)) > self.attack_range:
            return f"{self.name}: союзник {ally.name} слишком далеко (дистанция {dist} > {self.attack_range})"
        healed = ally.stats.heal(self.heal_power)
        self.has_acted = True
        return f"{self.name} исцелил {ally.name} на +{healed} HP (текущее HP: {ally.stats.hp}/{ally.stats.max_hp})"

    def bless_ally(self, ally: GameObject) -> str:
        if not ally.stats.is_alive():
            return f"{self.name}: нельзя благословить павшего {ally.name}"
        return ally.apply_effect(StatusEffect("Благословение", 2, defense_mod=4, heal_per_turn=8))


class Catapult(Unit):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position) -> None:
        super().__init__(obj_id, name, owner, position, Stats(95, 95, 42, 3, 12, 5), move_points=2, attack_range=4, gold_cost=135)

    def siege_shot(self, target: GameObject, target_tile: TerrainTile | None = None) -> str:
        if not self.can_attack(target):
            return f"{self.name}: цель {target.name} вне осадной дальности ({self.attack_range})"
        bonus = 12 if isinstance(target, Building) else 0
        return f"[Осадный залп] {self.attack_target(target, target_tile, bonus_attack=bonus)}"


class Building(GameObject):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position, stats: Stats, income_gold: int = 0, build_cost: int = 120) -> None:
        super().__init__(obj_id, name, owner, position, stats)
        self.income_gold, self.build_cost = income_gold, build_cost

    def collect_income(self) -> int:
        return self.income_gold if self.stats.is_alive() else 0

    def repair(self, amount: int) -> str:
        if not self.stats.is_alive():
            return f"Постройка {self.name} разрушена окончательно и не подлежит ремонту"
        return f"Постройка {self.name} отремонтирована на +{self.stats.heal(amount)} HP ({self.stats.hp}/{self.stats.max_hp})"

    def summary(self) -> str:
        state = "жива" if self.stats.is_alive() else "разрушена"
        return f"[Постройка #{self.obj_id}] {self.name} ({self.owner}) pos={self.position.label()} HP={self.stats.hp}/{self.stats.max_hp} DEF={self.stats.defense} доход=+{self.income_gold} [{state}]"


class Fort(Building):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position) -> None:
        super().__init__(obj_id, name, owner, position, Stats(280, 280, 0, 16), 25, 200)


class GoldMine(Building):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position, income_gold: int = 45) -> None:
        super().__init__(obj_id, name, owner, position, Stats(150, 150, 0, 7), income_gold, 140)


class WatchTower(Building):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position, fire_power: int = 18) -> None:
        super().__init__(obj_id, name, owner, position, Stats(180, 180, fire_power, 12), 10, 150)
        self.fire_power = fire_power

    def bombard(self, target: GameObject) -> str:
        if not self.stats.is_alive():
            return f"Башня {self.name} разрушена"
        if not target.stats.is_alive():
            return f"Цель {target.name} уже уничтожена"
        if target.owner == self.owner:
            return f"Башня {self.name}: цель {target.name} является союзником"
        if self.position.distance_to(target.position) > 3:
            return f"Башня {self.name}: цель {target.name} вне радиуса обстрела"
        dmg = target.take_damage(self.fire_power)
        return f"Сторожевая башня {self.name} обстреляла {target.name} на {dmg} урона (HP: {target.stats.hp})"


@dataclass
class BattleMap:
    width: int
    height: int
    tiles: dict[tuple[int, int], TerrainTile] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.tiles:
            self.tiles = {(x, y): TerrainTile(x, y) for x in range(self.width) for y in range(self.height)}

    def in_bounds(self, pos: Position) -> bool:
        return 0 <= pos.x < self.width and 0 <= pos.y < self.height

    def set_terrain(self, x: int, y: int, terrain_type: str, move_cost: int = 1, defense_bonus: int = 0, is_blocked: bool = False) -> None:
        if (x, y) in self.tiles:
            self.tiles[(x, y)] = TerrainTile(x, y, terrain_type, move_cost, defense_bonus, is_blocked)

    def get_tile(self, pos: Position) -> TerrainTile | None:
        return self.tiles.get((pos.x, pos.y))

    def render_ascii(self, objects: list[GameObject]) -> str:
        pos_map = {(o.position.x, o.position.y): o.name[0].upper() for o in objects if o.stats.is_alive()}
        marks = {"forest": "T", "hill": "^"}
        return "\n".join(
            " ".join(
                pos_map.get((x, y))
                or ("#" if (t := self.tiles[(x, y)]).is_blocked else marks.get(t.terrain_type, "."))
                for x in range(self.width)
            )
            for y in range(self.height)
        )