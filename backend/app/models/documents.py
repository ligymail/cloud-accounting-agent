"""原始凭证：发票/银行回单/合同/收据。"""
from datetime import date
from decimal import Decimal

from sqlalchemy import JSON, Date, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class SourceDocument(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "source_documents"

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False)  # invoice/receipt/contract/other
    file_url: Mapped[str | None] = mapped_column(String(500))
    ocr_text: Mapped[str | None] = mapped_column(Text)
    structured_data: Mapped[dict | None] = mapped_column(JSON)
    invoice_no: Mapped[str | None] = mapped_column(String(50))
    invoice_code: Mapped[str | None] = mapped_column(String(50))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    tax_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    issue_date: Mapped[date | None] = mapped_column(Date)
    seller: Mapped[str | None] = mapped_column(String(200))
    buyer: Mapped[str | None] = mapped_column(String(200))
    verify_status: Mapped[str] = mapped_column(String(20), default="unverified")  # unverified/verified/abnormal
    voucher_id: Mapped[str | None] = mapped_column(ForeignKey("vouchers.id"))
