from __future__ import annotations

import pytest

from core.models import Archer, Fort, Knight, Position
from patterns.behavioral import (
    DiplomacyOrderHandler,
    EconomyOrderHandler,
    Order,
    SquadCollection,
    ValidationOrderHandler,
)
from patterns.creational import MapBuilder
from services.campaign_service import CampaignService
from storage.database import ShopRepository


@pytest.mark.unit
def test_full_order_chain_all_branches() -> None:
    chain = ValidationOrderHandler()
    chain.set_next(EconomyOrderHandler()).set_next(DiplomacyOrderHandler())

    o_econ = Order("shop", "Купить щит")
    assert "Экономика" in chain.handle(o_econ)
    assert "EconomyOrderHandler" in o_econ.handled_by

    o_dip = Order("alliance", "Союз с лесом")
    assert "Дипломатия" in chain.handle(o_dip)
    assert "DiplomacyOrderHandler" in o_dip.handled_by

    o_bad_prio = Order("shop", "Приказ", priority=-1)
    assert "некорректным приоритетом" in chain.handle(o_bad_prio)


@pytest.mark.unit
def test_map_builder_and_terrain_effects() -> None:
    bmap = (
        MapBuilder(6, 6)
        .add_forest_patch([(1, 1), (1, 2)])
        .add_hills([(3, 3)])
        .add_obstacles([(2, 2)])
        .build()
    )
    forest_tile = bmap.get_tile(Position(1, 1))
    hill_tile = bmap.get_tile(Position(3, 3))
    block_tile = bmap.get_tile(Position(2, 2))

    assert forest_tile is not None and forest_tile.defense_bonus == 4
    assert hill_tile is not None and hill_tile.defense_bonus == 6
    assert block_tile is not None and block_tile.is_blocked is True

    archer = Archer("a_t", "Лучник", "Лес", Position(0, 1))
    assert "непроходима" in archer.move_to(Position(2, 2), block_tile)
    assert "прошёл" in archer.move_to(Position(1, 1), forest_tile)


@pytest.mark.unit
def test_squad_collection_filters() -> None:
    u1 = Archer("u_1", "Лучник 1", "Лес", Position(0, 0))
    u2 = Knight("u_2", "Рыцарь 2", "Враг", Position(1, 0))
    f1 = Fort("f_1", "Форт", "Лес", Position(2, 0))
    u2.stats.hp = 0

    all_alive_forest = list(SquadCollection([u1, u2, f1], only_alive=True, owner="Лес"))
    assert len(all_alive_forest) == 2

    only_attackers = list(SquadCollection([u1, u2, f1], only_alive=True, require_attack=True))
    assert only_attackers == [u1]


@pytest.mark.e2e
def test_skirmish_scenario_builder(memory_shop: ShopRepository, spy_logger) -> None:
    service = CampaignService(shop=memory_shop, logger=spy_logger)

    scenario = service.build_skirmish_scenario()
    assert scenario["forest"].owner == "Лес"
    assert scenario["iron"].owner == "Железный союз"
    assert "Армия выполнила" in scenario["order_msg"]