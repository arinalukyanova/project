from unittest.mock import MagicMock
from core.models import Archer, Fort, Position
from patterns.structural import GameLogger, LegacyLogger, LegacyLoggerAdapter, VaultProxy
from storage.database import ShopRepository


def test_archer_attacks_fort_and_reduces_hp():
    archer = Archer("Лучник", "Игрок 1", Position(0, 0))
    fort = Fort("Форт", "Игрок 2", Position(1, 0))

    msg = archer.attack_target(fort)

    assert "атаковал" in msg
    assert fort.stats.hp < 250


def test_vault_proxy_access_control():
    assert VaultProxy(False).read_plans() == "Доступ запрещён"
    assert VaultProxy(True).read_plans() == "Секретный план осады"


def test_logger_with_mock():
    mock_legacy = MagicMock(spec=LegacyLogger)
    adapter: GameLogger = LegacyLoggerAdapter(mock_legacy)

    adapter.log("Ход начался")

    mock_legacy.write_line.assert_called_once_with("Ход начался")


def test_orm_crud_in_memory():
    repo = ShopRepository("sqlite:///:memory:")
    weapons = repo.create_category("Оружие")
    armor = repo.create_category("Броня")

    sword = repo.create_product("Меч", 120, weapons.id)
    assert len(repo.get_products_by_category(weapons.id)) == 1

    repo.update_product_category(sword.id, armor.id)
    assert len(repo.get_products_by_category(weapons.id)) == 0
    assert len(repo.get_products_by_category(armor.id)) == 1

    assert repo.delete_category_with_products(armor.id) is True
    assert repo.get_products_by_category(armor.id) == []