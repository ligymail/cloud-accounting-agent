"""凭证依据例外：记录暂缺依据的原因，月结时据此放行。"""
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import TimestampMixin, UUIDPkMixin


class VoucherEvidenceException(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "voucher_evidence_exceptions"
    __table_args__ = (
        UniqueConstraint("voucher_id", name="uq_evidence_exception_voucher"),
    )

    tenant_id: Mapped[str] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    voucher_id: Mapped[str] = mapped_column(
        ForeignKey("vouchers.id", ondelete="CASCADE"), nullable=False
    )
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
