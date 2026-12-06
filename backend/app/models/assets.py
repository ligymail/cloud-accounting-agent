"""资产与计提：固定资产/无形资产、计提记录。"""
from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class FixedAsset(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "fixed_assets"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)  # fixed/intangible
    original_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    residual_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=0.05)
    useful_life_months: Mapped[int] = mapped_column(nullable=False)
    depreciation_method: Mapped[str] = mapped_column(String(20), default="straight")
    monthly_depreciation: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    accumulated_depreciation: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    # 是否适用固定资产一次性税前扣除（税会差异标记）
    one_time_deduction: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active/fully/disposed


class Accrual(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "accruals"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    period: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM
    type: Mapped[str] = mapped_column(String(30), nullable=False)  # depreciation/amortization/payroll/accrual
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    source_id: Mapped[str | None] = mapped_column(String(36))
    voucher_id: Mapped[str | None] = mapped_column(ForeignKey("vouchers.id"))
    status: Mapped[str] = mapped_column(String(20), default="posted")  # posted/reversed
