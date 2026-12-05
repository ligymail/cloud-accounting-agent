"""凭证 API：创建（借贷平衡校验）、查询、确认。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..database import get_db
from ..models import Voucher, VoucherEntry
from ..schemas import VoucherCreate
from ..services.voucher_service import validate_balance
from .deps import get_current_tenant, verify_tenant

router = APIRouter(tags=["vouchers"])


def _voucher_dict(v: Voucher) -> dict:
    return {
        "id": v.id,
        "voucher_no": v.voucher_no,
        "period": v.period,
        "voucher_date": v.voucher_date.isoformat(),
        "summary": v.summary,
        "source_type": v.source_type,
        "confidence": float(v.confidence) if v.confidence is not None else None,
        "status": v.status,
        "entries": [
            {
                "id": e.id,
                "account_id": e.account_id,
                "account_name": e.account.name,
                "account_code": e.account.code,
                "direction": e.direction,
                "amount": float(e.amount),
                "summary": e.summary,
                "aux": e.aux,
                "line_no": e.line_no,
            }
            for e in v.entries
        ],
    }


@router.post("/vouchers", status_code=201)
async def create_voucher(
    payload: VoucherCreate,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    if not payload.entries:
        raise HTTPException(400, "凭证至少需要一条分录")
    ok, debit, credit = validate_balance(payload.entries)
    if not ok:
        raise HTTPException(400, f"借贷不平衡：借方 {debit} ≠ 贷方 {credit}")

    voucher = Voucher(
        tenant_id=token_tid,
        voucher_no=payload.voucher_no,
        period=payload.period,
        voucher_date=payload.voucher_date,
        summary=payload.summary,
        source_type=payload.source_type,
        source_ref=payload.source_ref,
        confidence=payload.confidence,
        status="pending" if payload.source_type == "auto" else "confirmed",
    )
    db.add(voucher)
    await db.flush()

    for i, e in enumerate(payload.entries, 1):
        db.add(
            VoucherEntry(
                voucher_id=voucher.id,
                account_id=e.account_id,
                direction=e.direction,
                amount=e.amount,
                summary=e.summary,
                aux=e.aux,
                line_no=i,
            )
        )
    await db.commit()
    return await _load_voucher(db, voucher.id)


@router.get("/tenants/{tenant_id}/vouchers")
async def list_vouchers(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(Voucher)
        .where(Voucher.tenant_id == tenant_id)
        .options(selectinload(Voucher.entries).selectinload(VoucherEntry.account))
        .order_by(Voucher.voucher_date.desc(), Voucher.voucher_no.desc())
    )
    vouchers = list((await db.execute(stmt)).scalars().all())
    return [_voucher_dict(v) for v in vouchers]


@router.get("/vouchers/{voucher_id}")
async def get_voucher(
    voucher_id: str,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v:
        raise HTTPException(404, "凭证不存在")
    if v.tenant_id != token_tid:
        raise HTTPException(403, "无权访问该企业数据")
    return _voucher_dict(v)


@router.patch("/vouchers/{voucher_id}/confirm")
async def confirm_voucher(
    voucher_id: str,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v:
        raise HTTPException(404, "凭证不存在")
    if v.tenant_id != token_tid:
        raise HTTPException(403, "无权访问该企业数据")
    v.status = "confirmed"
    await db.commit()
    return _voucher_dict(await _load_voucher(db, voucher_id))


async def _load_voucher(db: AsyncSession, voucher_id: str) -> Voucher | None:
    stmt = (
        select(Voucher)
        .where(Voucher.id == voucher_id)
        .options(selectinload(Voucher.entries).selectinload(VoucherEntry.account))
    )
    return (await db.execute(stmt)).scalar_one_or_none()
