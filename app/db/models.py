from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(BigInteger, unique=True, nullable=False, index=True)
    created_at = Column(DateTime, server_default=func.now())

    auth = relationship("SmartvendAuth", back_populates="user", uselist=False, lazy="selectin")
    settings = relationship("UserSettings", back_populates="user", uselist=False, lazy="selectin")
    user_controllers = relationship("UserController", back_populates="user", lazy="selectin")


class SmartvendAuth(Base):
    __tablename__ = "smartvend_auth"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    organization_key = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="auth")


class Controller(Base):
    __tablename__ = "controllers"

    id = Column(String, primary_key=True)
    serial_number = Column(String, nullable=True)
    human_name = Column(String, nullable=True)
    timezone = Column(String, nullable=True, default="Europe/Moscow")


class UserController(Base):
    __tablename__ = "user_controllers"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    controller_id = Column(String, ForeignKey("controllers.id"), nullable=False)
    is_active = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="user_controllers")
    controller = relationship("Controller", lazy="selectin")


class UserSettings(Base):
    __tablename__ = "user_settings"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    changes_per_day = Column(Integer, default=1)
    preferred_times = Column(JSON, nullable=True)
    max_up_pct = Column(Float, default=10.0)
    max_down_pct = Column(Float, default=10.0)

    user = relationship("User", back_populates="settings")


class Sale(Base):
    __tablename__ = "sales"

    sale_id = Column(String, primary_key=True)
    controller_id = Column(String, ForeignKey("controllers.id"), nullable=False, index=True)
    created_at = Column(Integer, nullable=False, index=True)
    total_price = Column(Integer, default=0)
    income = Column(Integer, default=0)
    inserted_money = Column(Integer, default=0)
    bill = Column(Integer, default=0)
    coin = Column(Integer, default=0)
    digital = Column(Integer, default=0)
    remote_payment = Column(Integer, default=0)
    remote_deposit = Column(Integer, default=0)
    quantity = Column(Integer, default=0)
    payment_types = Column(JSON, nullable=True)
    raw = Column(JSON, nullable=True)


class ReportLog(Base):
    __tablename__ = "report_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    controller_id = Column(String, ForeignKey("controllers.id"), nullable=False)
    type = Column(String, nullable=False)
    period_from = Column(Integer, nullable=True)
    period_to = Column(Integer, nullable=True)
    metrics = Column(JSON, nullable=True)
    openai_text = Column(Text, nullable=True)
    sent_at = Column(Integer, nullable=True)
    recommendation = Column(JSON, nullable=True)
    feedback = Column(String, nullable=True)
    feedback_text = Column(Text, nullable=True)
