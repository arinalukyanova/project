from core.models import Fort, Position
from patterns.behavioral import CombatOrderHandler, EconomyOrderHandler, Order, SquadCollection, WeakestTargetStrategy
from patterns.creational import ArmyBuilder, ForestFactionFactory, GameConfig
from patterns.structural import ConsoleDevice, LegacyLogger, LegacyLoggerAdapter, TurnReportView, VaultProxy
from storage.database import ShopRepository


def run_demo() -> None:
    cfg = GameConfig()
    print(f"Лимит ходов: {cfg.turn_limit}, золото за ход: {cfg.gold_per_turn}")

    army = ArmyBuilder("Лес").add_archer("Разведчик", 1, 1).add_militia("Страж", 2, 1).build()
    fort = Fort("Крепость", "Враг", Position(3, 1))

    strategy = WeakestTargetStrategy()
    target = strategy.choose_target(army[0], [fort])
    if target:
        print(army[0].attack_target(target))

    chain = EconomyOrderHandler(CombatOrderHandler())
    print(chain.handle(Order("combat", "Держать фланг")))

    for obj in SquadCollection([*army, fort]):
        print(obj.summary())

    print(VaultProxy(True).read_plans())
    view = TurnReportView(ConsoleDevice())
    print(view.render("Ход 1"))

    adapter = LegacyLoggerAdapter(LegacyLogger())
    adapter.log("Демо завершено")

    repo = ShopRepository("sqlite:///:memory:")
    cat = repo.create_category("Снаряжение")
    repo.create_product("Щит", 80, cat.id)
    print("Товаров в категории:", len(repo.get_products_by_category(cat.id)))


if __name__ == "__main__":
    run_demo()