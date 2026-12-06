"""组织与权限：租户、用户。"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class Tenant(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    unified_credit_code: Mapped[str | None] = mapped_column(String(18), unique=True)
    tax_type: Mapped[str] = mapped_column(String(20), default="small")  # small/general
    industry: Mapped[str | None] = mapped_column(String(50))
    accounting_standard: Mapped[str] = mapped_column(String(20), default="small_business")
    plan: Mapped[str] = mapped_column(String(20), default="free")  # free/pro
    status: Mapped[str] = mapped_column(String(20), default="active")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class User(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "users"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    username: Mapped[str | None] = mapped_column(String(50), unique=True)  # 登录账号
    password_hash: Mapped[str | None] = mapped_column(String(200))
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), unique=True)
    role: Mapped[str] = mapped_column(String(20), default="owner")  # owner/accountant/employee
    status: Mapped[str] = mapped_column(String(20), default="active")


class SmsCode(Base, UUIDPkMixin, TimestampMixin):
    """短信验证码（注册 / 找回密码）。"""

    __tablename__ = "sms_codes"

    phone: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    code: Mapped[str] = mapped_column(String(6), nullable=False)
    scene: Mapped[str] = mapped_column(String(20), nullable=False)  # register/reset
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
