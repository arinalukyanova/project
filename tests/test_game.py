from unittest.mock import MagicMock
from core.models import Archer, BattleMap, Catapult, Fort, Healer, Knight, Position, StatusEffect, WatchTower
from patterns.behavioral import (
    CombatOrderHandler,
    DefensiveHoldStrategy,
    EconomyOrderHandler,
    NearestTargetStrategy,
    Order,
    SquadCollection,
    StrongestThreatStrategy,
    ValidationOrderHandler,
    WeakestTargetStrategy,
)
from patterns.creational import (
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
    GameLogger,
    LegacyLoggerAdapter,
    MarkdownDevice,
    MatchSummaryData,
    MatchSummaryReportView,
    TurnReportView,
    VaultProxy,
)
from storage.database import ShopRepository


def test_archer_attacks_fort_and_reduces_hp():
    archer = Archer("a1", "Лучник", "Игрок 1", Position(0, 0))
    fort = Fort("f1", "Форт", "Игрок 2", Position(1, 0))

    msg = archer.attack_target(fort)

    assert "атаковал" in msg
    assert fort.stats.hp < 280


def test_archer_volley_and_out_of_range():
    archer = Archer("a_vol", "Стрелок", "Лес", Position(0, 0))
    far_enemy = Fort("f_far", "Дальний форт", "Враг", Position(5, 5))
    near_enemy_1 = Knight("k_n1", "Враг 1", "Враг", Position(1, 0))
    near_enemy_2 = Knight("k_n2", "Враг 2", "Враг", Position(0, 2))

    far_msg = archer.attack_target(far_enemy)
    assert "вне дальности" in far_msg

    volley = archer.volley_shot([near_enemy_1, near_enemy_2], max_targets=2)
    assert len(volley) == 2
    assert archer.damage_dealt_total > 0


def test_knight_charge_rally_and_catapult_siege():
    knight = Knight("k_ch", "Рыцарь", "Лес", Position(1, 1))
    ally = Archer("a_al", "Союзник", "Лес", Position(2, 1))
    fort = Fort("f_sg", "Крепость", "Враг", Position(2, 1))
    cat = Catapult("c_sg", "Катапульта", "Лес", Position(0, 1))

    rally_msgs = knight.rally_cry([ally])
    assert len(rally_msgs) == 1
    assert ally.has_effect("Боевой дух")

    charge_msg = knight.charge_attack(fort)
    assert "[Таран]" in charge_msg

    siege_msg = cat.siege_shot(fort)
    assert "[Осадный залп]" in siege_msg


def test_watchtower_bombard_and_repair():
    tower = WatchTower("tw1", "Башня", "Лес", Position(2, 2), fire_power=20)
    enemy = Knight("ke1", "Враг", "Враг", Position(3, 2))
    ally_unit = Knight("ka1", "Свой", "Лес", Position(1, 2))

    assert "союзником" in tower.bombard(ally_unit)
    res = tower.bombard(enemy)
    assert "обстреляла" in res
    assert enemy.stats.hp < 135

    tower.stats.hp = 120
    rep = tower.repair(40)
    assert "отремонтирована" in rep
    assert tower.stats.hp == 160


def test_healer_restores_hp_and_blesses():
    healer = Healer("h1", "Лекарь", "Лес", Position(1, 1), heal_power=20)
    knight = Knight("k1", "Рыцарь", "Лес", Position(2, 1))
    knight.stats.hp = 80

    msg = healer.heal_ally(knight)
    assert "исцелил" in msg
    assert knight.stats.hp == 100

    bless_msg = healer.bless_ally(knight)
    assert "Благословение" in bless_msg
    assert knight.has_effect("Благословение")


def test_status_effect_dot_hot_and_expiration():
    knight = Knight("k2", "Страж", "Лес", Position(0, 0))
    knight.apply_effect(StatusEffect(name="Яд", duration=2, dot_damage=10))
    knight.apply_effect(StatusEffect(name="Регенерация", duration=1, heal_per_turn=5))

    logs_1 = knight.process_effects()
    assert any("10 урона" in line for line in logs_1)
    assert any("закончился" in line for line in logs_1)
    assert knight.dispel_effect("Яд") is True

    logs_2 = knight.process_effects()
    assert logs_2 == []


def test_vault_proxy_access_edit_and_revoke():
    proxy = VaultProxy(has_access=False, can_edit=False, role="гость")
    assert proxy.read_plans() == "Доступ запрещён"
    assert proxy.write_plan("Новый план") == "Недостаточно прав для изменения плана"

    proxy.grant_access(can_edit=True)
    assert "Секретный план" in proxy.read_plans()
    assert "План обновлён" in proxy.write_plan("Атака на рассвете")

    proxy.revoke_access()
    assert proxy.read_plans() == "Доступ запрещён"
    assert len(proxy.audit_log) >= 5


def test_logger_with_mock():
    mock_legacy = MagicMock()
    adapter: GameLogger = LegacyLoggerAdapter(mock_legacy)

    adapter.log("Ход начался")
    adapter.warn("Мало золота")
    adapter.error("Сбой связи")

    mock_legacy.write_line.assert_called_once_with("Ход начался")
    mock_legacy.write_tagged.assert_any_call("WARN", "Мало золота")
    mock_legacy.write_tagged.assert_any_call("ERROR", "Сбой связи")


def test_bridge_views_across_devices():
    buf = FileBufferDevice()
    md = MarkdownDevice()
    con = ConsoleDevice()

    turn_view = TurnReportView(buf)
    econ_view = EconomyReportView(md, gold=240, income=50)
    summary = MatchSummaryData(turn_number=3, active_faction="Лес", alive_units=4, gold=240)
    sum_view = MatchSummaryReportView(con, summary)

    r1 = turn_view.render("Ход 2")
    r2 = econ_view.render("Казна")
    r3 = sum_view.render("Итог")

    assert "Буфер [1]" in r1
    assert "**Казна: казна 240 золота" in r2
    assert "Консоль: Итог -> Ход 3" in r3


def test_strategies_and_order_chain():
    actor = Archer("a2", "Стрелок", "Лес", Position(0, 0))
    weak = Archer("e1", "Слабый", "Враг", Position(2, 0))
    weak.stats.hp = 30
    strong = Knight("e2", "Сильный", "Враг", Position(1, 0))

    assert WeakestTargetStrategy().choose_target(actor, [weak, strong]) is weak
    assert NearestTargetStrategy().choose_target(actor, [weak, strong]) is strong
    assert StrongestThreatStrategy().choose_target(actor, [weak, strong]) is strong
    assert DefensiveHoldStrategy().choose_target(actor, [weak, strong]) is strong

    chain = ValidationOrderHandler()
    chain.set_next(EconomyOrderHandler()).set_next(CombatOrderHandler())
    assert "Экономика" in chain.handle(Order("economy", "Построить шахту"))
    assert "Армия" in chain.handle(Order("combat", "Атаковать форт"))
    assert "Отклонён" in chain.handle(Order("combat", "   "))
    assert "не нашёл обработчика" in chain.handle(Order("unknown", "Приказ"))


def test_factories_builder_and_iterator():
    cfg1 = GameConfig()
    cfg2 = GameConfig()
    assert cfg1 is cfg2
    assert "Конфиг" in cfg1.summary()

    _ = KnightFactory().create_unit("Рыцарь 1", "Лес", Position(0, 0))
    _ = HealerFactory().create_unit("Лекарь 1", "Лес", Position(0, 1))
    _ = CatapultFactory().create_unit("Катапульта 1", "Лес", Position(0, 2))
    _ = MilitiaFactory().create_unit("Ополченец 1", "Лес", Position(0, 3))

    forest = ForestFactionFactory()
    iron = IronFactionFactory()
    scout = forest.create_scout(Position(1, 1))
    base = iron.create_base(Position(4, 4))
    assert scout.owner == "Лес"
    assert base.owner == "Железный союз"

    bundle = (
        ArmyBuilder("Лес")
        .add_archer("Лучник А", 1, 1)
        .add_knight("Рыцарь Б", 2, 1)
        .add_fort("Форт А", 0, 0)
        .build_bundle()
    )
    assert bundle.total_gold_value() > 0
    alive_attackers = list(SquadCollection(bundle.all_objects(), only_alive=True, require_attack=True))
    assert len(alive_attackers) == 2

    bmap: BattleMap = MapBuilder(5, 5).add_obstacles([(2, 2)]).build()
    assert bmap.get_tile(Position(2, 2)).is_blocked is True
    assert bmap.count_passable_tiles() == 24


def test_orm_crud_in_memory():
    repo = ShopRepository("sqlite:///:memory:")
    weapons = repo.create_category("Оружие", "Боевое снаряжение")
    armor = repo.create_category("Броня", "Защитное снаряжение")

    sword = repo.create_product("Меч", 120, weapons.id, stock=3, atk_bonus=7)
    assert len(repo.get_products_by_category(weapons.id)) == 1
    assert len(repo.get_affordable_products(150)) == 1
    assert repo.total_catalog_value() == 360

    repo.update_product_price(sword.id, 95)
    assert repo.get_product(sword.id).price == 95

    rec = repo.record_purchase(sword.id, "Лес", "Лучник", quantity=1)
    assert rec is not None
    assert repo.get_product(sword.id).stock == 2
    assert len(repo.list_purchases_by_faction("Лес")) == 1

    repo.update_product_category(sword.id, armor.id)
    assert len(repo.get_products_by_category(weapons.id)) == 0
    assert len(repo.get_products_by_category(armor.id)) == 1

    assert repo.delete_category_with_products(armor.id) is True
    assert repo.get_products_by_category(armor.id) == []