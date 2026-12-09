"""原始凭证 + OCR + 数电票导入 + 银行流水 API。"""
import os
import re
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..database import get_db
from ..models import (
    AgentConversation,
    AgentMessage,
    BankTransaction,
    SourceDocument,
    Voucher,
    VoucherEntry,
)
from ..schemas import BankTransactionIn, SourceDocumentIn
from ..services import audit_service, evidence_service
from ..services.invoice_service import (
    DuplicateInvoiceError,
    InvoiceParseError,
    prepare_invoice_import,
)
from .deps import get_current_tenant, require_roles, verify_tenant

router = APIRouter(tags=["documents"])
_UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
_ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".xml"}


@router.post("/documents/evidence")
async def upload_evidence(
    file: UploadFile = File(...),
    doc_type: str = Form("other"),
    note: str | None = Form(None),
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """上传记账依据，返回单据 ID；确认记账时再关联到凭证。"""
    if doc_type not in evidence_service.DOC_TYPES:
        raise HTTPException(400, "不支持的依据类型")
    content = await file.read()
    if not content:
        raise HTTPException(400, "上传文件为空")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "文件不能超过 10MB")
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in _ALLOWED_EXT:
        raise HTTPException(400, "仅支持图片、PDF 或 XML 文件")

    fields: dict = {}
    if doc_type == "invoice":
        try:
            preview = await prepare_invoice_import(db, token_tid, content, file.filename)
        except DuplicateInvoiceError as e:
            raise HTTPException(409, str(e))
        except InvoiceParseError as e:
            raise HTTPException(400, f"发票识别失败：{e}")
        inv = preview["prepared"]["invoice"]
        fields = {
            "invoice_no": inv.get("invoice_no"),
            "amount": inv.get("amount"),
            "tax_amount": inv.get("tax_amount"),
            "seller": inv.get("seller"),
            "buyer": inv.get("buyer"),
        }
        from datetime import date

        try:
            fields["issue_date"] = date.fromisoformat(inv["issue_date"])
        except (KeyError, TypeError, ValueError):
            pass

    _UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{ext}"
    (_UPLOAD_DIR / stored).write_bytes(content)
    doc = SourceDocument(
        tenant_id=token_tid,
        type=doc_type,
        file_url=f"/uploads/{stored}",
        structured_data={"filename": file.filename, "note": note},
        **fields,
    )
    db.add(doc)
    await db.flush()
    await audit_service.log(
        db,
        token_tid,
        "attach",
        "document",
        doc.id,
        detail=f"{evidence_service.DOC_TYPE_LABELS.get(doc_type, doc_type)}：{file.filename}",
    )
    await db.commit()
    await db.refresh(doc)
    return evidence_service.document_dict(doc)


@router.post("/documents/recognize")
async def recognize_document(_: str = Depends(get_current_tenant)):
    """旧 OCR 接口已停用，统一走数电票导入，避免返回示例数据。"""
    raise HTTPException(410, "该接口已停用，请使用数电票导入上传 XML/PDF/图片")


@router.post("/documents/import-invoice")
async def import_invoice_file(
    file: UploadFile = File(...),
    conversation_id: str | None = Form(None),
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """导入数电票（XML/PDF/图片）：解析后生成确认卡，确认后才入账。"""
    content = await file.read()
    if not content:
        raise HTTPException(400, "上传文件为空")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "文件不能超过 10MB")
    try:
        preview = await prepare_invoice_import(db, token_tid, content, file.filename)
    except DuplicateInvoiceError as e:
        raise HTTPException(409, str(e))
    except InvoiceParseError as e:
        raise HTTPException(400, str(e))

    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".xml"}:
        ext = {
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "image/gif": ".gif",
            "application/pdf": ".pdf",
            "text/xml": ".xml",
            "application/xml": ".xml",
        }.get((file.content_type or "").lower(), ".jpg")
    _UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{ext}"
    (_UPLOAD_DIR / stored).write_bytes(content)
    preview["prepared"]["invoice"]["_file_url"] = f"/uploads/{stored}"
    preview["prepared"]["invoice"]["_filename"] = file.filename or f"invoice{ext}"

    conversation = None
    if conversation_id:
        conversation = await db.get(AgentConversation, conversation_id)
        if conversation is not None and conversation.tenant_id != token_tid:
            conversation = None
    if conversation is None:
        conversation = AgentConversation(tenant_id=token_tid)
        db.add(conversation)
        await db.flush()

    invoice_no = preview["prepared"]["invoice"]["invoice_no"]
    card_payload = {
        "title": "确认数电票入账",
        "rows": preview["rows"],
        "reason": "确认后生成会计凭证并写入流水",
        "status": "pending",
        "action": {"type": "invoice", "invoice": preview["prepared"]},
        "vouchers": preview["vouchers"],
    }
    message = AgentMessage(
        conversation_id=conversation.id,
        role="agent",
        content_type="confirm_card",
        content=f"已识别数电票（发票号 {invoice_no}），请核对凭证明细后确认。",
        payload=card_payload,
    )
    db.add(message)
    await db.flush()
    await db.commit()

    return {
        "conversation_id": conversation.id,
        "messages": [
            {
                "id": message.id,
                "role": "agent",
                "content_type": "confirm_card",
                "content": message.content,
                "payload": card_payload,
            }
        ],
    }


@router.post("/documents", status_code=201)
async def create_document(
    payload: SourceDocumentIn,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    data = payload.model_dump()
    data["tenant_id"] = token_tid
    if data.get("invoice_no"):
        dup = (
            await db.execute(
                select(SourceDocument).where(
                    SourceDocument.tenant_id == token_tid,
                    SourceDocument.invoice_no == data["invoice_no"],
                )
            )
        ).scalars().first()
        if dup:
            raise HTTPException(
                409, f"该发票已记账（发票号 {data['invoice_no']}），不能重复记账"
            )
    doc = SourceDocument(**data)
    db.add(doc)
    await db.flush()
    await audit_service.log(
        db,
        token_tid,
        "attach",
        "document",
        doc.id,
        detail=f"新增单据 {doc.invoice_no or doc.type}",
    )
    await db.commit()
    await db.refresh(doc)
    return {"id": doc.id, "invoice_no": doc.invoice_no, "verify_status": doc.verify_status}


@router.get("/tenants/{tenant_id}/documents")
async def list_documents(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(SourceDocument)
        .where(SourceDocument.tenant_id == tenant_id)
        .order_by(SourceDocument.created_at.desc())
    )
    docs = list((await db.execute(stmt)).scalars().all())
    voucher_ids = [d.voucher_id for d in docs if d.voucher_id]
    voucher_nos: dict[str, str] = {}
    if voucher_ids:
        rows = (
            await db.execute(
                select(Voucher).where(
                    Voucher.tenant_id == tenant_id, Voucher.id.in_(voucher_ids)
                )
            )
        ).scalars()
        voucher_nos = {v.id: v.voucher_no for v in rows}
    return [
        {
            "id": d.id,
            "type": d.type,
            "type_label": evidence_service.DOC_TYPE_LABELS.get(d.type, d.type),
            "invoice_no": d.invoice_no,
            "amount": float(d.amount) if d.amount else None,
            "tax_amount": float(d.tax_amount) if d.tax_amount else None,
            "issue_date": d.issue_date.isoformat() if d.issue_date else None,
            "seller": d.seller,
            "buyer": d.buyer,
            "verify_status": d.verify_status,
            "voucher_id": d.voucher_id,
            "voucher_no": voucher_nos.get(d.voucher_id) if d.voucher_id else None,
        }
        for d in docs
    ]


@router.post("/bank/transactions", status_code=201)
async def create_transaction(
    payload: BankTransactionIn,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    data = payload.model_dump()
    data["tenant_id"] = token_tid
    txn = BankTransaction(**data, status="pending")
    db.add(txn)
    await db.flush()
    await audit_service.log(
        db,
        token_tid,
        "create",
        "bank",
        txn.id,
        detail=f"导入银行流水 {txn.trans_date.isoformat()} {txn.direction} {txn.amount}",
    )
    await db.commit()
    await db.refresh(txn)
    return {"id": txn.id, "status": txn.status}


@router.get("/tenants/{tenant_id}/bank/transactions")
async def list_transactions(
    tenant_id: str,
    _: str = Depends(verify_tenant),
    period: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    stmt = select(BankTransaction).where(BankTransaction.tenant_id == tenant_id)
    if period:
        try:
            year, month = (int(x) for x in period.split("-"))
            start = date(year, month, 1)
            end = date(year + (month == 12), month % 12 + 1, 1)
        except (TypeError, ValueError):
            raise HTTPException(400, "期间格式应为 YYYY-MM")
        stmt = stmt.where(
            BankTransaction.trans_date >= start, BankTransaction.trans_date < end
        )
    stmt = stmt.order_by(BankTransaction.trans_date.desc())
    txns = list((await db.execute(stmt)).scalars().all())
    voucher_ids = [t.matched_voucher_id for t in txns if t.matched_voucher_id]
    voucher_nos: dict[str, str] = {}
    if voucher_ids:
        rows = (
            await db.execute(
                select(Voucher).where(
                    Voucher.tenant_id == tenant_id, Voucher.id.in_(voucher_ids)
                )
            )
        ).scalars()
        voucher_nos = {v.id: v.voucher_no for v in rows}
    return [
        {
            "id": t.id,
            "trans_date": t.trans_date.isoformat(),
            "direction": t.direction,
            "amount": float(t.amount),
            "counterparty": t.counterparty,
            "summary": t.summary,
            "status": t.status,
            "matched_voucher_id": t.matched_voucher_id,
            "voucher_no": voucher_nos.get(t.matched_voucher_id) if t.matched_voucher_id else None,
        }
        for t in txns
    ]


# ---------- P1：发票/单据智能匹配 ----------
_BANK_CODES = {"1001", "1002"}
_NAME_STRIP_RE = re.compile(r"[\s（）()【】\[\]·.,，。:：/\\_\-]+")
_LEGAL_SUFFIX_RE = re.compile(r"(有限责任公司|股份有限公司|有限公司|集团|公司)$")


def _norm_name(text: str | None) -> str:
    return _LEGAL_SUFFIX_RE.sub("", _NAME_STRIP_RE.sub("", text or ""))


def _name_hit(name: str | None, texts: list[str | None]) -> bool:
    target = _norm_name(name)
    if len(target) < 2:
        return False
    for text in texts:
        other = _norm_name(text)
        if not other:
            continue
        if target in other or (len(other) >= 2 and other in target):
            return True
    return False


def _voucher_texts(voucher: Voucher) -> list[str | None]:
    texts: list[str | None] = [voucher.summary]
    for entry in voucher.entries:
        texts.append(entry.summary)
        if entry.aux:
            texts.append((entry.aux or {}).get("counterparty"))
    return texts


def _date_gap_score(left: date | None, right: date | None) -> tuple[int, str | None]:
    if not left or not right:
        return 0, None
    gap = abs((left - right).days)
    if gap <= 3:
        return 15, "日期接近"
    if gap <= 15:
        return 8, "日期相近"
    return 0, None


async def _load_period_vouchers(
    db: AsyncSession, tenant_id: str, period: str | None
) -> list[Voucher]:
    stmt = select(Voucher).where(Voucher.tenant_id == tenant_id)
    if period:
        stmt = stmt.where(Voucher.period == period)
    stmt = (
        stmt.options(selectinload(Voucher.entries).selectinload(VoucherEntry.account))
        .order_by(Voucher.voucher_date.desc(), Voucher.voucher_no.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


def _voucher_total(voucher: Voucher, direction: str | None = None) -> Decimal:
    total = Decimal("0")
    for entry in voucher.entries:
        if direction is None or entry.direction == direction:
            total += entry.amount
    return total


def _score_document(doc: SourceDocument, voucher: Voucher) -> tuple[int, list[str]]:
    """按金额、对方单位、日期给单据与凭证的匹配度打分。"""
    score = 0
    reasons: list[str] = []
    amount = doc.amount
    tax = doc.tax_amount or Decimal("0")
    if amount is not None:
        gross = Decimal(str(amount))
        net = gross - Decimal(str(tax))
        entry_amounts = [Decimal(str(e.amount)) for e in voucher.entries]
        if gross and any(abs(v - gross) < Decimal("0.01") for v in entry_amounts):
            score += 60
            reasons.append("金额与价税合计一致")
        elif net and any(abs(v - net) < Decimal("0.01") for v in entry_amounts):
            score += 50
            reasons.append("金额与不含税金额一致")
        else:
            debit_total = _voucher_total(voucher, "debit")
            if gross and abs(debit_total - gross) < Decimal("0.01"):
                score += 35
                reasons.append("金额与借方合计一致")
    counterparty = doc.seller or doc.buyer
    if _name_hit(counterparty, _voucher_texts(voucher)):
        score += 25
        reasons.append("对方单位匹配")
    elif doc.seller and doc.buyer and _name_hit(doc.buyer, _voucher_texts(voucher)):
        score += 25
        reasons.append("对方单位匹配")
    if score > 0:
        gap_score, gap_reason = _date_gap_score(doc.issue_date, voucher.voucher_date)
        if gap_reason:
            score += gap_score
            reasons.append(gap_reason)
    return score, reasons


def _candidate_dict(
    voucher: Voucher, score: int, reasons: list[str], **extra
) -> dict:
    return {
        "voucher_id": voucher.id,
        "voucher_no": voucher.voucher_no,
        "voucher_date": voucher.voucher_date.isoformat(),
        "summary": voucher.summary,
        "amount": float(_voucher_total(voucher, "debit")),
        "score": score,
        "reasons": reasons,
        **extra,
    }


@router.get("/tenants/{tenant_id}/documents/{document_id}/match-candidates")
async def document_match_candidates(
    tenant_id: str,
    document_id: str,
    period: str | None = None,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """为一张单据推荐可关联的凭证（金额/对方/日期匹配）。"""
    doc = await db.get(SourceDocument, document_id)
    if not doc or doc.tenant_id != tenant_id:
        raise HTTPException(404, "单据不存在")
    if not period and doc.issue_date:
        period = doc.issue_date.strftime("%Y-%m")
    vouchers = await _load_period_vouchers(db, tenant_id, period)
    candidates = []
    for voucher in vouchers:
        score, reasons = _score_document(doc, voucher)
        if score <= 0:
            continue
        candidates.append(
            _candidate_dict(
                voucher,
                score,
                reasons,
                already_linked=doc.voucher_id == voucher.id,
            )
        )
    candidates.sort(key=lambda item: (-item["score"], item["voucher_date"]))
    return {
        "document": evidence_service.document_dict(doc),
        "period": period,
        "candidates": candidates[:10],
    }


@router.post("/tenants/{tenant_id}/documents/{document_id}/link")
async def link_document_to_voucher(
    tenant_id: str,
    document_id: str,
    payload: dict,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """将单据关联到指定凭证，补齐记账依据。"""
    if token_tid != tenant_id:
        raise HTTPException(403, "无权访问该企业数据")
    voucher_id = (payload.get("voucher_id") or "").strip()
    if not voucher_id:
        raise HTTPException(400, "请选择要关联的凭证")
    doc = await db.get(SourceDocument, document_id)
    if not doc or doc.tenant_id != tenant_id:
        raise HTTPException(404, "单据不存在")
    voucher = await db.get(Voucher, voucher_id)
    if not voucher or voucher.tenant_id != tenant_id:
        raise HTTPException(404, "凭证不存在")
    if doc.voucher_id and doc.voucher_id != voucher.id:
        raise HTTPException(400, "该单据已关联其他凭证，请先解除关联")
    doc.voucher_id = voucher.id
    await audit_service.log(
        db,
        tenant_id,
        "attach",
        "document",
        doc.id,
        detail=f"关联依据到 {voucher.voucher_no}",
    )
    await db.commit()
    return {
        "document_id": doc.id,
        "voucher_id": voucher.id,
        "voucher_no": voucher.voucher_no,
    }


@router.delete("/tenants/{tenant_id}/documents/{document_id}/link")
async def unlink_document(
    tenant_id: str,
    document_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """解除单据与凭证的关联。"""
    if token_tid != tenant_id:
        raise HTTPException(403, "无权访问该企业数据")
    doc = await db.get(SourceDocument, document_id)
    if not doc or doc.tenant_id != tenant_id:
        raise HTTPException(404, "单据不存在")
    doc.voucher_id = None
    await audit_service.log(
        db, tenant_id, "detach", "document", doc.id, detail="解除依据关联"
    )
    await db.commit()
    return {"document_id": doc.id, "voucher_id": None}


@router.get("/tenants/{tenant_id}/documents/duplicates")
async def duplicate_documents(
    tenant_id: str,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """发票查重：按发票号码聚合同一企业的重复单据。"""
    stmt = (
        select(SourceDocument)
        .where(
            SourceDocument.tenant_id == tenant_id,
            SourceDocument.invoice_no.is_not(None),
            SourceDocument.invoice_no != "",
        )
        .order_by(SourceDocument.created_at)
    )
    docs = list((await db.execute(stmt)).scalars().all())
    groups: dict[str, list[SourceDocument]] = {}
    for doc in docs:
        groups.setdefault(doc.invoice_no, []).append(doc)
    duplicate_groups = {no: items for no, items in groups.items() if len(items) > 1}
    voucher_ids = {
        d.voucher_id for items in duplicate_groups.values() for d in items if d.voucher_id
    }
    voucher_nos: dict[str, str] = {}
    if voucher_ids:
        rows = (
            await db.execute(
                select(Voucher).where(
                    Voucher.tenant_id == tenant_id, Voucher.id.in_(voucher_ids)
                )
            )
        ).scalars()
        voucher_nos = {v.id: v.voucher_no for v in rows}
    return {
        "duplicate_count": len(duplicate_groups),
        "groups": [
            {
                "invoice_no": no,
                "count": len(items),
                "documents": [
                    {
                        **evidence_service.document_dict(doc),
                        "voucher_id": doc.voucher_id,
                        "voucher_no": voucher_nos.get(doc.voucher_id)
                        if doc.voucher_id
                        else None,
                    }
                    for doc in items
                ],
            }
            for no, items in duplicate_groups.items()
        ],
    }


# ---------- P1：银行流水智能匹配 ----------
def _bank_amount(voucher: Voucher, direction: str) -> Decimal:
    total = Decimal("0")
    for entry in voucher.entries:
        if entry.account.code not in _BANK_CODES:
            continue
        if direction == "income" and entry.direction == "debit":
            total += entry.amount
        elif direction == "expense" and entry.direction == "credit":
            total += entry.amount
    return total


def _score_bank_transaction(
    txn: BankTransaction, voucher: Voucher
) -> tuple[int, list[str]]:
    amount = Decimal(str(txn.amount))
    if abs(_bank_amount(voucher, txn.direction) - amount) >= Decimal("0.01"):
        return 0, []
    score = 60
    reasons = ["金额一致"]
    gap_score, gap_reason = _date_gap_score(txn.trans_date, voucher.voucher_date)
    if gap_reason:
        score += gap_score
        reasons.append(gap_reason)
    if _name_hit(txn.counterparty, _voucher_texts(voucher)):
        score += 25
        reasons.append("对方单位匹配")
    return score, reasons


@router.get("/tenants/{tenant_id}/bank/transactions/{txn_id}/match-candidates")
async def bank_match_candidates(
    tenant_id: str,
    txn_id: str,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """为一条银行流水推荐可匹配的已有凭证。"""
    txn = await db.get(BankTransaction, txn_id)
    if not txn or txn.tenant_id != tenant_id:
        raise HTTPException(404, "银行流水不存在")
    if txn.status == "posted":
        raise HTTPException(400, "该流水已生成凭证，无需再匹配")
    period = txn.trans_date.strftime("%Y-%m")
    vouchers = await _load_period_vouchers(db, tenant_id, period)
    candidates = []
    for voucher in vouchers:
        score, reasons = _score_bank_transaction(txn, voucher)
        if score <= 0:
            continue
        candidates.append(
            _candidate_dict(
                voucher,
                score,
                reasons,
                already_linked=txn.matched_voucher_id == voucher.id,
            )
        )
    candidates.sort(key=lambda item: (-item["score"], item["voucher_date"]))
    return {
        "transaction": {
            "id": txn.id,
            "trans_date": txn.trans_date.isoformat(),
            "direction": txn.direction,
            "amount": float(txn.amount),
            "counterparty": txn.counterparty,
            "summary": txn.summary,
            "status": txn.status,
            "matched_voucher_id": txn.matched_voucher_id,
        },
        "candidates": candidates[:10],
    }


@router.post("/tenants/{tenant_id}/bank/transactions/{txn_id}/match")
async def match_bank_transaction(
    tenant_id: str,
    txn_id: str,
    payload: dict,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """把银行流水匹配到已有凭证（不重复生成凭证）。"""
    if token_tid != tenant_id:
        raise HTTPException(403, "无权访问该企业数据")
    voucher_id = (payload.get("voucher_id") or "").strip()
    if not voucher_id:
        raise HTTPException(400, "请选择要匹配的凭证")
    txn = await db.get(BankTransaction, txn_id)
    if not txn or txn.tenant_id != tenant_id:
        raise HTTPException(404, "银行流水不存在")
    if txn.status == "posted":
        raise HTTPException(400, "该流水已生成凭证，不能再次匹配")
    voucher = await db.get(Voucher, voucher_id)
    if not voucher or voucher.tenant_id != tenant_id:
        raise HTTPException(404, "凭证不存在")
    txn.matched_voucher_id = voucher.id
    txn.status = "matched"
    await audit_service.log(
        db,
        tenant_id,
        "attach",
        "bank",
        txn.id,
        detail=f"银行流水匹配 {voucher.voucher_no}",
    )
    await db.commit()
    return {
        "id": txn.id,
        "status": txn.status,
        "matched_voucher_id": voucher.id,
        "voucher_no": voucher.voucher_no,
    }


@router.delete("/tenants/{tenant_id}/bank/transactions/{txn_id}/match")
async def unmatch_bank_transaction(
    tenant_id: str,
    txn_id: str,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """取消银行流水与凭证的匹配关系。"""
    if token_tid != tenant_id:
        raise HTTPException(403, "无权访问该企业数据")
    txn = await db.get(BankTransaction, txn_id)
    if not txn or txn.tenant_id != tenant_id:
        raise HTTPException(404, "银行流水不存在")
    if txn.status == "posted":
        raise HTTPException(400, "该流水已生成凭证，不能取消匹配")
    txn.matched_voucher_id = None
    txn.status = "pending"
    await audit_service.log(
        db, tenant_id, "detach", "bank", txn.id, detail="取消银行流水匹配"
    )
    await db.commit()
    return {"id": txn.id, "status": txn.status, "matched_voucher_id": None}


@router.post("/tenants/{tenant_id}/bank/auto-match")
async def auto_match_bank_transactions(
    tenant_id: str,
    period: str | None = None,
    token_tid: str = Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """按金额与日期自动匹配未处理流水与凭证，存在并列候选时跳过。"""
    if token_tid != tenant_id:
        raise HTTPException(403, "无权访问该企业数据")
    stmt = select(BankTransaction).where(
        BankTransaction.tenant_id == tenant_id, BankTransaction.status == "pending"
    )
    if period:
        try:
            year, month = (int(x) for x in period.split("-"))
            start = date(year, month, 1)
            end = date(year + (month == 12), month % 12 + 1, 1)
        except (TypeError, ValueError):
            raise HTTPException(400, "期间格式应为 YYYY-MM")
        stmt = stmt.where(
            BankTransaction.trans_date >= start, BankTransaction.trans_date < end
        )
    txns = list((await db.execute(stmt)).scalars().all())
    vouchers = await _load_period_vouchers(db, tenant_id, period)
    matched = []
    skipped = []
    for txn in txns:
        scored = []
        for voucher in vouchers:
            score, reasons = _score_bank_transaction(txn, voucher)
            if score > 0:
                scored.append((score, voucher, reasons))
        if not scored:
            skipped.append({"id": txn.id, "reason": "没有金额一致的候选凭证"})
            continue
        scored.sort(key=lambda item: -item[0])
        if len(scored) > 1 and scored[0][0] == scored[1][0]:
            skipped.append({"id": txn.id, "reason": "存在多个同等候选，请手工选择"})
            continue
        score, voucher, reasons = scored[0]
        txn.matched_voucher_id = voucher.id
        txn.status = "matched"
        matched.append(
            {
                "id": txn.id,
                "voucher_id": voucher.id,
                "voucher_no": voucher.voucher_no,
                "score": score,
                "reasons": reasons,
            }
        )
    if matched:
        await audit_service.log(
            db,
            tenant_id,
            "attach",
            "bank",
            matched[0]["id"],
            detail=f"自动匹配银行流水 {len(matched)} 笔",
        )
    await db.commit()
    return {"matched_count": len(matched), "matched": matched, "skipped": skipped}


# ---------- P1：缺票/无票支出报表 ----------
@router.get("/tenants/{tenant_id}/evidence/missing-invoices")
async def missing_invoice_report(
    tenant_id: str,
    period: str,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """缺票/无票支出报表：列出没有发票依据的费用类凭证。"""
    return await evidence_service.missing_invoice_report(db, tenant_id, period)
