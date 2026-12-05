"""资金：银行账户、银行流水。"""
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class BankAccount(Base, UUIDPkMixin):
    __tablename__ = "bank_accounts"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    account_no: Mapped[str | None] = mapped_column(String(30))
    currency: Mapped[str] = mapped_column(String(10), default="CNY")
    is_active: Mapped[bool] = mapped_column(default=True)


class BankTransaction(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "bank_transactions"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    bank_account_id: Mapped[str | None] = mapped_column(ForeignKey("bank_accounts.id"))
    trans_date: Mapped[date] = mapped_column(Date, nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)  # income/expense
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    balance: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    counterparty: Mapped[str | None] = mapped_column(String(100))
    summary: Mapped[str | None] = mapped_column(String(200))
    category_hint: Mapped[str | None] = mapped_column(String(50))
    matched_voucher_id: Mapped[str | None] = mapped_column(ForeignKey("vouchers.id"))
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/matched/posted
