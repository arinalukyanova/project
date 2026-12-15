from __future__ import annotations

import pytest

from core.economy import TreasuryAccount
from core.engine import TurnEngine
from core.models import Archer, BattleMap, GoldMine, Knight, Position, WatchTower
from patterns.behavioral import WeakestTargetStrategy
from patterns.creational import ArmyBuilder, ForestFactionFactory, GameConfig, IronFactionFactory, MapBuilder
from patterns.structural import GameLogger
from services.campaign_service import CampaignService
from storage.database import ShopRepository


class SpyLogger(GameLogger):
    """Лёгкий логгер для тестов — не засоряет вывод и сохраняет сообщения."""

    def __init__(self) -> None:
        self.logs: list[str] = []
        self.warns: list[str] = []
        self.errors: list[str] = []

    def log(self, message: str) -> None:
        self.logs.append(message)

    def warn(self, message: str) -> None:
        self.warns.append(message)

    def error(self, message: str) -> None:
        self.errors.append(message)


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "unit: быстрые изолированные модульные тесты (основа пирамиды)")
    config.addinivalue_line("markers", "integration: тесты взаимодействия нескольких компонентов и БД")
    config.addinivalue_line("markers", "e2e: сквозные сценарии игры и кампании")


@pytest.fixture(autouse=True)
def reset_game_config() -> None:
    """Сбрасывает Singleton GameConfig до и после каждого теста."""
    cfg = GameConfig()
    cfg._id_counter = 0
    cfg.configure(
        turn_limit=25,
        gold_per_turn=50,
        starting_gold=250,
        difficulty="normal",
        map_size=(10, 10),
    )
    yield
    cfg._id_counter = 0
    cfg.configure(
        turn_limit=25,
        gold_per_turn=50,
        starting_gold=250,
        difficulty="normal",
        map_size=(10, 10),
    )


# --- Unit-фикстуры (нижний слой пирамиды) ---


@pytest.fixture
def origin() -> Position:
    return Position(0, 0)


@pytest.fixture
def forest_treasury() -> TreasuryAccount:
    return TreasuryAccount(owner="Лес", initial_balance=300)


@pytest.fixture
def iron_treasury() -> TreasuryAccount:
    return TreasuryAccount(owner="Железный союз", initial_balance=300)


@pytest.fixture
def forest_factory() -> ForestFactionFactory:
    return ForestFactionFactory()


@pytest.fixture
def iron_factory() -> IronFactionFactory:
    return IronFactionFactory()


@pytest.fixture
def sample_map() -> BattleMap:
    return (
        MapBuilder(8, 8)
        .add_forest_patch([(2, 2), (2, 3)])
        .add_hills([(4, 4)])
        .add_obstacles([(3, 4)])
        .build()
    )


# --- Integration / E2E-фикстуры (средний и верхний слои пирамиды) ---


@pytest.fixture
def memory_shop() -> ShopRepository:
    """Изолированная БД SQLite в памяти для каждого теста."""
    return ShopRepository(db_url="sqlite:///:memory:")


@pytest.fixture
def spy_logger() -> SpyLogger:
    return SpyLogger()


@pytest.fixture
def campaign_service(memory_shop: ShopRepository, spy_logger: SpyLogger) -> CampaignService:
    service = CampaignService(shop=memory_shop, logger=spy_logger)
    service.seed_default_catalog()
    return service


@pytest.fixture
def battle_engine(sample_map: BattleMap, forest_treasury: TreasuryAccount, iron_treasury: TreasuryAccount) -> TurnEngine:
    engine = TurnEngine(
        battle_map=sample_map,
        treasuries={"Лес": forest_treasury, "Железный союз": iron_treasury},
    )
    forest_objs = (
        ArmyBuilder("Лес")
        .add_mine("Шахта леса", 0, 1, income_gold=40)
        .add_tower("Башня леса", 1, 1, fire_power=15)
        .add_archer("Лучник леса", 2, 2)
        .build_bundle()
        .all_objects()
    )
    iron_objs = (
        ArmyBuilder("Железный союз")
        .add_mine("Шахта союза", 7, 6, income_gold=40)
        .add_knight("Рыцарь союза", 3, 2)
        .build_bundle()
        .all_objects()
    )
    for obj in [*forest_objs, *iron_objs]:
        engine.add_object(obj)
    return engine


@pytest.fixture
def basic_combatants() -> tuple[Archer, Knight, GoldMine, WatchTower]:
    archer = Archer("u_arc", "Лучник", "Лес", Position(1, 1))
    knight = Knight("u_knt", "Рыцарь", "Железный союз", Position(2, 1))
    mine = GoldMine("b_min", "Шахта", "Лес", Position(0, 1))
    tower = WatchTower("b_twr", "Башня", "Лес", Position(1, 0))
    return archer, knight, mine, tower


@pytest.fixture
def default_strategy() -> WeakestTargetStrategy:
    return WeakestTargetStrategy()