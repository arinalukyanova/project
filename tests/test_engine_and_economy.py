from __future__ import annotations

import pytest

from core.economy import TreasuryAccount
from core.engine import TurnEngine
from core.models import Archer, BattleMap, Fort, GoldMine, Healer, Knight, Position, WatchTower
from patterns.behavioral import NearestTargetStrategy, Order, TacticianContext, WeakestTargetStrategy, build_default_order_chain
from patterns.structural import ConsoleDevice, TurnReportView
from services.campaign_service import CampaignService
from storage.database import ShopRepository


@pytest.mark.unit
def test_treasury_deposit_withdraw_and_transfer() -> None:
    acc_a = TreasuryAccount("Лес", initial_balance=200)
    acc_b = TreasuryAccount("Союз", initial_balance=100)

    acc_a.deposit(50, note="Награда")
    assert acc_a.balance == 250
    assert acc_a.withdraw(300, note="Дорого") is False
    assert acc_a.balance == 250

    assert acc_a.transfer_to(acc_b, 80, note="Дань") is True
    assert acc_a.balance == 170
    assert acc_b.balance == 180
    assert acc_a.total_earned() == 50
    assert acc_a.total_spent() == 80


@pytest.mark.unit
def test_treasury_validation_errors() -> None:
    with pytest.raises(ValueError):
        TreasuryAccount("Лес", initial_balance=-10)
    acc = TreasuryAccount("Лес", initial_balance=100)
    with pytest.raises(ValueError):
        acc.deposit(0)
    with pytest.raises(ValueError):
        acc.withdraw(-5)


@pytest.mark.unit
def test_tactician_context_execution() -> None:
    archer = Archer("a_test", "Следопыт", "Лес", Position(1, 1))
    enemy = Knight("e_test", "Рыцарь врага", "Враг", Position(2, 1))
    ctx = TacticianContext(WeakestTargetStrategy())

    act_line = ctx.execute_turn(archer, [enemy])
    assert "Слабейшая цель" in act_line


@pytest.mark.integration
def test_turn_engine_turn_start_and_support() -> None:
    bmap = BattleMap(6, 6)
    engine = TurnEngine(battle_map=bmap, order_chain=build_default_order_chain())

    mine = GoldMine("m1", "Шахта", "Лес", Position(0, 0), income_gold=40)
    archer = Archer("u1", "Лучник", "Лес", Position(1, 1))
    healer = Healer("h1", "Лекарь", "Лес", Position(1, 2), heal_power=15)
    tower = WatchTower("t1", "Башня", "Лес", Position(2, 1), fire_power=12)
    enemy_fort = Fort("f1", "Форт врага", "Враг", Position(3, 1))

    for obj in (mine, archer, healer, tower, enemy_fort):
        engine.add_object(obj)

    balance_before = engine.treasuries["Лес"].balance
    start_events = engine.start_faction_turn("Лес")
    assert len(start_events) >= 1
    assert engine.treasuries["Лес"].balance > balance_before

    archer.stats.hp = 50
    support_notes = engine.support_phase("Лес")
    assert any("исцелил" in n for n in support_notes)
    assert any("обстреляла" in n for n in support_notes)


@pytest.mark.integration
def test_turn_engine_repair_recruit_order_and_step() -> None:
    bmap = BattleMap(6, 6)
    engine = TurnEngine(battle_map=bmap, order_chain=build_default_order_chain())
    enemy_fort = Fort("f1", "Форт врага", "Враг", Position(3, 1))
    engine.add_object(enemy_fort)

    enemy_fort.stats.hp = 200
    repaired_ok, rep_msg = engine.repair_building(enemy_fort, heal_amount=30, cost=25)
    assert repaired_ok is True
    assert "отремонтирована" in rep_msg

    new_archer = Archer("u2", "Резервный лучник", "Лес", Position(0, 1))
    rec_ok, rec_msg = engine.recruit_unit(new_archer)
    assert rec_ok is True
    assert "Нанят" in rec_msg

    assert "Армия выполнила" in engine.submit_order(Order("combat", "Удар по врагу"))
    assert len(engine.run_autonomous_step("Лес", NearestTargetStrategy())) >= 1
    assert "Фракция 'Лес'" in engine.faction_summary("Лес")


@pytest.mark.e2e
def test_campaign_service_catalog_purchase_and_strategy(
    memory_shop: ShopRepository,
    spy_logger,
) -> None:
    service = CampaignService(shop=memory_shop, logger=spy_logger)

    catalog = service.seed_default_catalog()
    assert len(catalog) == 6

    archer = Archer("a_test", "Следопыт", "Лес", Position(1, 1))
    enemy = Knight("e_test", "Рыцарь врага", "Враг", Position(2, 1))
    treasury = TreasuryAccount("Лес", initial_balance=200)

    msg, purchase = service.buy_item_for_unit(catalog[0].id, archer, treasury)
    assert "Эльфийский лук" in msg
    assert purchase is not None
    assert archer.stats.attack == 32
    assert treasury.balance == 110
    assert len(spy_logger.logs) >= 2

    comp = service.run_strategy_comparison(archer, [enemy], WeakestTargetStrategy())
    assert "Слабейшая цель" in comp
    assert "Консоль:" in TurnReportView(ConsoleDevice()).render("Тест")