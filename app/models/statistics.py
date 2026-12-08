from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.product import Product


class Statistics(Base):
    """Daily aggregated stock movement snapshot header."""

    __tablename__ = "statistics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    date: Mapped[date] = mapped_column(Date, unique=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    products: Mapped[list["StatisticsProduct"]] = relationship(
        back_populates="statistics",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class StatisticsProduct(Base):
    """Per-product daily stock addition and removal totals."""

    __tablename__ = "statistics_products"
    __table_args__ = (
        CheckConstraint("added_amount >= 0", name="added_amount_non_negative"),
        CheckConstraint("removed_amount >= 0", name="removed_amount_non_negative"),
    )

    statistics_id: Mapped[int] = mapped_column(
        ForeignKey("statistics.id", ondelete="CASCADE"),
        primary_key=True,
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"),
        primary_key=True,
    )
    added_amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    removed_amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    statistics: Mapped["Statistics"] = relationship(back_populates="products")
    product: Mapped["Product"] = relationship(back_populates="statistics_entries")
