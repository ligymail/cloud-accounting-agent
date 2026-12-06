"""账证核心：科目、会计期间、凭证、凭证分录。"""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class Account(Base, UUIDPkMixin):
    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_account_code"),)

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)  # asset/liability/equity/cost/pnl
    direction: Mapped[str] = mapped_column(String(10), default="debit")  # debit/credit
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("accounts.id"))
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # 期初余额：借方为正、贷方为负
    opening_balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)


class AccountingPeriod(Base, UUIDPkMixin):
    __tablename__ = "accounting_periods"
    __table_args__ = (UniqueConstraint("tenant_id", "period", name="uq_period"),)

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    period: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM
    status: Mapped[str] = mapped_column(String(20), default="open")  # open/closing/closed
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Voucher(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "vouchers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "period", "voucher_no", name="uq_voucher_no"),
    )

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    voucher_no: Mapped[str] = mapped_column(String(30), nullable=False)
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    voucher_date: Mapped[date] = mapped_column(Date, nullable=False)
    summary: Mapped[str | None] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(20), default="manual")  # auto/manual/import
    source_ref: Mapped[dict | None] = mapped_column(JSON)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    preparer: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft/pending/confirmed/audited/posted

    entries: Mapped[list["VoucherEntry"]] = relationship(
        back_populates="voucher",
        cascade="all, delete-orphan",
        order_by="VoucherEntry.line_no",
    )


class VoucherEntry(Base, UUIDPkMixin):
    __tablename__ = "voucher_entries"

    voucher_id: Mapped[str] = mapped_column(
        ForeignKey("vouchers.id", ondelete="CASCADE"), nullable=False
    )
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)  # debit/credit
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    summary: Mapped[str | None] = mapped_column(String(200))
    aux: Mapped[dict | None] = mapped_column(JSON)
    line_no: Mapped[int] = mapped_column(Integer, default=1)

    voucher: Mapped["Voucher"] = relationship(back_populates="entries")
    account: Mapped["Account"] = relationship()
