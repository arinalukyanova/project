from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker


class Base(DeclarativeBase):
    pass


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    products: Mapped[list[Product]] = relationship(
        back_populates="category",
        cascade="all, delete-orphan",
    )


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), nullable=False)
    category: Mapped[Category] = relationship(back_populates="products")


class ShopRepository:
    def __init__(self, db_url: str = "sqlite:///strategy_shop.db") -> None:
        self.engine = create_engine(db_url, echo=False)
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def create_category(self, name: str) -> Category:
        with self.SessionLocal() as session:
            cat = Category(name=name)
            session.add(cat)
            session.commit()
            session.refresh(cat)
            return cat

    def create_product(self, name: str, price: int, category_id: int) -> Product:
        with self.SessionLocal() as session:
            prod = Product(name=name, price=price, category_id=category_id)
            session.add(prod)
            session.commit()
            session.refresh(prod)
            return prod

    def get_products_by_category(self, category_id: int) -> list[Product]:
        with self.SessionLocal() as session:
            return list(session.query(Product).filter(Product.category_id == category_id).all())

    def update_product_category(self, product_id: int, new_category_id: int) -> Product | None:
        with self.SessionLocal() as session:
            prod = session.get(Product, product_id)
            if not prod:
                return None
            prod.category_id = new_category_id
            session.commit()
            session.refresh(prod)
            return prod

    def delete_category_with_products(self, category_id: int) -> bool:
        with self.SessionLocal() as session:
            cat = session.get(Category, category_id)
            if not cat:
                return False
            session.delete(cat)
            session.commit()
            return True