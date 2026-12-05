"""往来款：往来单位、应收应付明细。"""
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class Counterparty(Base, UUIDPkMixin):
    __tablename__ = "counterparties"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_counterparty_name"),)

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(20), default="customer")  # customer/supplier/employee/other
    contact: Mapped[str | None] = mapped_column(String(50))
    phone: Mapped[str | None] = mapped_column(String(20))


class ReceivableItem(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "receivable_items"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    counterparty_id: Mapped[str] = mapped_column(ForeignKey("counterparties.id"), nullable=False)
    direction: Mapped[str] = mapped_column(String(10), nullable=False)  # receivable/payable
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open/near/overdue/settled
    voucher_id: Mapped[str | None] = mapped_column(ForeignKey("vouchers.id"))
