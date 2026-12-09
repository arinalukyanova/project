from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker


class Base(DeclarativeBase):
    pass


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    products: Mapped[list[Product]] = relationship(
        back_populates="category",
        cascade="all, delete-orphan",
    )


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
    purchases: Mapped[list[PurchaseRecord]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
    )


class PurchaseRecord(Base):
    __tablename__ = "purchase_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    buyer_faction: Mapped[str] = mapped_column(String(100), nullable=False)
    unit_name: Mapped[str] = mapped_column(String(100), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    total_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    product: Mapped[Product] = relationship(back_populates="purchases")


class ShopRepository:
    def __init__(self, db_url: str = "sqlite:///strategy_shop.db") -> None:
        self.engine = create_engine(db_url, echo=False)
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def create_category(self, name: str, description: str = "") -> Category:
        with self.SessionLocal() as session:
            cat = Category(name=name, description=description)
            session.add(cat)
            session.commit()
            session.refresh(cat)
            return cat

    def list_categories(self) -> list[Category]:
        with self.SessionLocal() as session:
            return list(session.query(Category).order_by(Category.id).all())

    def get_category(self, category_id: int) -> Category | None:
        with self.SessionLocal() as session:
            return session.get(Category, category_id)

    def get_category_by_name(self, name: str) -> Category | None:
        with self.SessionLocal() as session:
            return session.query(Category).filter(Category.name == name).first()

    def update_category_name(self, category_id: int, new_name: str) -> Category | None:
        with self.SessionLocal() as session:
            cat = session.get(Category, category_id)
            if not cat:
                return None
            cat.name = new_name
            session.commit()
            session.refresh(cat)
            return cat

    def update_category_description(self, category_id: int, new_desc: str) -> Category | None:
        with self.SessionLocal() as session:
            cat = session.get(Category, category_id)
            if not cat:
                return None
            cat.description = new_desc
            session.commit()
            session.refresh(cat)
            return cat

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
        with self.SessionLocal() as session:
            prod = Product(
                name=name,
                price=price,
                category_id=category_id,
                stock=stock,
                atk_bonus=atk_bonus,
                def_bonus=def_bonus,
                hp_bonus=hp_bonus,
            )
            session.add(prod)
            session.commit()
            session.refresh(prod)
            return prod

    def get_product(self, product_id: int) -> Product | None:
        with self.SessionLocal() as session:
            return session.get(Product, product_id)

    def list_products(self) -> list[Product]:
        with self.SessionLocal() as session:
            return list(session.query(Product).order_by(Product.id).all())

    def get_products_by_category(self, category_id: int) -> list[Product]:
        with self.SessionLocal() as session:
            return list(
                session.query(Product)
                .filter(Product.category_id == category_id)
                .order_by(Product.id)
                .all()
            )

    def get_affordable_products(self, max_price: int) -> list[Product]:
        with self.SessionLocal() as session:
            return list(
                session.query(Product)
                .filter(Product.price <= max_price)
                .order_by(Product.price)
                .all()
            )

    def update_product_price(self, product_id: int, new_price: int) -> Product | None:
        with self.SessionLocal() as session:
            prod = session.get(Product, product_id)
            if not prod:
                return None
            prod.price = new_price
            session.commit()
            session.refresh(prod)
            return prod

    def update_product_category(self, product_id: int, new_category_id: int) -> Product | None:
        with self.SessionLocal() as session:
            prod = session.get(Product, product_id)
            if not prod:
                return None
            prod.category_id = new_category_id
            session.commit()
            session.refresh(prod)
            return prod

    def restock_product(self, product_id: int, add_qty: int) -> Product | None:
        with self.SessionLocal() as session:
            prod = session.get(Product, product_id)
            if not prod:
                return None
            prod.stock = max(0, prod.stock + add_qty)
            session.commit()
            session.refresh(prod)
            return prod

    def decrement_stock(self, product_id: int, qty: int = 1) -> bool:
        with self.SessionLocal() as session:
            prod = session.get(Product, product_id)
            if not prod or prod.stock < qty:
                return False
            prod.stock -= qty
            session.commit()
            return True

    def record_purchase(
        self,
        product_id: int,
        buyer_faction: str,
        unit_name: str,
        quantity: int = 1,
    ) -> PurchaseRecord | None:
        with self.SessionLocal() as session:
            prod = session.get(Product, product_id)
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
            session.add(rec)
            session.commit()
            session.refresh(rec)
            return rec

    def list_purchases_by_faction(self, faction_name: str) -> list[PurchaseRecord]:
        with self.SessionLocal() as session:
            return list(
                session.query(PurchaseRecord)
                .filter(PurchaseRecord.buyer_faction == faction_name)
                .order_by(PurchaseRecord.id)
                .all()
            )

    def total_catalog_value(self) -> int:
        with self.SessionLocal() as session:
            prods = session.query(Product).all()
            return sum(p.price * p.stock for p in prods)

    def delete_product(self, product_id: int) -> bool:
        with self.SessionLocal() as session:
            prod = session.get(Product, product_id)
            if not prod:
                return False
            session.delete(prod)
            session.commit()
            return True

    def delete_category_with_products(self, category_id: int) -> bool:
        with self.SessionLocal() as session:
            cat = session.get(Category, category_id)
            if not cat:
                return False
            session.delete(cat)
            session.commit()
            return True