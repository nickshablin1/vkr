from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Column, DateTime, ForeignKey

from db.database import Base


class PlansOrm(Base):
    __tablename__ = "plans"
    __table_args__ = {"schema": "PRODUCTION"}

    id: Mapped[int] = mapped_column(primary_key=True)
    sku_id: Mapped[int] = mapped_column(ForeignKey("PRODUCTION.product_sku.id"), nullable=False)
    value: Mapped[int] = mapped_column(nullable=False)
    created_at: Mapped[Optional[datetime]] = Column(DateTime(timezone=False))
    plan_datetime: Mapped[datetime] = Column(DateTime(timezone=False), nullable=False)
    shift: Mapped[int] = mapped_column(nullable=False)


class PlansCorrectionsOrm(Base):
    __tablename__ = "plans_corrections"
    __table_args__ = {"schema": "PRODUCTION"}

    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("PRODUCTION.plans.id"))
    field_name: Mapped[str]
    old_value: Mapped[Optional[str]]
    new_value: Mapped[Optional[str]]
    corrector: Mapped[str]
    correction_datetime: Mapped[datetime] = Column(DateTime(timezone=False))


class ProductivityOrm(Base):
    __tablename__ = "productivity"
    __table_args__ = {"schema": "PRODUCTION"}

    id: Mapped[int] = mapped_column(primary_key=True)
    line_id: Mapped[int] = mapped_column(ForeignKey("LINES.lines.id"), nullable=False)
    casting_productivity: Mapped[Optional[int]] = mapped_column(nullable=True)
    molding_productivity: Mapped[Optional[int]] = mapped_column(nullable=True)
    packing_productivity: Mapped[Optional[int]] = mapped_column(nullable=True)
    multihead_productivity: Mapped[Optional[int]] = mapped_column(nullable=True)
    total_productivity: Mapped[Optional[int]] = mapped_column(nullable=True)
    created_at: Mapped[Optional[datetime]] = Column(DateTime(timezone=False))
    is_active: Mapped[bool] = mapped_column(nullable=False) 