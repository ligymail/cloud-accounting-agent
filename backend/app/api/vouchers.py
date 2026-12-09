"""凭证 API：创建（借贷平衡校验）、查询、确认、审核、红冲、删除、附件。"""
import os
import uuid
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import case, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..database import get_db
from ..models import (
    AccountingPeriod,
    Account,
    SourceDocument,
    Voucher,
    VoucherEntry,
    VoucherEvidenceException,
)
from ..schemas import EvidenceExceptionIn, VoucherCreate
from ..services import archive_service, audit_service, evidence_service
from ..services.voucher_service import validate_balance
from .deps import get_current_tenant, require_roles, verify_tenant

router = APIRouter(tags=["vouchers"])

_UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
_ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".xml"}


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
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    if not payload.entries:
        raise HTTPException(400, "凭证至少需要一条分录")
    await _ensure_period_open(db, token_tid, payload.period)
    ok, debit, credit = validate_balance(payload.entries)
    if not ok:
        raise HTTPException(400, f"借贷不平衡：借方 {debit} ≠ 贷方 {credit}")

    # 库存现金不允许为负
    cash = (
        await db.execute(
            select(Account).where(Account.tenant_id == token_tid, Account.code == "1001")
        )
    ).scalar_one_or_none()
    if cash and any(e.account_id == cash.id for e in payload.entries):
        from decimal import Decimal

        net_expr = func.sum(
            case(
                (VoucherEntry.direction == "debit", VoucherEntry.amount),
                else_=-VoucherEntry.amount,
            )
        )
        existing = (
            await db.execute(
                select(func.coalesce(net_expr, 0))
                .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
                .where(
                    Voucher.tenant_id == token_tid,
                    VoucherEntry.account_id == cash.id,
                )
            )
        ).scalar_one()
        delta = sum(
            (
                Decimal(str(e.amount)) if e.direction == "debit" else -Decimal(str(e.amount))
                for e in payload.entries
                if e.account_id == cash.id
            ),
            Decimal("0"),
        )
        after = Decimal(str(cash.opening_balance or 0)) + Decimal(str(existing or 0)) + delta
        if after < 0:
            raise HTTPException(400, "库存现金余额不足，不允许出现负库存现金")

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
    await audit_service.log(
        db,
        token_tid,
        "create",
        "voucher",
        voucher.id,
        detail=f"{voucher.voucher_no} {voucher.summary or ''}".strip(),
    )
    await db.commit()
    loaded = await _load_voucher(db, voucher.id)
    if loaded.status == "confirmed":
        await archive_service.ensure_archived(db, token_tid, loaded)
        await db.commit()
    return loaded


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
    ids = [v.id for v in vouchers]
    docs_by_voucher: dict[str, list[SourceDocument]] = {}
    exceptions: dict[str, VoucherEvidenceException] = {}
    if ids:
        docs = list(
            (
                await db.execute(
                    select(SourceDocument).where(
                        SourceDocument.tenant_id == tenant_id,
                        SourceDocument.voucher_id.in_(ids),
                    )
                )
            ).scalars()
        )
        for d in docs:
            docs_by_voucher.setdefault(d.voucher_id, []).append(d)
        rows = list(
            (
                await db.execute(
                    select(VoucherEvidenceException).where(
                        VoucherEvidenceException.voucher_id.in_(ids)
                    )
                )
            ).scalars()
        )
        exceptions = {e.voucher_id: e for e in rows}
    return [
        {
            **_voucher_dict(v),
            "evidence": evidence_service.evaluate(
                v, docs_by_voucher.get(v.id, []), exceptions.get(v.id)
            ),
        }
        for v in vouchers
    ]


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
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v:
        raise HTTPException(404, "凭证不存在")
    if v.tenant_id != token_tid:
        raise HTTPException(403, "无权访问该企业数据")
    v.status = "confirmed"
    await audit_service.log(
        db, token_tid, "confirm", "voucher", v.id, detail=v.voucher_no
    )
    await archive_service.ensure_archived(db, token_tid, v)
    await db.commit()
    return _voucher_dict(await _load_voucher(db, voucher_id))


async def _ensure_period_open(db: AsyncSession, tenant_id: str, period: str) -> None:
    p = (
        await db.execute(
            select(AccountingPeriod).where(
                AccountingPeriod.tenant_id == tenant_id,
                AccountingPeriod.period == period,
            )
        )
    ).scalar_one_or_none()
    if p and p.status == "closed":
        raise HTTPException(400, f"{period} 已结账，不能修改凭证")


@router.post("/vouchers/{voucher_id}/review")
async def review_voucher(
    voucher_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v or v.tenant_id != token_tid:
        raise HTTPException(404, "凭证不存在")
    await _ensure_period_open(db, token_tid, v.period)
    v.status = "reviewed"
    await audit_service.log(db, token_tid, "review", "voucher", v.id, detail=v.voucher_no)
    await archive_service.ensure_archived(db, token_tid, v)
    await db.commit()
    return _voucher_dict(await _load_voucher(db, voucher_id))


@router.post("/vouchers/{voucher_id}/unreview")
async def unreview_voucher(
    voucher_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v or v.tenant_id != token_tid:
        raise HTTPException(404, "凭证不存在")
    await _ensure_period_open(db, token_tid, v.period)
    v.status = "confirmed"
    await audit_service.log(db, token_tid, "unreview", "voucher", v.id, detail=v.voucher_no)
    await db.commit()
    return _voucher_dict(await _load_voucher(db, voucher_id))


@router.post("/vouchers/{voucher_id}/reverse")
async def reverse_voucher(
    voucher_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """红字冲销：生成一张借贷方向相反、金额相同的凭证。"""
    v = await _load_voucher(db, voucher_id)
    if not v or v.tenant_id != token_tid:
        raise HTTPException(404, "凭证不存在")
    await _ensure_period_open(db, token_tid, v.period)
    existing_nos = set(
        (
            await db.execute(
                select(Voucher.voucher_no).where(
                    Voucher.tenant_id == token_tid, Voucher.period == v.period
                )
            )
        ).scalars()
    )
    base = f"记-{v.period.replace('-', '')}-"
    seq = 1
    while f"{base}{seq:03d}" in existing_nos:
        seq += 1
    red = Voucher(
        tenant_id=token_tid,
        voucher_no=f"{base}{seq:03d}",
        period=v.period,
        voucher_date=v.voucher_date,
        summary=f"红字冲销：{v.summary}",
        source_type="reverse",
        source_ref={"reversed_voucher_id": v.id},
        status="confirmed",
    )
    db.add(red)
    await db.flush()
    for i, e in enumerate(v.entries, 1):
        db.add(
            VoucherEntry(
                voucher_id=red.id,
                account_id=e.account_id,
                direction="credit" if e.direction == "debit" else "debit",
                amount=e.amount,
                summary=f"冲销 {e.summary or ''}".strip(),
                line_no=i,
            )
        )
    v.status = "reversed"
    await audit_service.log(
        db,
        token_tid,
        "reverse",
        "voucher",
        v.id,
        detail=f"{v.voucher_no} → {red.voucher_no}",
    )
    await archive_service.ensure_archived(db, token_tid, v)
    await db.commit()
    red_loaded = await _load_voucher(db, red.id)
    await archive_service.ensure_archived(db, token_tid, red_loaded)
    await db.commit()
    return _voucher_dict(red_loaded)


@router.delete("/vouchers/{voucher_id}")
async def delete_voucher(
    voucher_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v or v.tenant_id != token_tid:
        raise HTTPException(404, "凭证不存在")
    current_period = date.today().strftime("%Y-%m")
    if v.status not in ("draft", "pending") and v.period != current_period:
        raise HTTPException(
            400, "仅允许删除当月凭证；历史凭证请使用「红字冲销」保留完整账务痕迹"
        )
    await _ensure_period_open(db, token_tid, v.period)
    period = v.period
    voucher_no = v.voucher_no
    docs = list(
        (
            await db.execute(
                select(SourceDocument).where(SourceDocument.voucher_id == v.id)
            )
        ).scalars()
    )
    for doc in docs:
        if doc.file_url and doc.file_url.startswith("/uploads/"):
            try:
                (_UPLOAD_DIR / Path(doc.file_url).name).unlink(missing_ok=True)
            except OSError:
                pass
        await db.delete(doc)
    await db.execute(
        delete(VoucherEvidenceException).where(
            VoucherEvidenceException.voucher_id == v.id
        )
    )
    await db.execute(delete(VoucherEntry).where(VoucherEntry.voucher_id == v.id))
    await db.delete(v)
    await db.flush()
    await audit_service.log(db, token_tid, "delete", "voucher", voucher_id, detail=voucher_no)
    # 仅当本期间剩余凭证都是草稿时才重排，避免改动已入账凭证号
    rest = list(
        (
            await db.execute(
                select(Voucher)
                .where(Voucher.tenant_id == token_tid, Voucher.period == period)
                .order_by(Voucher.voucher_no)
            )
        ).scalars()
    )
    if all(item.status in ("draft", "pending") for item in rest):
        base = f"记-{period.replace('-', '')}-"
        for i, item in enumerate(rest, 1):
            item.voucher_no = f"{base}{i:03d}"
    await db.commit()
    return {"deleted": True}


@router.post("/vouchers/{voucher_id}/attachments", status_code=201)
async def upload_attachment(
    voucher_id: str,
    file: UploadFile = File(...),
    doc_type: str = Form("other"),
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """上传凭证依据（发票/回单/合同等），保存到本地并关联凭证。"""
    if doc_type not in evidence_service.DOC_TYPES:
        raise HTTPException(400, "不支持的依据类型")
    v = await _load_voucher(db, voucher_id)
    if not v or v.tenant_id != token_tid:
        raise HTTPException(404, "凭证不存在")
    content = await file.read()
    if not content:
        raise HTTPException(400, "文件为空")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "文件不能超过 10MB")
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in _ALLOWED_EXT:
        raise HTTPException(400, "仅支持图片或 PDF 附件")
    _UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{ext}"
    (_UPLOAD_DIR / stored).write_bytes(content)
    doc = SourceDocument(
        tenant_id=token_tid,
        type=doc_type,
        file_url=f"/uploads/{stored}",
        structured_data={"filename": file.filename},
        voucher_id=v.id,
    )
    db.add(doc)
    await audit_service.log(
        db,
        token_tid,
        "attach",
        "voucher",
        v.id,
        detail=f"{v.voucher_no} 附件 {file.filename}",
    )
    await db.commit()
    await db.refresh(doc)
    return _attachment_dict(doc)


@router.get("/vouchers/{voucher_id}/attachments")
async def list_attachments(
    voucher_id: str,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v or v.tenant_id != token_tid:
        raise HTTPException(404, "凭证不存在")
    rows = list(
        (
            await db.execute(
                select(SourceDocument).where(SourceDocument.voucher_id == voucher_id)
            )
        ).scalars()
    )
    return [_attachment_dict(d) for d in rows]


def _attachment_dict(d: SourceDocument) -> dict:
    return {
        "id": d.id,
        "file_url": d.file_url,
        "filename": (d.structured_data or {}).get("filename"),
        "created_at": d.created_at.isoformat() if d.created_at else None,
    }


@router.get("/vouchers/{voucher_id}/evidence")
async def get_voucher_evidence(
    voucher_id: str,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v or v.tenant_id != token_tid:
        raise HTTPException(404, "凭证不存在")
    return await evidence_service.for_voucher(db, token_tid, v)


@router.post("/vouchers/{voucher_id}/evidence/exception")
async def set_evidence_exception(
    voucher_id: str,
    payload: EvidenceExceptionIn,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v or v.tenant_id != token_tid:
        raise HTTPException(404, "凭证不存在")
    await _ensure_period_open(db, token_tid, v.period)
    existing = (
        await db.execute(
            select(VoucherEvidenceException).where(
                VoucherEvidenceException.voucher_id == v.id
            )
        )
    ).scalar_one_or_none()
    reason = payload.reason.strip()
    if existing:
        existing.reason = reason
    else:
        db.add(
            VoucherEvidenceException(
                tenant_id=token_tid, voucher_id=v.id, reason=reason
            )
        )
    await audit_service.log(
        db,
        token_tid,
        "evidence_exception",
        "voucher",
        v.id,
        detail=f"{v.voucher_no} 暂缺依据：{reason}",
    )
    await db.commit()
    return await evidence_service.for_voucher(db, token_tid, v)


@router.delete("/vouchers/{voucher_id}/evidence/exception")
async def clear_evidence_exception(
    voucher_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    v = await _load_voucher(db, voucher_id)
    if not v or v.tenant_id != token_tid:
        raise HTTPException(404, "凭证不存在")
    await _ensure_period_open(db, token_tid, v.period)
    await db.execute(
        delete(VoucherEvidenceException).where(
            VoucherEvidenceException.voucher_id == v.id
        )
    )
    await audit_service.log(
        db, token_tid, "evidence_clear", "voucher", v.id, detail=v.voucher_no
    )
    await db.commit()
    return await evidence_service.for_voucher(db, token_tid, v)


@router.get("/tenants/{tenant_id}/evidence/completeness")
async def evidence_completeness(
    tenant_id: str,
    period: str | None = None,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    from datetime import date

    return await evidence_service.completeness(
        db, tenant_id, period or date.today().strftime("%Y-%m")
    )


# ---------- P2：凭证档案哈希链 ----------
def _ensure_archive_tenant(tenant_id: str, token_tid: str) -> None:
    if token_tid != tenant_id:
        raise HTTPException(403, "无权访问该企业数据")


@router.get("/tenants/{tenant_id}/archives")
async def list_voucher_archives(
    tenant_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """已入账凭证的档案指纹列表。"""
    _ensure_archive_tenant(tenant_id, token_tid)
    return {"archives": await archive_service.list_archives(db, tenant_id)}


@router.post("/tenants/{tenant_id}/archives/rebuild")
async def rebuild_voucher_archives(
    tenant_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """为历史已入账凭证补充档案（幂等，不改写已有档案）。"""
    _ensure_archive_tenant(tenant_id, token_tid)
    result = await archive_service.rebuild(db, tenant_id)
    await audit_service.log(
        db,
        tenant_id,
        "archive",
        "archive",
        detail=f"补充凭证档案 {result['created']} 份",
    )
    await db.commit()
    return result


@router.get("/tenants/{tenant_id}/archives/verify")
async def verify_voucher_archives(
    tenant_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """校验档案完整性：凭证指纹是否被篡改、哈希链是否连续。"""
    _ensure_archive_tenant(tenant_id, token_tid)
    return await archive_service.verify(db, tenant_id)


async def _load_voucher(db: AsyncSession, voucher_id: str) -> Voucher | None:
    stmt = (
        select(Voucher)
        .where(Voucher.id == voucher_id)
        .options(selectinload(Voucher.entries).selectinload(VoucherEntry.account))
    )
    return (await db.execute(stmt)).scalar_one_or_none()
