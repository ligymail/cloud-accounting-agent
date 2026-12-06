"""凭证档案：为已入账凭证保存防篡改指纹，按企业组成哈希链。"""
from sqlalchemy import JSON, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from .base import UUIDPkMixin, TimestampMixin


class VoucherArchive(Base, UUIDPkMixin, TimestampMixin):
    __tablename__ = "voucher_archives"
    __table_args__ = (
        UniqueConstraint("tenant_id", "seq", name="uq_archive_seq"),
        UniqueConstraint("tenant_id", "voucher_id", name="uq_archive_voucher"),
    )

    tenant_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    # 只做逻辑引用，凭证被删除后档案仍保留，便于追踪
    voucher_id: Mapped[str] = mapped_column(String(36), nullable=False)
    voucher_no: Mapped[str] = mapped_column(String(30), nullable=False)
    period: Mapped[str] = mapped_column(String(7), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    prev_hash: Mapped[str | None] = mapped_column(String(64))
    chain_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
