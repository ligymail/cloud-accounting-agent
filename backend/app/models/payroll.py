"""员工与薪酬：员工、工资表。"""
from decimal import Decimal

from sqlalchemy import JSON, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class Employee(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "employees"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    id_no: Mapped[str | None] = mapped_column(String(18))
    position: Mapped[str | None] = mapped_column(String(50))
    salary_base: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    social_ins_base: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    provident_base: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    special_deductions: Mapped[dict | None] = mapped_column(JSON)
    social_personal: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    social_company: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    special_monthly: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    cume_taxable: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    cume_tax_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active/resigned


class Payroll(Base, UUIDPkMixin):
    __tablename__ = "payrolls"
    __table_args__ = (
        UniqueConstraint("tenant_id", "employee_id", "period", name="uq_payroll"),
    )

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), nullable=False)
    period: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM
    gross_salary: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    social_ins_company: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    social_ins_personal: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    provident_company: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    provident_personal: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    cumulative_income: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    cumulative_deduct: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    tax: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    net_salary: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=0)
    voucher_id: Mapped[str | None] = mapped_column(ForeignKey("vouchers.id"))
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft/paid
