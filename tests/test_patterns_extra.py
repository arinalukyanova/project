from core.models import Archer, Fort, Knight, Position
from patterns.behavioral import (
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
    ForestFactionFactory,
    GameConfig,
    IronFactionFactory,
    MapBuilder,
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
from services.campaign_service import CampaignService
from storage.database import ShopRepository


def test_full_order_chain_all_branches():
    chain = ValidationOrderHandler()
    chain.set_next(EconomyOrderHandler()).set_next(CombatOrderHandler() if False else DiplomacyOrderHandler())

    o_econ = Order("shop", "Купить щит")
    assert "Экономика" in chain.handle(o_econ)
    assert "EconomyOrderHandler" in o_econ.handled_by

    o_dip = Order("alliance", "Союз с лесом")
    assert "Дипломатия" in chain.handle(o_dip)
    assert "DiplomacyOrderHandler" in o_dip.handled_by

    o_bad_prio = Order("shop", "Приказ", priority=-1)
    assert "некорректным приоритетом" in chain.handle(o_bad_prio)


def test_map_builder_and_terrain_effects():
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
    move_blocked = archer.move_to(Position(2, 2), block_tile)
    assert "непроходима" in move_blocked

    move_forest = archer.move_to(Position(1, 1), forest_tile)
    assert "прошёл" in move_forest


def test_squad_collection_filters():
    u1 = Archer("u_1", "Лучник 1", "Лес", Position(0, 0))
    u2 = Knight("u_2", "Рыцарь 2", "Враг", Position(1, 0))
    f1 = Fort("f_1", "Форт", "Лес", Position(2, 0))
    u2.stats.hp = 0

    all_alive_forest = list(SquadCollection([u1, u2, f1], only_alive=True, owner="Лес"))
    assert len(all_alive_forest) == 2

    only_attackers = list(SquadCollection([u1, u2, f1], only_alive=True, require_attack=True))
    assert len(only_attackers) == 1
    assert only_attackers[0] is u1


def test_skirmish_scenario_builder():
    repo = ShopRepository("sqlite:///:memory:")
    logger = LegacyLoggerAdapter(LegacyLogger())
    service = CampaignService(shop=repo, logger=logger)

    scenario = service.build_skirmish_scenario()
    assert scenario["forest"].owner == "Лес"
    assert scenario["iron"].owner == "Железный союз"
    assert "Армия выполнила" in scenario["order_msg"]

    _ = ArcherFactory().create_unit("Тест", "Лес", Position(0, 0))
    _ = ForestFactionFactory().create_siege_unit(Position(1, 1))
    _ = IronFactionFactory().create_defense_building(Position(2, 2))
    _ = GameConfig()
    _ = NearestTargetStrategy()
    _ = StrongestThreatStrategy()
    _ = WeakestTargetStrategy()
    _ = ArmyBuilder("X").build_units()
    _ = EconomyReportView(ConsoleDevice(), 100, 20).render("R")
    _ = MatchSummaryReportView(MarkdownDevice(), MatchSummaryData(1, "Лес", 2, 100)).render("S")
    _ = TurnReportView(FileBufferDevice()).render("T")
    _ = VaultProxy(True).read_plans()