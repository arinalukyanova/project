from __future__ import annotations

from dataclasses import dataclass, field
from core.economy import TreasuryAccount
from core.models import BattleMap, Building, GameObject, Healer, Position, Unit, WatchTower
from patterns.behavioral import BattleStrategy, Order, OrderHandler, TacticianContext


@dataclass
class TurnLogEntry:
    turn_number: int
    actor_name: str
    message: str


@dataclass
class TurnEngine:
    """Управляет ходами, доходами, эффектами, наймом, ремонтом и тактическими действиями сторон."""

    battle_map: BattleMap
    treasuries: dict[str, TreasuryAccount] = field(default_factory=dict)
    objects: list[GameObject] = field(default_factory=list)
    order_chain: OrderHandler | None = None
    turn_number: int = 1
    max_turns: int = 20
    logs: list[TurnLogEntry] = field(default_factory=list)

    def register_faction(self, faction_name: str, starting_gold: int = 250) -> TreasuryAccount:
        if faction_name not in self.treasuries:
            self.treasuries[faction_name] = TreasuryAccount(owner=faction_name, initial_balance=starting_gold)
        return self.treasuries[faction_name]

    def add_object(self, obj: GameObject) -> None:
        self.objects.append(obj)
        self.register_faction(obj.owner)

    def record(self, actor_name: str, message: str) -> None:
        self.logs.append(TurnLogEntry(turn_number=self.turn_number, actor_name=actor_name, message=message))

    def collect_faction_income(self, faction_name: str) -> int:
        account = self.register_faction(faction_name)
        total = 0
        for obj in self.objects:
            if obj.owner == faction_name and isinstance(obj, Building) and obj.stats.is_alive():
                inc = obj.collect_income()
                if inc > 0:
                    account.deposit(inc, note=f"Доход от {obj.name} (ход {self.turn_number})")
                    total += inc
        self.record(faction_name, f"Собран доход за ход {self.turn_number}: +{total} золота (баланс: {account.balance})")
        return total

    def start_faction_turn(self, faction_name: str) -> list[str]:
        events: list[str] = []
        income = self.collect_faction_income(faction_name)
        events.append(f"Ход {self.turn_number} [{faction_name}]: доход +{income}")
        for obj in self.objects:
            if obj.owner == faction_name:
                if isinstance(obj, Unit) and obj.stats.is_alive():
                    obj.refresh_turn()
                for eff_msg in obj.process_effects():
                    events.append(eff_msg)
                    self.record(obj.name, eff_msg)
        return events

    def recruit_unit(self, unit: Unit) -> tuple[bool, str]:
        account = self.register_faction(unit.owner)
        if not self.battle_map.in_bounds(unit.position):
            msg = f"Нельзя разместить {unit.name} за пределами карты {unit.position.label()}"
            self.record("Найм", msg)
            return False, msg
        tile = self.battle_map.get_tile(unit.position)
        if tile is not None and tile.is_blocked:
            msg = f"Нельзя разместить {unit.name} на непроходимой клетке {unit.position.label()}"
            self.record("Найм", msg)
            return False, msg
        if not account.withdraw(unit.gold_cost, note=f"Найм юнита {unit.name}"):
            msg = f"Недостаточно золота ({account.balance} < {unit.gold_cost}) для найма {unit.name}"
            self.record("Найм", msg)
            return False, msg
        self.add_object(unit)
        msg = f"Нанят {unit.name} за {unit.gold_cost} золота (остаток казны: {account.balance})"
        self.record("Найм", msg)
        return True, msg

    def repair_building(self, building: Building, heal_amount: int = 35, cost: int = 30) -> tuple[bool, str]:
        account = self.register_faction(building.owner)
        if not building.stats.is_alive():
            msg = f"Постройка {building.name} разрушена и не восстанавливается"
            self.record("Ремонт", msg)
            return False, msg
        if building.stats.missing_hp() == 0:
            msg = f"Постройка {building.name} уже имеет полное здоровье"
            self.record("Ремонт", msg)
            return False, msg
        if not account.withdraw(cost, note=f"Ремонт {building.name}"):
            msg = f"Недостаточно золота для ремонта {building.name}"
            self.record("Ремонт", msg)
            return False, msg
        msg = building.repair(heal_amount)
        self.record("Ремонт", msg)
        return True, msg

    def support_phase(self, faction_name: str) -> list[str]:
        notes: list[str] = []
        healers = [
            o for o in self.objects
            if o.owner == faction_name and isinstance(o, Healer) and o.stats.is_alive()
        ]
        wounded_allies = [
            o for o in self.objects
            if o.owner == faction_name and isinstance(o, Unit) and o.stats.is_alive() and o.stats.missing_hp() > 0
        ]
        for healer in healers:
            for ally in wounded_allies:
                if ally is not healer and healer.position.distance_to(ally.position) <= healer.attack_range:
                    res = healer.heal_ally(ally)
                    notes.append(res)
                    self.record(healer.name, res)
                    break

        towers = [
            o for o in self.objects
            if o.owner == faction_name and isinstance(o, WatchTower) and o.stats.is_alive()
        ]
        enemies = [o for o in self.objects if o.owner != faction_name and o.stats.is_alive()]
        for tower in towers:
            for enemy in enemies:
                if tower.position.distance_to(enemy.position) <= 3:
                    res = tower.bombard(enemy)
                    notes.append(res)
                    self.record(tower.name, res)
                    break
        return notes

    def submit_order(self, order: Order) -> str:
        if self.order_chain is None:
            msg = f"Цепочка приказов не настроена для '{order.kind}'"
            self.record("Система", msg)
            return msg
        result = self.order_chain.handle(order)
        self.record("Приказ", result)
        return result

    def run_autonomous_step(self, faction_name: str, strategy: BattleStrategy) -> list[str]:
        tactician = TacticianContext(strategy)
        enemies = [o for o in self.objects if o.owner != faction_name and o.stats.is_alive()]
        output: list[str] = []
        for obj in self.objects:
            if obj.owner == faction_name and isinstance(obj, Unit) and obj.stats.is_alive():
                msg = tactician.execute_turn(obj, enemies, self.battle_map.tiles)
                output.append(msg)
                self.record(obj.name, msg)
        return output

    def finish_round(self) -> None:
        self.turn_number += 1

    def winner_by_survival(self) -> str | None:
        alive_owners = {obj.owner for obj in self.objects if obj.stats.is_alive()}
        if len(alive_owners) == 1:
            return next(iter(alive_owners))
        if len(alive_owners) == 0:
            return "Ничья"
        return None

    def faction_summary(self, faction_name: str) -> str:
        alive_objs = [o for o in self.objects if o.owner == faction_name and o.stats.is_alive()]
        units_cnt = sum(1 for o in alive_objs if isinstance(o, Unit))
        bld_cnt = sum(1 for o in alive_objs if isinstance(o, Building))
        gold = self.treasuries[faction_name].balance if faction_name in self.treasuries else 0
        return f"Фракция '{faction_name}': юнитов={units_cnt}, построек={bld_cnt}, золота={gold}"