from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Column, DateTime, ForeignKey

from db.database import Base


class LinesOrm(Base):
    __tablename__ = "lines"
    __table_args__ = {"schema": "LINES"}

    id: Mapped[int] = mapped_column(primary_key=True)
    line_name: Mapped[str]
    created_at: Mapped[datetime] = Column(DateTime(timezone=False))
    is_active: Mapped[bool]


class SectionOrm(Base):
    __tablename__ = "section"
    __table_args__ = {"schema": "LINES"}

    id: Mapped[int] = mapped_column(primary_key=True)
    line_id: Mapped[int] = mapped_column(ForeignKey("LINES.lines.id"), nullable=False)
    section_name: Mapped[str] = mapped_column(nullable=False)
    created_at: Mapped[Optional[datetime]] = Column(DateTime(timezone=False))
    is_active: Mapped[bool] = mapped_column(nullable=False)