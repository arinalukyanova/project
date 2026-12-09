from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class Position:
    x: int
    y: int

    def distance_to(self, other: Position) -> int:
        return abs(self.x - other.x) + abs(self.y - other.y)

    def chebyshev_distance(self, other: Position) -> int:
        return max(abs(self.x - other.x), abs(self.y - other.y))

    def shifted(self, dx: int, dy: int) -> Position:
        return Position(self.x + dx, self.y + dy)

    def step_toward(self, goal: Position) -> Position:
        if self.x < goal.x:
            return Position(self.x + 1, self.y)
        if self.x > goal.x:
            return Position(self.x - 1, self.y)
        if self.y < goal.y:
            return Position(self.x, self.y + 1)
        if self.y > goal.y:
            return Position(self.x, self.y - 1)
        return Position(self.x, self.y)

    def neighbors(self) -> list[Position]:
        return [
            Position(self.x + 1, self.y),
            Position(self.x - 1, self.y),
            Position(self.x, self.y + 1),
            Position(self.x, self.y - 1),
        ]

    def diagonal_neighbors(self) -> list[Position]:
        return [
            Position(self.x + 1, self.y + 1),
            Position(self.x + 1, self.y - 1),
            Position(self.x - 1, self.y + 1),
            Position(self.x - 1, self.y - 1),
        ]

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

    def hp_ratio(self) -> float:
        if self.max_hp <= 0:
            return 0.0
        return round(self.hp / self.max_hp, 2)

    def missing_hp(self) -> int:
        return max(0, self.max_hp - self.hp)

    def heal(self, amount: int) -> int:
        if amount <= 0 or not self.is_alive():
            return 0
        before = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        return self.hp - before

    def revive(self, hp_amount: int) -> int:
        if self.is_alive():
            return 0
        restored = max(1, min(self.max_hp, hp_amount))
        self.hp = restored
        return restored

    def boost_attack(self, delta: int) -> None:
        self.attack = max(1, self.attack + delta)

    def boost_defense(self, delta: int) -> None:
        self.defense = max(0, self.defense + delta)

    def boost_armor_pierce(self, delta: int) -> None:
        self.armor_pierce = max(0, self.armor_pierce + delta)

    def boost_max_hp(self, delta: int, heal_diff: bool = True) -> None:
        if delta <= 0:
            return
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
        dmg = max(0, self.dot_damage)
        heal = max(0, self.heal_per_turn)
        return dmg, heal

    def is_expired(self) -> bool:
        return self.duration <= 0

    def describe(self) -> str:
        parts = [f"{self.name} (ходов: {self.duration})"]
        if self.attack_mod:
            parts.append(f"ATK {self.attack_mod:+d}")
        if self.defense_mod:
            parts.append(f"DEF {self.defense_mod:+d}")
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
        self.obj_id = obj_id
        self.name = name
        self.owner = owner
        self.position = position
        self.stats = stats
        self.effects: list[StatusEffect] = []

    def has_effect(self, effect_name: str) -> bool:
        return any(e.name == effect_name for e in self.effects)

    def apply_effect(self, effect: StatusEffect) -> str:
        for existing in self.effects:
            if existing.name == effect.name:
                existing.duration = max(existing.duration, effect.duration)
                existing.attack_mod = effect.attack_mod
                existing.defense_mod = effect.defense_mod
                existing.dot_damage = effect.dot_damage
                existing.heal_per_turn = effect.heal_per_turn
                return f"Обновлён эффект '{effect.name}' на {self.name} (ходов: {existing.duration})"
        self.effects.append(effect)
        return f"На {self.name} наложен эффект '{effect.name}' на {effect.duration} ход(а)"

    def dispel_effect(self, effect_name: str) -> bool:
        before = len(self.effects)
        self.effects = [e for e in self.effects if e.name != effect_name]
        return len(self.effects) < before

    def process_effects(self) -> list[str]:
        logs: list[str] = []
        active: list[StatusEffect] = []
        for eff in self.effects:
            dot, hot = eff.tick()
            if dot > 0 and self.stats.is_alive():
                self.stats.hp = max(0, self.stats.hp - dot)
                logs.append(f"{self.name} получает {dot} урона от эффекта '{eff.name}' (HP: {self.stats.hp})")
            if hot > 0 and self.stats.is_alive():
                restored = self.stats.heal(hot)
                if restored > 0:
                    logs.append(f"{self.name} восстанавливает +{restored} HP от эффекта '{eff.name}' (HP: {self.stats.hp})")
            if not eff.is_expired():
                active.append(eff)
            else:
                logs.append(f"Эффект '{eff.name}' на {self.name} закончился")
        self.effects = active
        return logs

    def _effects_defense_bonus(self) -> int:
        return sum(e.defense_mod for e in self.effects)

    def _effects_attack_bonus(self) -> int:
        return sum(e.attack_mod for e in self.effects)

    def take_damage(self, amount: int, extra_defense: int = 0, pierce: int = 0) -> int:
        total_def = self.stats.defense + extra_defense + self._effects_defense_bonus()
        effective_defense = max(0, total_def - pierce)
        actual = max(1, amount - effective_defense)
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
        self.move_points = move_points
        self.remaining_moves = move_points
        self.attack_range = attack_range
        self.gold_cost = gold_cost
        self.has_acted = False
        self.kills = 0
        self.damage_dealt_total = 0
        self.equipped_items: list[str] = []

    def equip_item(self, item_name: str, atk_bonus: int = 0, def_bonus: int = 0, hp_bonus: int = 0) -> str:
        self.equipped_items.append(item_name)
        self.stats.boost_attack(atk_bonus)
        self.stats.boost_defense(def_bonus)
        self.stats.boost_max_hp(hp_bonus, heal_diff=True)
        return (
            f"{self.name} получил снаряжение '{item_name}' "
            f"(ATK={self.stats.attack}, DEF={self.stats.defense}, HP={self.stats.hp}/{self.stats.max_hp})"
        )

    def refresh_turn(self) -> None:
        self.remaining_moves = self.move_points
        self.has_acted = False

    def move_to(self, new_position: Position, tile: TerrainTile | None = None) -> str:
        if not self.stats.is_alive():
            return f"{self.name} не может двигаться: юнит выбыл из боя"
        if tile is not None and tile.is_blocked:
            return f"{self.name}: клетка {new_position.label()} непроходима ({tile.terrain_type})"
        step_cost = tile.move_cost if tile is not None else 1
        dist = self.position.distance_to(new_position) * step_cost
        if dist > self.remaining_moves:
            return (
                f"{self.name}: не хватает очков движения в {new_position.label()} "
                f"(требуется {dist}, доступно {self.remaining_moves})"
            )
        old_pos = self.position
        self.position = new_position
        self.remaining_moves -= dist
        return (
            f"{self.name} прошёл из {old_pos.label()} в {new_position.label()} "
            f"(затрачено {dist} ОД, осталось {self.remaining_moves})"
        )

    def can_attack(self, target: GameObject) -> bool:
        if not self.stats.is_alive() or not target.stats.is_alive():
            return False
        if target.owner == self.owner:
            return False
        return self.position.distance_to(target.position) <= self.attack_range

    def attack_target(self, target: GameObject, target_tile: TerrainTile | None = None) -> str:
        if not self.stats.is_alive():
            return f"{self.name} не может атаковать: юнит повержен"
        if not target.stats.is_alive():
            return f"{target.name} уже уничтожен"
        if target.owner == self.owner:
            return f"{self.name}: нельзя атаковать союзника {target.name}"
        if not self.can_attack(target):
            dist = self.position.distance_to(target.position)
            return (
                f"{self.name}: цель {target.name} вне дальности атаки "
                f"(дистанция {dist}, дальность {self.attack_range})"
            )
        tile_bonus = target_tile.defense_bonus if target_tile is not None else 0
        total_attack = max(1, self.stats.attack + self._effects_attack_bonus())
        dealt = target.take_damage(
            amount=total_attack,
            extra_defense=tile_bonus,
            pierce=self.stats.armor_pierce,
        )
        self.damage_dealt_total += dealt
        self.has_acted = True
        status_note = ""
        if not target.stats.is_alive():
            self.kills += 1
            status_note = " — цель уничтожена!"
        return (
            f"{self.name} атаковал {target.name} на {dealt} урона "
            f"(HP цели: {target.stats.hp}/{target.stats.max_hp}){status_note}"
        )

    def summary(self) -> str:
        items_str = f", вещи={', '.join(self.equipped_items)}" if self.equipped_items else ""
        eff_str = f", эффекты={[e.name for e in self.effects]}" if self.effects else ""
        return (
            f"[Юнит #{self.obj_id}] {self.name} ({self.owner}) pos={self.position.label()} "
            f"HP={self.stats.hp}/{self.stats.max_hp} ATK={self.stats.attack} "
            f"DEF={self.stats.defense} ОД={self.remaining_moves}/{self.move_points} "
            f"убийств={self.kills}{items_str}{eff_str}"
        )


class Archer(Unit):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position) -> None:
        super().__init__(
            obj_id=obj_id,
            name=name,
            owner=owner,
            position=position,
            stats=Stats(hp=75, max_hp=75, attack=24, defense=4, armor_pierce=2, crit_chance=20),
            move_points=3,
            attack_range=3,
            gold_cost=75,
        )

    def volley_shot(self, targets: list[GameObject], max_targets: int = 2) -> list[str]:
        reports: list[str] = []
        for target in targets:
            if len(reports) >= max_targets:
                break
            if self.can_attack(target):
                reports.append(self.attack_target(target))
        if not reports:
            reports.append(f"{self.name}: нет подходящих целей для залпа")
        return reports

    def summary(self) -> str:
        return (
            f"[Лучник #{self.obj_id}] {self.name} ({self.owner}) pos={self.position.label()} "
            f"HP={self.stats.hp}/{self.stats.max_hp} ATK={self.stats.attack} "
            f"дальность={self.attack_range} убийств={self.kills}"
        )


class Knight(Unit):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position) -> None:
        super().__init__(
            obj_id=obj_id,
            name=name,
            owner=owner,
            position=position,
            stats=Stats(hp=135, max_hp=135, attack=28, defense=10, armor_pierce=4, crit_chance=15),
            move_points=4,
            attack_range=1,
            gold_cost=110,
        )

    def charge_attack(self, target: GameObject, target_tile: TerrainTile | None = None) -> str:
        if not self.can_attack(target):
            return f"{self.name}: цель {target.name} слишком далеко для тарана"
        self.stats.boost_attack(6)
        result = self.attack_target(target, target_tile)
        self.stats.boost_attack(-6)
        return f"[Таран] {result}"

    def rally_cry(self, allies: list[Unit]) -> list[str]:
        notes: list[str] = []
        for ally in allies:
            if ally.stats.is_alive() and self.position.distance_to(ally.position) <= 2:
                note = ally.apply_effect(StatusEffect(name="Боевой дух", duration=2, attack_mod=4, defense_mod=2))
                notes.append(note)
        return notes

    def summary(self) -> str:
        return (
            f"[Рыцарь #{self.obj_id}] {self.name} ({self.owner}) pos={self.position.label()} "
            f"HP={self.stats.hp}/{self.stats.max_hp} ATK={self.stats.attack} "
            f"DEF={self.stats.defense} убийств={self.kills}"
        )


class Healer(Unit):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position, heal_power: int = 22) -> None:
        super().__init__(
            obj_id=obj_id,
            name=name,
            owner=owner,
            position=position,
            stats=Stats(hp=85, max_hp=85, attack=12, defense=5, armor_pierce=0, crit_chance=5),
            move_points=3,
            attack_range=2,
            gold_cost=85,
        )
        self.heal_power = heal_power

    def heal_ally(self, ally: GameObject) -> str:
        if not self.stats.is_alive():
            return f"{self.name} повержен и не может лечить"
        if not ally.stats.is_alive():
            return f"{self.name}: союзник {ally.name} уже пал"
        dist = self.position.distance_to(ally.position)
        if dist > self.attack_range:
            return f"{self.name}: союзник {ally.name} слишком далеко (дистанция {dist} > {self.attack_range})"
        healed = ally.stats.heal(self.heal_power)
        self.has_acted = True
        return (
            f"{self.name} исцелил {ally.name} на +{healed} HP "
            f"(текущее HP: {ally.stats.hp}/{ally.stats.max_hp})"
        )

    def bless_ally(self, ally: GameObject) -> str:
        if not ally.stats.is_alive():
            return f"{self.name}: нельзя благословить павшего {ally.name}"
        return ally.apply_effect(StatusEffect(name="Благословение", duration=2, defense_mod=4, heal_per_turn=8))

    def summary(self) -> str:
        return (
            f"[Целитель #{self.obj_id}] {self.name} ({self.owner}) pos={self.position.label()} "
            f"HP={self.stats.hp}/{self.stats.max_hp} лечение={self.heal_power}"
        )


class Catapult(Unit):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position) -> None:
        super().__init__(
            obj_id=obj_id,
            name=name,
            owner=owner,
            position=position,
            stats=Stats(hp=95, max_hp=95, attack=42, defense=3, armor_pierce=12, crit_chance=5),
            move_points=2,
            attack_range=4,
            gold_cost=135,
        )

    def siege_shot(self, target: GameObject, target_tile: TerrainTile | None = None) -> str:
        if not self.can_attack(target):
            return f"{self.name}: цель {target.name} вне осадной дальности ({self.attack_range})"
        bonus_vs_building = 12 if isinstance(target, Building) else 0
        self.stats.boost_attack(bonus_vs_building)
        msg = self.attack_target(target, target_tile)
        self.stats.boost_attack(-bonus_vs_building)
        return f"[Осадный залп] {msg}"

    def summary(self) -> str:
        return (
            f"[Катапульта #{self.obj_id}] {self.name} ({self.owner}) pos={self.position.label()} "
            f"HP={self.stats.hp}/{self.stats.max_hp} ATK={self.stats.attack} дальность={self.attack_range}"
        )


class Building(GameObject):
    def __init__(
        self,
        obj_id: str,
        name: str,
        owner: str,
        position: Position,
        stats: Stats,
        income_gold: int = 0,
        build_cost: int = 120,
    ) -> None:
        super().__init__(obj_id, name, owner, position, stats)
        self.income_gold = income_gold
        self.build_cost = build_cost

    def collect_income(self) -> int:
        if not self.stats.is_alive():
            return 0
        return self.income_gold

    def repair(self, amount: int) -> str:
        if not self.stats.is_alive():
            return f"Постройка {self.name} разрушена окончательно и не подлежит ремонту"
        restored = self.stats.heal(amount)
        return f"Постройка {self.name} отремонтирована на +{restored} HP ({self.stats.hp}/{self.stats.max_hp})"

    def summary(self) -> str:
        state = "жива" if self.stats.is_alive() else "разрушена"
        return (
            f"[Постройка #{self.obj_id}] {self.name} ({self.owner}) pos={self.position.label()} "
            f"HP={self.stats.hp}/{self.stats.max_hp} DEF={self.stats.defense} "
            f"доход=+{self.income_gold} [{state}]"
        )


class Fort(Building):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position) -> None:
        super().__init__(
            obj_id=obj_id,
            name=name,
            owner=owner,
            position=position,
            stats=Stats(hp=280, max_hp=280, attack=0, defense=16),
            income_gold=25,
            build_cost=200,
        )


class GoldMine(Building):
    def __init__(
        self,
        obj_id: str,
        name: str,
        owner: str,
        position: Position,
        income_gold: int = 45,
    ) -> None:
        super().__init__(
            obj_id=obj_id,
            name=name,
            owner=owner,
            position=position,
            stats=Stats(hp=150, max_hp=150, attack=0, defense=7),
            income_gold=income_gold,
            build_cost=140,
        )


class WatchTower(Building):
    def __init__(self, obj_id: str, name: str, owner: str, position: Position, fire_power: int = 18) -> None:
        super().__init__(
            obj_id=obj_id,
            name=name,
            owner=owner,
            position=position,
            stats=Stats(hp=180, max_hp=180, attack=fire_power, defense=12),
            income_gold=10,
            build_cost=150,
        )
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
            for x in range(self.width):
                for y in range(self.height):
                    self.tiles[(x, y)] = TerrainTile(x=x, y=y)

    def in_bounds(self, pos: Position) -> bool:
        return 0 <= pos.x < self.width and 0 <= pos.y < self.height

    def set_terrain(
        self,
        x: int,
        y: int,
        terrain_type: str,
        move_cost: int = 1,
        defense_bonus: int = 0,
        is_blocked: bool = False,
    ) -> None:
        if (x, y) in self.tiles:
            self.tiles[(x, y)] = TerrainTile(
                x=x,
                y=y,
                terrain_type=terrain_type,
                move_cost=move_cost,
                defense_bonus=defense_bonus,
                is_blocked=is_blocked,
            )

    def get_tile(self, pos: Position) -> TerrainTile | None:
        return self.tiles.get((pos.x, pos.y))

    def count_passable_tiles(self) -> int:
        return sum(1 for t in self.tiles.values() if t.is_walkable())

    def render_ascii(self, objects: list[GameObject]) -> str:
        pos_map: dict[tuple[int, int], str] = {}
        for obj in objects:
            if obj.stats.is_alive():
                pos_map[(obj.position.x, obj.position.y)] = obj.name[0].upper()

        rows: list[str] = []
        for y in range(self.height):
            cells: list[str] = []
            for x in range(self.width):
                if (x, y) in pos_map:
                    cells.append(pos_map[(x, y)])
                else:
                    tile = self.tiles[(x, y)]
                    if tile.is_blocked:
                        cells.append("#")
                    elif tile.terrain_type == "forest":
                        cells.append("T")
                    elif tile.terrain_type == "hill":
                        cells.append("^")
                    else:
                        cells.append(".")
            rows.append(" ".join(cells))
        return "\n".join(rows)