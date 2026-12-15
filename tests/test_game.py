from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from core.models import (
    Archer,
    BattleMap,
    Fort,
    GoldMine,
    Healer,
    Knight,
    Position,
    StatusEffect,
    WatchTower,
)
from patterns.behavioral import (
    CombatOrderHandler,
    DiplomacyOrderHandler,
    EconomyOrderHandler,
    NearestTargetStrategy,
    Order,
    SquadCollection,
    StrongestThreatStrategy,
    ValidationOrderHandler,
    WeakestTargetStrategy,
)
from patterns.creational import (
    ArcherFactory,
    ArmyBuilder,
    CatapultFactory,
    ForestFactionFactory,
    GameConfig,
    HealerFactory,
    IronFactionFactory,
    KnightFactory,
    MapBuilder,
    MilitiaFactory,
)
from patterns.structural import (
    ConsoleDevice,
    EconomyReportView,
    FileBufferDevice,
    LegacyLogger,
    LegacyLoggerAdapter,
    MarkdownDevice,
    MatchSummaryData,
    MatchSummaryReportView,
    TurnReportView,
    VaultProxy,
)
from storage.database import ShopRepository


@pytest.mark.unit
def test_archer_attacks_fort_and_reduces_hp() -> None:
    archer = Archer("a1", "Следопыт", "Лес", Position(1, 1))
    fort = Fort("f1", "Крепость", "Враг", Position(3, 1))
    initial_hp = fort.stats.hp

    msg = archer.attack_target(fort)

    assert "атаковал" in msg
    assert fort.stats.hp < initial_hp


@pytest.mark.unit
def test_archer_volley_and_out_of_range() -> None:
    archer = Archer("a2", "Стрелок", "Лес", Position(0, 0))
    near_enemy = Knight("k1", "Страж", "Враг", Position(2, 0))
    far_enemy = Knight("k2", "Дальний", "Враг", Position(5, 5))

    volley_msgs = archer.volley_shot([near_enemy, far_enemy])
    assert any("Страж" in line for line in volley_msgs)
    assert far_enemy.stats.hp == far_enemy.stats.max_hp

    out_msg = archer.attack_target(far_enemy)
    assert "вне дальности" in out_msg


@pytest.mark.unit
def test_knight_charge_rally_and_catapult_siege() -> None:
    knight = Knight("kn1", "Рыцарь", "Лес", Position(2, 2))
    ally = Archer("ar1", "Лучник", "Лес", Position(3, 2))
    enemy_knight = Knight("ek1", "Враг", "Враг", Position(3, 2))
    fort = Fort("ft1", "Цитадель", "Враг", Position(5, 2))
    catapult = CatapultFactory().create_unit("Осада", "Лес", Position(2, 2))

    rally_logs = knight.rally_cry([knight, ally])
    assert len(rally_logs) == 2
    assert ally.has_effect("Боевой дух") is True

    charge_msg = knight.charge_attack(enemy_knight)
    assert "[Таран]" in charge_msg

    siege_msg = catapult.siege_shot(fort)
    assert "[Осадный залп]" in siege_msg


@pytest.mark.unit
def test_watchtower_bombard_and_repair() -> None:
    tower = WatchTower("wt1", "Башня", "Лес", Position(1, 1))
    enemy = Knight("en1", "Налётчик", "Враг", Position(2, 1))

    tower.take_damage(40)
    hp_before_repair = tower.stats.hp
    repair_msg = tower.repair(25)
    assert "отремонтирована" in repair_msg
    assert tower.stats.hp > hp_before_repair

    bombard_msg = tower.bombard(enemy)
    assert "обстреляла" in bombard_msg
    assert enemy.stats.hp < enemy.stats.max_hp


@pytest.mark.unit
def test_healer_restores_hp_and_blesses() -> None:
    healer = Healer("h1", "Друид", "Лес", Position(1, 1))
    wounded = Knight("k_w", "Раненый", "Лес", Position(2, 1))
    wounded.stats.hp = 50

    heal_msg = healer.heal_ally(wounded)
    assert "исцелил" in heal_msg
    assert wounded.stats.hp > 50

    bless_msg = healer.bless_ally(wounded)
    assert "Благословение" in bless_msg
    assert wounded.has_effect("Благословение") is True


@pytest.mark.unit
def test_status_effect_dot_hot_and_expiration() -> None:
    knight = Knight("k2", "Страж", "Лес", Position(0, 0))
    knight.apply_effect(StatusEffect(name="Яд", duration=2, dot_damage=10))
    knight.apply_effect(StatusEffect(name="Регенерация", duration=1, heal_per_turn=5))

    logs_1 = knight.process_effects()
    assert any("10 урона" in line for line in logs_1)
    assert any("закончился" in line for line in logs_1)
    assert knight.has_effect("Яд") is True
    assert knight.has_effect("Регенерация") is False

    logs_2 = knight.process_effects()
    assert any("10 урона" in line for line in logs_2)
    assert knight.has_effect("Яд") is False
    assert knight.process_effects() == []


@pytest.mark.unit
def test_vault_proxy_access_edit_and_revoke() -> None:
    denied_proxy = VaultProxy(has_access=False)
    assert "Доступ запрещён" in denied_proxy.read_plans()
    assert "Недостаточно прав" in denied_proxy.write_plan("Скрытый план")

    allowed_proxy = VaultProxy(has_access=True, can_edit=True, role="командир")
    write_msg = allowed_proxy.write_plan("Обход с фланга")
    assert "План обновлён" in write_msg
    assert "Обход с фланга" in allowed_proxy.read_plans()

    allowed_proxy.revoke_access()
    assert "Доступ запрещён" in allowed_proxy.read_plans()


@pytest.mark.unit
def test_logger_with_mock() -> None:
    mock_logger = MagicMock()
    legacy = LegacyLogger()
    adapter = LegacyLoggerAdapter(legacy)

    mock_logger.log("Тестовое сообщение")
    mock_logger.log.assert_called_once_with("Тестовое сообщение")

    adapter.log("Адаптер работает")
    adapter.warn("Предупреждение")
    adapter.error("Ошибка")
    assert len(legacy.history) == 3
    assert "[LEGACY] Адаптер работает" in legacy.history


@pytest.mark.unit
def test_bridge_views_across_devices() -> None:
    econ_console = EconomyReportView(ConsoleDevice(), gold=200, income=45).render("Казна Леса")
    summary_md = MatchSummaryReportView(
        MarkdownDevice(),
        MatchSummaryData(turn_number=3, active_faction="Лес", alive_units=4, gold=150),
    ).render("Итог матча")
    turn_buf = TurnReportView(FileBufferDevice()).render("Ход №1")

    assert "Казна Леса" in econ_console
    assert "Итог матча" in summary_md
    assert "Ход №1" in turn_buf


@pytest.mark.unit
def test_target_strategies() -> None:
    actor = Archer("a_st", "Охотник", "Лес", Position(0, 0))
    near_strong = Knight("k_str", "Сильный враг", "Враг", Position(1, 0))
    far_weak = Archer("a_wk", "Слабый враг", "Враг", Position(4, 4))
    far_weak.stats.hp = 15

    assert NearestTargetStrategy().choose_target(actor, [far_weak, near_strong]) is near_strong
    assert StrongestThreatStrategy().choose_target(actor, [far_weak, near_strong]) is near_strong
    assert WeakestTargetStrategy().choose_target(actor, [far_weak, near_strong]) is far_weak


@pytest.mark.unit
def test_order_handler_chain() -> None:
    validator = ValidationOrderHandler()
    econ = EconomyOrderHandler()
    combat = CombatOrderHandler()
    diplomacy = DiplomacyOrderHandler()
    validator.set_next(econ).set_next(combat).set_next(diplomacy)

    combat_order = Order("combat", "Атаковать фланг")
    result = validator.handle(combat_order)
    assert "combat" in result and "Атаковать фланг" in result
    assert "CombatOrderHandler" in combat_order.handled_by


@pytest.mark.unit
def test_factories_builder_and_iterator() -> None:
    assert GameConfig() is GameConfig()
    assert "Конфиг" in GameConfig().summary()

    for factory, kind in (
        (ArcherFactory(), "Лучник 1"),
        (KnightFactory(), "Рыцарь 1"),
        (HealerFactory(), "Лекарь 1"),
        (CatapultFactory(), "Катапульта 1"),
        (MilitiaFactory(), "Ополченец 1"),
    ):
        assert factory.create_unit(kind, "Лес", Position(0, 0)).owner == "Лес"

    assert ForestFactionFactory().create_scout(Position(1, 1)).owner == "Лес"
    assert IronFactionFactory().create_base(Position(4, 4)).owner == "Железный союз"

    bundle = (
        ArmyBuilder("Лес")
        .add_archer("Лучник А", 1, 1)
        .add_knight("Рыцарь Б", 2, 1)
        .add_fort("Форт А", 0, 0)
        .build_bundle()
    )
    assert bundle.total_gold_value() > 0
    assert len(list(SquadCollection(bundle.all_objects(), only_alive=True, require_attack=True))) == 2

    bmap: BattleMap = MapBuilder(5, 5).add_obstacles([(2, 2)]).build()
    blocked_tile = bmap.get_tile(Position(2, 2))
    assert blocked_tile is not None and blocked_tile.is_blocked is True
    passable_count = sum(1 for tile in bmap.tiles.values() if tile.is_walkable())
    assert passable_count == 24

    mine = GoldMine("gm1", "Шахта", "Лес", Position(0, 1))
    assert mine.collect_income() == 45


@pytest.mark.integration
def test_orm_crud_in_memory(memory_shop: ShopRepository) -> None:
    cat = memory_shop.create_category("Артефакты", "Редкие предметы")
    prod = memory_shop.create_product("Кольцо ветра", 120, cat.id, stock=3, atk_bonus=5)
    assert prod.id is not None

    fetched = memory_shop.get_product(prod.id)
    assert fetched is not None and fetched.name == "Кольцо ветра"

    memory_shop.update_product_price(prod.id, 95)
    updated = memory_shop.get_product(prod.id)
    assert updated is not None and updated.price == 95

    rec = memory_shop.record_purchase(prod.id, "Лес", "Следопыт", quantity=1)
    assert rec is not None and rec.total_cost == 95
    assert memory_shop.get_product(prod.id).stock == 2

    assert memory_shop.delete_product(prod.id) is True
    assert memory_shop.get_product(prod.id) is None