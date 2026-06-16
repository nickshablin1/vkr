from datetime import datetime, time
from typing import Optional

from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Time, ForeignKey, Column, DateTime

from db.database import Base


class UserOrm(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "USERS"}

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str]
    login: Mapped[str] = mapped_column(unique=True)
    password: Mapped[str]
    created_at: Mapped[datetime] = Column(DateTime(timezone=False))
    updated_at: Mapped[Optional[datetime]] = Column(DateTime(timezone=False))
    is_active: Mapped[bool]
    role: Mapped[str]


class TokenOrm(Base):
    __tablename__ = "tokens"
    __table_args__ = {"schema": "USERS"}

    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str]
    user_id: Mapped[int] = mapped_column(ForeignKey("USERS.users.id"))
    line_id: Mapped[int] = mapped_column(ForeignKey("LINES.lines.id"), nullable=False)
    created_at: Mapped[datetime] = Column(DateTime(timezone=False))
    expired_at: Mapped[datetime] = Column(DateTime(timezone=False))
    is_active: Mapped[bool]


class UsersCorrectionOrm(Base):
    __tablename__ = "users_correction"
    __table_args__ = {"schema": "USERS"}

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("USERS.users.id"))
    field_name: Mapped[str]
    old_value: Mapped[Optional[str]]
    new_value: Mapped[Optional[str]]
    corrector: Mapped[str]
    correction_datetime: Mapped[datetime] = Column(DateTime(timezone=False))


class ShiftOrm(Base):
    __tablename__ = "shifts"
    __table_args__ = {"schema": "USERS"}

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    created_at: Mapped[Optional[datetime]] = Column(DateTime(timezone=False))
    starts_at: Mapped[Optional[time]]
    ends_at: Mapped[Optional[time]]
    is_active: Mapped[bool]


class SessionOrm(Base):
    __tablename__ = "sessions"
    __table_args__ = {"schema": "USERS"}

    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str]
    user_id: Mapped[int] = mapped_column(ForeignKey("USERS.users.id"))
    line_id: Mapped[int] = mapped_column(ForeignKey("LINES.lines.id"), nullable=False)
    shift_id: Mapped[int] = mapped_column(ForeignKey("USERS.shifts.id"), nullable=False)
    created_at: Mapped[datetime] = Column(DateTime(timezone=False))
    is_active: Mapped[bool]