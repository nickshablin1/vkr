from datetime import datetime, date
from typing import Optional

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Column, DateTime, Date, ForeignKey

from db.database import Base


class ProductSkuOrm(Base):
    __tablename__ = "product_sku"
    __table_args__ = {"schema": "PRODUCTION"}

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(nullable=False)
    created_at: Mapped[Optional[datetime]] = Column(DateTime(timezone=False))
    is_active: Mapped[bool] = mapped_column(nullable=False)
    line_id: Mapped[int] = mapped_column(ForeignKey("LINES.lines.id"), nullable=False)
    section_id: Mapped[int] = mapped_column(ForeignKey("LINES.section.id"), nullable=False)


class ProductReleaseOrm(Base):
    __tablename__ = "product_release"
    __table_args__ = {"schema": "PRODUCTION"}

    id: Mapped[int] = mapped_column(primary_key=True)
    sku_id: Mapped[int] = mapped_column(ForeignKey("PRODUCTION.product_sku.id"), nullable=False)
    line_id: Mapped[int] = mapped_column(ForeignKey("LINES.lines.id"), nullable=False)
    supervisor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("USERS.users.id"), nullable=True)
    quantity: Mapped[float] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = Column(DateTime(timezone=False), nullable=False)
    release_date: Mapped[Optional[date]] = Column(Date(), nullable=True)
    shift: Mapped[int] = mapped_column(nullable=False)
    type: Mapped[str] = mapped_column(nullable=False) 