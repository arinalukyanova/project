from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from core.economy import TreasuryAccount
from core.engine import TurnEngine
from core.models import BattleMap, Fort, GameObject, GoldMine, Position, Unit
from patterns.behavioral import (
    NearestTargetStrategy,
    Order,
    TacticianContext,
    build_default_order_chain,
)
from patterns.creational import ArmyBuilder, ForestFactionFactory, IronFactionFactory, MapBuilder
from storage.database import Product, PurchaseRecord, ShopRepository


class LoggerLike(Protocol):
    def log(self, message: str) -> None: ...
    def warn(self, message: str) -> None: ...
    def error(self, message: str) -> None: ...


@dataclass
class CampaignService:
    shop: ShopRepository
    logger: LoggerLike

    def _info(self, message: str) -> str:
        self.logger.log(message)
        return message

    def _warn(self, message: str) -> str:
        self.logger.warn(message)
        return message

    def seed_default_catalog(self) -> list[Product]:
        existing = self.shop.list_products()
        if existing:
            return existing

        weapons = self.shop.get_category_by_name("Оружие") or self.shop.create_category(
            "Оружие", "Луки, клинки и осадное снаряжение"
        )
        armor = self.shop.get_category_by_name("Броня") or self.shop.create_category(
            "Броня", "Щиты, кирасы и обереги"
        )
        supplies = self.shop.get_category_by_name("Припасы") or self.shop.create_category(
            "Припасы", "Эликсиры, провизия и ремонтные наборы"
        )

        items = [
            self.shop.create_product("Эльфийский лук", 90, weapons.id, stock=4, atk_bonus=8),
            self.shop.create_product("Кованый меч", 100, weapons.id, stock=4, atk_bonus=10),
            self.shop.create_product("Башенный щит", 85, armor.id, stock=4, def_bonus=7, hp_bonus=15),
            self.shop.create_product("Пластинчатый доспех", 120, armor.id, stock=3, def_bonus=10, hp_bonus=25),
            self.shop.create_product("Эликсир стойкости", 55, supplies.id, stock=6, hp_bonus=30),
            self.shop.create_product("Знамя отваги", 75, supplies.id, stock=5, atk_bonus=4, def_bonus=3),
        ]
        return self._info(f"Каталог заполнен ({len(items)} позиций)") and items  # type: ignore[return-value]

    def buy_item_for_unit(
        self, product_id: int, unit: Unit, treasury: TreasuryAccount
    ) -> tuple[str, PurchaseRecord | None]:
        product = self.shop.get_product(product_id)
        if product is None:
            return self._warn(f"Товар #{product_id} не найден"), None
        if product.stock <= 0:
            return self._warn(f"Товара '{product.name}' нет в наличии"), None
        if not treasury.withdraw(product.price, note=f"Покупка '{product.name}' для {unit.name}"):
            return (
                self._warn(
                    f"Недостаточно золота у фракции '{treasury.owner}' для покупки '{product.name}' ({product.price})"
                ),
                None,
            )

        record = self.shop.record_purchase(
            product_id=product.id, buyer_faction=treasury.owner, unit_name=unit.name, quantity=1
        )
        unit.equipped_items.append(product.name)
        if product.atk_bonus:
            unit.stats.boost_attack(product.atk_bonus)
        if product.def_bonus:
            unit.stats.boost_defense(product.def_bonus)
        if product.hp_bonus:
            unit.stats.boost_max_hp(product.hp_bonus)

        equip_msg = f"{unit.name} экипировал '{product.name}'"
        msg = f"Покупка оформлена: {equip_msg}. Остаток казны '{treasury.owner}': {treasury.balance}"
        return self._info(msg), record

    def run_strategy_comparison(
        self, actor: Unit, enemies: list[GameObject], strategy
    ) -> str:
        ctx = TacticianContext(strategy)
        decision = ctx.execute_turn(actor, enemies)
        return self._info(decision)

    def build_skirmish_scenario(self) -> dict[str, object]:
        bmap: BattleMap = (
            MapBuilder(8, 8)
            .add_forest_patch([(2, 2), (2, 3), (3, 2)])
            .add_hills([(5, 4), (5, 5)])
            .add_obstacles([(4, 2), (4, 3)])
            .build()
        )
        engine = TurnEngine(battle_map=bmap, order_chain=build_default_order_chain())

        forest_factory = ForestFactionFactory()
        iron_factory = IronFactionFactory()

        forest_bundle = (
            ArmyBuilder("Лес")
            .add_archer("Лесной следопыт", 1, 2)
            .add_knight("Хранитель рощи", 2, 2)
            .add_healer("Друид", 1, 3)
            .add_fort("Крепость Леса", 0, 2)
            .build_bundle()
        )
        iron_bundle = (
            ArmyBuilder("Железный союз")
            .add_knight("Железный страж", 6, 4)
            .add_catapult("Осадный молот", 7, 5)
            .add_fort("Цитадель Железа", 7, 4)
            .build_bundle()
        )

        forest_mine = GoldMine("mine_forest", "Прииск Леса", "Лес", Position(1, 0), income_gold=35)
        iron_mine = GoldMine("mine_iron", "Рудник Железа", "Железный союз", Position(6, 7), income_gold=35)

        for obj in [*forest_bundle.all_objects(), *iron_bundle.all_objects(), forest_mine, iron_mine]:
            engine.add_object(obj)

        engine.start_faction_turn("Лес")
        order_msg = engine.submit_order(Order("combat", "Наступление на позиции противника"))
        step_logs = engine.run_autonomous_step("Лес", NearestTargetStrategy())

        forest_fort = next((o for o in forest_bundle.buildings if isinstance(o, Fort)), None)
        iron_fort = next((o for o in iron_bundle.buildings if isinstance(o, Fort)), None)
        scout = forest_factory.create_scout(Position(3, 3))
        iron_base = iron_factory.create_base(Position(6, 2))

        return {
            "map": bmap,
            "engine": engine,
            "forest": forest_bundle,
            "iron": iron_bundle,
            "forest_fort": forest_fort,
            "iron_fort": iron_fort,
            "scout": scout,
            "iron_base": iron_base,
            "order_msg": order_msg,
            "step_logs": step_logs,
        }

    def simulate_rounds(
        self,
        engine: TurnEngine,
        rounds: int = 2,
        forest_strategy=None,
        iron_strategy=None,
    ) -> list[str]:
        default_strategy = NearestTargetStrategy()
        strategies = {
            "Лес": forest_strategy or default_strategy,
            "Железный союз": iron_strategy or default_strategy,
        }
        timeline: list[str] = []
        for round_idx in range(1, rounds + 1):
            timeline.append(f"=== Раунд {round_idx} ===")
            for faction, strategy in strategies.items():
                timeline.append(engine.start_faction_turn(faction))
                step_logs = engine.run_autonomous_step(faction, strategy)
                timeline.extend(step_logs)
        return timeline