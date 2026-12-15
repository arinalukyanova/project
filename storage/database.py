from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from sqlalchemy import ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker


class Base(DeclarativeBase):
    pass


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    products: Mapped[list[Product]] = relationship(back_populates="category", cascade="all, delete-orphan")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    stock: Mapped[int] = mapped_column(Integer, default=5)
    atk_bonus: Mapped[int] = mapped_column(Integer, default=0)
    def_bonus: Mapped[int] = mapped_column(Integer, default=0)
    hp_bonus: Mapped[int] = mapped_column(Integer, default=0)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False)
    category: Mapped[Category] = relationship(back_populates="products")
    purchases: Mapped[list[PurchaseRecord]] = relationship(back_populates="product", cascade="all, delete-orphan")


class PurchaseRecord(Base):
    __tablename__ = "purchase_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    buyer_faction: Mapped[str] = mapped_column(String(100), nullable=False)
    unit_name: Mapped[str] = mapped_column(String(100), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    total_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product: Mapped[Product] = relationship(back_populates="purchases")


TModel = TypeVar("TModel", Category, Product, PurchaseRecord)


class ShopRepository:
    def __init__(self, db_url: str = "sqlite:///strategy_shop.db") -> None:
        self.engine = create_engine(db_url, echo=False)
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def _run(self, fn: Callable[[Session], object]) -> object:
        with self.SessionLocal() as session:
            return fn(session)

    def _save(self, session: Session, obj: TModel) -> TModel:
        session.add(obj)
        session.commit()
        session.refresh(obj)
        return obj

    def _edit(self, model: type[TModel], obj_id: int, mutator: Callable[[TModel], None]) -> TModel | None:
        def op(s: Session) -> TModel | None:
            obj = s.get(model, obj_id)
            if not obj:
                return None
            mutator(obj)
            s.commit()
            s.refresh(obj)
            return obj

        return self._run(op)  # type: ignore[return-value]

    def _delete(self, model: type[TModel], obj_id: int) -> bool:
        def op(s: Session) -> bool:
            obj = s.get(model, obj_id)
            if not obj:
                return False
            s.delete(obj)
            s.commit()
            return True

        return bool(self._run(op))

    def create_category(self, name: str, description: str = "") -> Category:
        return self._run(lambda s: self._save(s, Category(name=name, description=description)))  # type: ignore[return-value]

    def list_categories(self) -> list[Category]:
        return self._run(lambda s: list(s.query(Category).order_by(Category.id).all()))  # type: ignore[return-value]

    def get_category(self, category_id: int) -> Category | None:
        return self._run(lambda s: s.get(Category, category_id))  # type: ignore[return-value]

    def get_category_by_name(self, name: str) -> Category | None:
        return self._run(lambda s: s.query(Category).filter(Category.name == name).first())  # type: ignore[return-value]

    def update_category_name(self, category_id: int, new_name: str) -> Category | None:
        return self._edit(Category, category_id, lambda c: setattr(c, "name", new_name))

    def update_category_description(self, category_id: int, new_desc: str) -> Category | None:
        return self._edit(Category, category_id, lambda c: setattr(c, "description", new_desc))

    def create_product(
        self,
        name: str,
        price: int,
        category_id: int,
        stock: int = 5,
        atk_bonus: int = 0,
        def_bonus: int = 0,
        hp_bonus: int = 0,
    ) -> Product:
        prod = Product(
            name=name,
            price=price,
            category_id=category_id,
            stock=stock,
            atk_bonus=atk_bonus,
            def_bonus=def_bonus,
            hp_bonus=hp_bonus,
        )
        return self._run(lambda s: self._save(s, prod))  # type: ignore[return-value]

    def get_product(self, product_id: int) -> Product | None:
        return self._run(lambda s: s.get(Product, product_id))  # type: ignore[return-value]

    def list_products(self) -> list[Product]:
        return self._run(lambda s: list(s.query(Product).order_by(Product.id).all()))  # type: ignore[return-value]

    def get_products_by_category(self, category_id: int) -> list[Product]:
        return self._run(  # type: ignore[return-value]
            lambda s: list(s.query(Product).filter(Product.category_id == category_id).order_by(Product.id).all())
        )

    def get_affordable_products(self, max_price: int) -> list[Product]:
        return self._run(  # type: ignore[return-value]
            lambda s: list(s.query(Product).filter(Product.price <= max_price).order_by(Product.price).all())
        )

    def update_product_price(self, product_id: int, new_price: int) -> Product | None:
        return self._edit(Product, product_id, lambda p: setattr(p, "price", new_price))

    def update_product_category(self, product_id: int, new_category_id: int) -> Product | None:
        return self._edit(Product, product_id, lambda p: setattr(p, "category_id", new_category_id))

    def restock_product(self, product_id: int, add_qty: int) -> Product | None:
        return self._edit(Product, product_id, lambda p: setattr(p, "stock", max(0, p.stock + add_qty)))

    def decrement_stock(self, product_id: int, qty: int = 1) -> bool:
        def op(s: Session) -> bool:
            prod = s.get(Product, product_id)
            if not prod or prod.stock < qty:
                return False
            prod.stock -= qty
            s.commit()
            return True

        return bool(self._run(op))

    def record_purchase(
        self, product_id: int, buyer_faction: str, unit_name: str, quantity: int = 1
    ) -> PurchaseRecord | None:
        def op(s: Session) -> PurchaseRecord | None:
            prod = s.get(Product, product_id)
            if not prod or prod.stock < quantity:
                return None
            prod.stock -= quantity
            rec = PurchaseRecord(
                buyer_faction=buyer_faction,
                unit_name=unit_name,
                quantity=quantity,
                total_cost=prod.price * quantity,
                product_id=prod.id,
            )
            return self._save(s, rec)

        return self._run(op)  # type: ignore[return-value]

    def list_purchases_by_faction(self, faction_name: str) -> list[PurchaseRecord]:
        return self._run(  # type: ignore[return-value]
            lambda s: list(
                s.query(PurchaseRecord)
                .filter(PurchaseRecord.buyer_faction == faction_name)
                .order_by(PurchaseRecord.id)
                .all()
            )
        )

    def total_catalog_value(self) -> int:
        return self._run(lambda s: sum(p.price * p.stock for p in s.query(Product).all()))  # type: ignore[return-value]

    def delete_product(self, product_id: int) -> bool:
        return self._delete(Product, product_id)

    def delete_category_with_products(self, category_id: int) -> bool:
        return self._delete(Category, category_id)