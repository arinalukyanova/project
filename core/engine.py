from __future__ import annotations

from dataclasses import dataclass, field

from core.economy import TreasuryAccount
from core.models import BattleMap, Building, GameObject, Healer, Unit, WatchTower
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
        self.logs.append(TurnLogEntry(self.turn_number, actor_name, message))

    def _log(self, actor: str, msg: str, ok: bool | None = None) -> str | tuple[bool, str]:
        self.record(actor, msg)
        return msg if ok is None else (ok, msg)

    def _alive_by_faction(self, faction_name: str, *, same_owner: bool = True) -> list[GameObject]:
        pred = (lambda o: o.owner == faction_name) if same_owner else (lambda o: o.owner != faction_name)
        return [o for o in self.objects if o.stats.is_alive() and pred(o)]

    def collect_faction_income(self, faction_name: str) -> int:
        account = self.register_faction(faction_name)
        total = 0
        for obj in self._alive_by_faction(faction_name):
            if isinstance(obj, Building) and (inc := obj.collect_income()) > 0:
                account.deposit(inc, note=f"Доход от {obj.name} (ход {self.turn_number})")
                total += inc
        self.record(faction_name, f"Собран доход за ход {self.turn_number}: +{total} золота (баланс: {account.balance})")
        return total

    def start_faction_turn(self, faction_name: str) -> list[str]:
        income = self.collect_faction_income(faction_name)
        events = [f"Ход {self.turn_number} [{faction_name}]: доход +{income}"]
        for obj in self.objects:
            if obj.owner != faction_name:
                continue
            if isinstance(obj, Unit) and obj.stats.is_alive():
                obj.refresh_turn()
            for eff_msg in obj.process_effects():
                events.append(eff_msg)
                self.record(obj.name, eff_msg)
        return events

    def recruit_unit(self, unit: Unit) -> tuple[bool, str]:
        account = self.register_faction(unit.owner)
        if not self.battle_map.in_bounds(unit.position):
            return self._log("Найм", f"Нельзя разместить {unit.name} за пределами карты {unit.position.label()}", False)
        tile = self.battle_map.get_tile(unit.position)
        if tile is not None and tile.is_blocked:
            return self._log("Найм", f"Нельзя разместить {unit.name} на непроходимой клетке {unit.position.label()}", False)
        if not account.withdraw(unit.gold_cost, note=f"Найм юнита {unit.name}"):
            return self._log("Найм", f"Недостаточно золота ({account.balance} < {unit.gold_cost}) для найма {unit.name}", False)
        self.add_object(unit)
        return self._log("Найм", f"Нанят {unit.name} за {unit.gold_cost} золота (остаток казны: {account.balance})", True)

    def repair_building(self, building: Building, heal_amount: int = 35, cost: int = 30) -> tuple[bool, str]:
        account = self.register_faction(building.owner)
        if not building.stats.is_alive():
            return self._log("Ремонт", f"Постройка {building.name} разрушена и не восстанавливается", False)
        if building.stats.hp >= building.stats.max_hp:
            return self._log("Ремонт", f"Постройка {building.name} уже имеет полное здоровье", False)
        if not account.withdraw(cost, note=f"Ремонт {building.name}"):
            return self._log("Ремонт", f"Недостаточно золота для ремонта {building.name}", False)
        return self._log("Ремонт", building.repair(heal_amount), True)

    def support_phase(self, faction_name: str) -> list[str]:
        notes: list[str] = []
        allies = self._alive_by_faction(faction_name)
        enemies = self._alive_by_faction(faction_name, same_owner=False)
        wounded = [o for o in allies if isinstance(o, Unit) and o.stats.hp < o.stats.max_hp]

        for healer in (o for o in allies if isinstance(o, Healer)):
            for ally in wounded:
                if ally is not healer and healer.position.distance_to(ally.position) <= healer.attack_range:
                    notes.append(str(self._log(healer.name, healer.heal_ally(ally))))
                    break

        for tower in (o for o in allies if isinstance(o, WatchTower)):
            for enemy in enemies:
                if tower.position.distance_to(enemy.position) <= 3:
                    notes.append(str(self._log(tower.name, tower.bombard(enemy))))
                    break
        return notes

    def submit_order(self, order: Order) -> str:
        if self.order_chain is None:
            return str(self._log("Система", f"Цепочка приказов не настроена для '{order.kind}'"))
        return str(self._log("Приказ", self.order_chain.handle(order)))

    def run_autonomous_step(self, faction_name: str, strategy: BattleStrategy) -> list[str]:
        tactician = TacticianContext(strategy)
        enemies = self._alive_by_faction(faction_name, same_owner=False)
        output: list[str] = []
        for obj in self._alive_by_faction(faction_name):
            if isinstance(obj, Unit):
                output.append(str(self._log(obj.name, tactician.execute_turn(obj, enemies, self.battle_map.tiles))))
        return output

    def finish_round(self) -> None:
        self.turn_number += 1

    def winner_by_survival(self) -> str | None:
        alive_owners = {obj.owner for obj in self.objects if obj.stats.is_alive()}
        if len(alive_owners) == 1:
            return next(iter(alive_owners))
        return "Ничья" if not alive_owners else None

    def faction_summary(self, faction_name: str) -> str:
        alive = self._alive_by_faction(faction_name)
        units_cnt = sum(1 for o in alive if isinstance(o, Unit))
        bld_cnt = sum(1 for o in alive if isinstance(o, Building))
        gold = self.treasuries[faction_name].balance if faction_name in self.treasuries else 0
        return f"Фракция '{faction_name}': юнитов={units_cnt}, построек={bld_cnt}, золота={gold}"