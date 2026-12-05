"""税务：申报记录、税务预警。"""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class TaxDeclaration(Base, UUIDPkMixin):
    __tablename__ = "tax_declarations"
    __table_args__ = (
        UniqueConstraint("tenant_id", "tax_type", "period", name="uq_tax_decl"),
    )

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    tax_type: Mapped[str] = mapped_column(String(30), nullable=False)  # vat/surcharge/cit/iit/stamp
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    tax_base: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/declared/paid
    deadline: Mapped[str | None] = mapped_column(String(10))
    declared_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TaxRisk(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "tax_risks"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(30), nullable=False)  # tax_rate_low/mismatch/overdue/invoice
    level: Mapped[str] = mapped_column(String(10), default="warn")  # info/warn/danger
    message: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open/handled
