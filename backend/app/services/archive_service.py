"""凭证档案哈希链：为已入账凭证生成防篡改存档指纹并支持完整性校验。"""
import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import Voucher, VoucherArchive, VoucherEntry

ARCHIVED_STATUSES = ("confirmed", "reviewed", "reversed")


def _amount(value) -> str:
    return format(Decimal(str(value)).quantize(Decimal("0.01")), "f")


def voucher_payload(voucher: Voucher) -> dict:
    """凭证可校验内容：不含状态，避免审核/反审核导致指纹变化。"""
    return {
        "voucher_no": voucher.voucher_no,
        "period": voucher.period,
        "voucher_date": voucher.voucher_date.isoformat(),
        "summary": voucher.summary or "",
        "entries": [
            {
                "line_no": entry.line_no,
                "account_code": entry.account.code,
                "account_name": entry.account.name,
                "direction": entry.direction,
                "amount": _amount(entry.amount),
                "summary": entry.summary or "",
            }
            for entry in sorted(voucher.entries, key=lambda item: item.line_no)
        ],
    }


def payload_hash(voucher: Voucher) -> str:
    raw = json.dumps(
        voucher_payload(voucher),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _chain_hash(prev_hash: str | None, digest: str, voucher_id: str, tenant_id: str) -> str:
    raw = f"{prev_hash or ''}|{digest}|{voucher_id}|{tenant_id}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def _load_voucher(db: AsyncSession, voucher_id: str) -> Voucher | None:
    stmt = (
        select(Voucher)
        .where(Voucher.id == voucher_id)
        .options(selectinload(Voucher.entries).selectinload(VoucherEntry.account))
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def _last_archive(db: AsyncSession, tenant_id: str) -> VoucherArchive | None:
    stmt = (
        select(VoucherArchive)
        .where(VoucherArchive.tenant_id == tenant_id)
        .order_by(VoucherArchive.seq.desc())
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def ensure_archived(
    db: AsyncSession, tenant_id: str, voucher: Voucher
) -> VoucherArchive:
    """为凭证建立档案指纹；已存在则直接返回（档案不可改写）。"""
    existing = (
        await db.execute(
            select(VoucherArchive).where(
                VoucherArchive.tenant_id == tenant_id,
                VoucherArchive.voucher_id == voucher.id,
            )
        )
    ).scalar_one_or_none()
    if existing:
        return existing
    last = await _last_archive(db, tenant_id)
    digest = payload_hash(voucher)
    archive = VoucherArchive(
        tenant_id=tenant_id,
        seq=(last.seq + 1) if last else 1,
        voucher_id=voucher.id,
        voucher_no=voucher.voucher_no,
        period=voucher.period,
        payload_hash=digest,
        prev_hash=last.chain_hash if last else None,
        chain_hash=_chain_hash(
            last.chain_hash if last else None, digest, voucher.id, tenant_id
        ),
        payload=voucher_payload(voucher),
    )
    db.add(archive)
    await db.flush()
    return archive


def archive_dict(archive: VoucherArchive) -> dict:
    return {
        "id": archive.id,
        "seq": archive.seq,
        "voucher_id": archive.voucher_id,
        "voucher_no": archive.voucher_no,
        "period": archive.period,
        "payload_hash": archive.payload_hash,
        "prev_hash": archive.prev_hash,
        "chain_hash": archive.chain_hash,
        "created_at": archive.created_at.isoformat() if archive.created_at else None,
    }


async def list_archives(db: AsyncSession, tenant_id: str) -> list[dict]:
    stmt = (
        select(VoucherArchive)
        .where(VoucherArchive.tenant_id == tenant_id)
        .order_by(VoucherArchive.seq)
    )
    return [archive_dict(item) for item in (await db.execute(stmt)).scalars()]


async def rebuild(db: AsyncSession, tenant_id: str) -> dict:
    """为尚未建档的已入账凭证补充档案（按日期+凭证号顺序链接）。"""
    vouchers = list(
        (
            await db.execute(
                select(Voucher)
                .where(
                    Voucher.tenant_id == tenant_id,
                    Voucher.status.in_(ARCHIVED_STATUSES),
                )
                .options(selectinload(Voucher.entries).selectinload(VoucherEntry.account))
                .order_by(Voucher.voucher_date, Voucher.voucher_no)
            )
        ).scalars()
    )
    existing_ids = set(
        (
            await db.execute(
                select(VoucherArchive.voucher_id).where(
                    VoucherArchive.tenant_id == tenant_id
                )
            )
        ).scalars()
    )
    created = 0
    for voucher in vouchers:
        if voucher.id in existing_ids:
            continue
        await ensure_archived(db, tenant_id, voucher)
        created += 1
    total = len(existing_ids) + created
    return {"created": created, "total": total}


async def verify(db: AsyncSession, tenant_id: str) -> dict:
    """校验档案完整性：逐条核对凭证指纹与哈希链。"""
    archives = list(
        (
            await db.execute(
                select(VoucherArchive)
                .where(VoucherArchive.tenant_id == tenant_id)
                .order_by(VoucherArchive.seq)
            )
        ).scalars()
    )
    broken: list[dict] = []
    prev_hash: str | None = None
    for archive in archives:
        issues: list[str] = []
        voucher = await _load_voucher(db, archive.voucher_id)
        if voucher is None:
            issues.append("凭证已不存在")
        else:
            if voucher.tenant_id != tenant_id:
                issues.append("凭证不属于本企业")
            elif payload_hash(voucher) != archive.payload_hash:
                issues.append("凭证内容与档案指纹不一致")
        if archive.prev_hash != prev_hash:
            issues.append("档案链断点")
        expected = _chain_hash(
            archive.prev_hash, archive.payload_hash, archive.voucher_id, tenant_id
        )
        if expected != archive.chain_hash:
            issues.append("档案指纹校验失败")
        if issues:
            broken.append(
                {
                    "seq": archive.seq,
                    "voucher_id": archive.voucher_id,
                    "voucher_no": archive.voucher_no,
                    "issues": issues,
                }
            )
        prev_hash = archive.chain_hash
    return {
        "total": len(archives),
        "valid": len(archives) - len(broken),
        "broken_count": len(broken),
        "broken": broken,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
