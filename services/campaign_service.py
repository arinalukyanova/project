from __future__ import annotations

from dataclasses import dataclass
from core.economy import TreasuryAccount
from core.engine import TurnEngine
from core.models import Position, Unit
from patterns.behavioral import BattleStrategy, Order, build_default_order_chain
from patterns.creational import ArmyBuilder, ForestFactionFactory, GameConfig, IronFactionFactory, MapBuilder
from patterns.structural import ConsoleDevice, GameLogger, TurnReportView
from storage.database import Product, PurchaseRecord, ShopRepository


@dataclass
class CampaignService:
    """Прикладной сервис: связывает казну, магазин SQLAlchemy, фабрики и игровой движок."""

    shop: ShopRepository
    logger: GameLogger

    def seed_default_catalog(self) -> list[Product]:
        weapons = self.shop.get_category_by_name("Оружие") or self.shop.create_category(
            "Оружие", "Клинки, луки и древковое оружие"
        )
        armor = self.shop.get_category_by_name("Броня") or self.shop.create_category(
            "Броня", "Щиты, латы и плащи"
        )
        potions = self.shop.get_category_by_name("Зелья") or self.shop.create_category(
            "Зелья", "Эликсиры восстановления и силы"
        )

        existing = {p.name: p for p in self.shop.list_products()}
        items_spec = [
            ("Эльфийский лук", 90, weapons.id, 4, 8, 0, 0),
            ("Закалённый меч", 110, weapons.id, 4, 10, 0, 0),
            ("Кованый щит", 85, armor.id, 5, 0, 6, 15),
            ("Кольчуга стража", 120, armor.id, 3, 0, 9, 25),
            ("Эликсир бодрости", 50, potions.id, 10, 4, 2, 20),
            ("Осадный таранный клинок", 130, weapons.id, 2, 12, 2, 0),
        ]
        created: list[Product] = []
        for name, price, cat_id, stock, atk_b, def_b, hp_b in items_spec:
            if name in existing:
                created.append(existing[name])
            else:
                created.append(
                    self.shop.create_product(
                        name=name,
                        price=price,
                        category_id=cat_id,
                        stock=stock,
                        atk_bonus=atk_b,
                        def_bonus=def_b,
                        hp_bonus=hp_b,
                    )
                )
        self.logger.log(f"Каталог магазина готов: {len(created)} позиций")
        return created

    def buy_item_for_unit(
        self,
        product_id: int,
        unit: Unit,
        treasury: TreasuryAccount,
    ) -> tuple[str, PurchaseRecord | None]:
        product = self.shop.get_product(product_id)
        if product is None:
            msg = f"Товар #{product_id} не найден"
            self.logger.warn(msg)
            return msg, None
        if product.stock <= 0:
            msg = f"Товара '{product.name}' нет в наличии"
            self.logger.warn(msg)
            return msg, None
        if not treasury.withdraw(product.price, note=f"Покупка '{product.name}' для {unit.name}"):
            msg = f"Недостаточно золота у фракции '{treasury.owner}' для покупки '{product.name}' ({product.price})"
            self.logger.warn(msg)
            return msg, None
        record = self.shop.record_purchase(
            product_id=product.id,
            buyer_faction=treasury.owner,
            unit_name=unit.name,
            quantity=1,
        )
        equip_msg = unit.equip_item(
            item_name=product.name,
            atk_bonus=product.atk_bonus,
            def_bonus=product.def_bonus,
            hp_bonus=product.hp_bonus,
        )
        self.logger.log(equip_msg)
        return equip_msg, record

    def build_skirmish_scenario(self) -> dict[str, object]:
        cfg = GameConfig()
        cfg.configure(
            turn_limit=15,
            gold_per_turn=50,
            starting_gold=300,
            difficulty="standard",
            map_size=(8, 8),
        )

        battle_map = (
            MapBuilder(8, 8)
            .add_forest_patch([(2, 2), (2, 3), (3, 2)])
            .add_hills([(4, 4), (4, 5), (5, 4)])
            .add_obstacles([(3, 4), (3, 5)])
            .build()
        )

        forest_factory = ForestFactionFactory()
        iron_factory = IronFactionFactory()

        forest_bundle = (
            ArmyBuilder(forest_factory.faction_name())
            .add_fort("Древний форт", 1, 1)
            .add_mine("Янтарная шахта", 0, 2, income_gold=45)
            .add_tower("Башня ветров", 2, 1, fire_power=18)
            .add_archer("Лесной следопыт", 2, 2)
            .add_knight("Страж чащи", 3, 2)
            .add_healer("Друид рощи", 1, 2, heal_power=25)
            .add_catapult("Корневой метатель", 0, 1)
            .build_bundle()
        )

        iron_bundle = (
            ArmyBuilder(iron_factory.faction_name())
            .add_fort("Цитадель стали", 6, 6)
            .add_mine("Рудный рудник", 7, 5, income_gold=50)
            .add_tower("Бастионная башня", 5, 6, fire_power=20)
            .add_knight("Железный рыцарь", 4, 4)
            .add_militia("Пехотинец союза", 5, 4)
            .add_healer("Полевой лекарь", 6, 5, heal_power=20)
            .add_catapult("Осадный требушет", 7, 6)
            .build_bundle()
        )

        chain = build_default_order_chain()
        order_msg = chain.handle(Order("combat", "Удержать лесной перевал"))
        report_msg = TurnReportView(ConsoleDevice()).render("Сценарий пограничной стычки")

        return {
            "map": battle_map,
            "forest": forest_bundle,
            "iron": iron_bundle,
            "order_msg": order_msg,
            "report_msg": report_msg,
        }

    def simulate_rounds(
        self,
        engine: TurnEngine,
        rounds: int,
        forest_strategy: BattleStrategy,
        iron_strategy: BattleStrategy,
    ) -> list[str]:
        timeline: list[str] = []
        for _ in range(rounds):
            if engine.winner_by_survival() is not None:
                break
            timeline.extend(engine.start_faction_turn("Лес"))
            timeline.extend(engine.support_phase("Лес"))
            timeline.extend(engine.run_autonomous_step("Лес", forest_strategy))

            if engine.winner_by_survival() is not None:
                break
            timeline.extend(engine.start_faction_turn("Железный союз"))
            timeline.extend(engine.support_phase("Железный союз"))
            timeline.extend(engine.run_autonomous_step("Железный союз", iron_strategy))

            engine.finish_round()
        return timeline

    def run_strategy_comparison(self, actor: Unit, enemies: list[Unit], strategy: BattleStrategy) -> str:
        chosen = strategy.choose_target(actor, enemies)
        if chosen is None:
            return f"Стратегия '{strategy.name()}': цель не найдена"
        dist = actor.position.distance_to(chosen.position)
        return (
            f"Стратегия '{strategy.name()}' выбрала цель {chosen.name} "
            f"(HP={chosen.stats.hp}, дистанция={dist})"
        )