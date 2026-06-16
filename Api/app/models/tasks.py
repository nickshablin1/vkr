from datetime import datetime, time
from typing import Optional

from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Time, ForeignKey, Column, DateTime

from db.database import Base
from models.users import UserOrm
from models.lines import LinesOrm
from models.products import ProductSkuOrm


class TaskOrm(Base):
    __tablename__ = "tasks"
    __table_args__ = {"schema": "TASKS"}

    id : Mapped[int] = mapped_column(primary_key=True)
    UUID: Mapped[str] = mapped_column(unique=True)
    task_creation_datetime: Mapped[Optional[datetime]] = Column(DateTime(timezone=False))
    task_close_datetime: Mapped[Optional[datetime]] = Column(DateTime(timezone=False))
    equipment_failure_time: Mapped[Optional[datetime]] = Column(DateTime(timezone=False))
    equipment_failure_info: Mapped[Optional[str]]
    equipment_failure_reason: Mapped[Optional[str]]
    equipment_failure_raw_text: Mapped[Optional[str]]
    equipment_failure_corrected_text: Mapped[Optional[str]]
    audio_name: Mapped[Optional[str]]
    supervisor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("USERS.users.id"),
        index=True,
    )
    line_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("LINES.lines.id"),
        index=True,
    )
    sku_id: Mapped[int] = mapped_column(
        ForeignKey("PRODUCTION.product_sku.id"),
        nullable=False,
        index=True,
    )
    status: Mapped[Optional[str]]
    source: Mapped[Optional[str]]

    supervisor: Mapped[Optional[UserOrm]] = relationship(
        "UserOrm",
        lazy="selectin"
    )
    
    line: Mapped[Optional[LinesOrm]] = relationship(
        "LinesOrm",
        lazy="selectin"
    )
    
    sku: Mapped["ProductSkuOrm"] = relationship(
        "ProductSkuOrm",
        lazy="selectin"
    )


class TasksCorrectionOrm(Base):
    __tablename__ = "tasks_correction"
    __table_args__ = {"schema": "TASKS"}

    id: Mapped[int] = mapped_column(primary_key=True)
    task_uuid: Mapped[str] = mapped_column(ForeignKey("TASKS.tasks.UUID"))
    field_name: Mapped[str]
    old_value: Mapped[Optional[str]]
    new_value: Mapped[Optional[str]]
    corrector: Mapped[str]
    correction_datetime: Mapped[datetime] = Column(DateTime(timezone=False))
