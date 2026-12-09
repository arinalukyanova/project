from core.engine import TurnEngine
from core.models import Fort, Position
from patterns.behavioral import (
    CombatOrderHandler,
    EconomyOrderHandler,
    NearestTargetStrategy,
    Order,
    SquadCollection,
    StrongestThreatStrategy,
    WeakestTargetStrategy,
)
from patterns.creational import ArmyBuilder, ForestFactionFactory, GameConfig, IronFactionFactory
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


def run_demo() -> None:
    cfg = GameConfig()
    print(cfg.summary())

    repo = ShopRepository("sqlite:///:memory:")
    logger = LegacyLoggerAdapter(LegacyLogger())
    service = CampaignService(shop=repo, logger=logger)

    catalog = service.seed_default_catalog()
    scenario = service.build_skirmish_scenario()
    bmap = scenario["map"]
    forest = scenario["forest"]
    iron = scenario["iron"]

    engine = TurnEngine(battle_map=bmap)
    for obj in [*forest.all_objects(), *iron.all_objects()]:
        engine.add_object(obj)

    print("\n--- Карта поля боя ---")
    print(bmap.render_ascii(engine.objects))

    print("\n--- Ход фракции 'Лес' ---")
    for line in engine.start_faction_turn("Лес"):
        print(line)

    forest_archer = forest.units[0]
    forest_treasury = engine.treasuries["Лес"]
    if catalog:
        buy_msg, _ = service.buy_item_for_unit(catalog[0].id, forest_archer, forest_treasury)
        print(buy_msg)

    print(service.run_strategy_comparison(forest_archer, iron.units, WeakestTargetStrategy()))
    print(service.run_strategy_comparison(forest_archer, iron.units, NearestTargetStrategy()))
    print(service.run_strategy_comparison(forest_archer, iron.units, StrongestThreatStrategy()))

    timeline = service.simulate_rounds(
        engine=engine,
        rounds=2,
        forest_strategy=NearestTargetStrategy(),
        iron_strategy=WeakestTargetStrategy(),
    )
    print("\n--- Хроника раундов ---")
    for entry in timeline[:12]:
        print(entry)

    chain = EconomyOrderHandler(CombatOrderHandler())
    print(chain.handle(Order("combat", "Удержать высоту")))

    alive_units = list(SquadCollection(engine.objects, only_alive=True, require_attack=True))
    print(f"Живых атакующих юнитов: {len(alive_units)}")

    vault = VaultProxy(has_access=True, can_edit=True, role="командир")
    print(vault.read_plans())
    print(vault.write_plan("Фланговый обход через холмы"))

    buf = FileBufferDevice()
    md = MarkdownDevice()
    summary_data = MatchSummaryData(
        turn_number=engine.turn_number,
        active_faction="Лес",
        alive_units=len(alive_units),
        gold=forest_treasury.balance,
    )
    print(TurnReportView(buf).render("Раунд 1"))
    print(EconomyReportView(md, gold=forest_treasury.balance, income=45).render("Сводка казны"))
    print(MatchSummaryReportView(ConsoleDevice(), summary_data).render("Итог матча"))

    enemy_fort = Fort("demo_fort", "Враг", "Враг", Position(5, 5))
    print(enemy_fort.summary())
    _ = ForestFactionFactory()
    _ = IronFactionFactory()
    _ = ArmyBuilder("Тест").build_units()


if __name__ == "__main__":
    run_demo()