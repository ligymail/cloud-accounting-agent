"""原始凭证 + OCR + 数电票导入 + 银行流水 API。"""
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import AgentConversation, AgentMessage, BankTransaction, SourceDocument
from ..schemas import BankTransactionIn, SourceDocumentIn
from ..services.invoice_service import (
    DuplicateInvoiceError,
    InvoiceParseError,
    prepare_invoice_import,
)
from .deps import get_current_tenant, verify_tenant

router = APIRouter(tags=["documents"])


@router.post("/documents/recognize")
async def recognize_document(_: str = Depends(get_current_tenant)):
    """旧 OCR 接口已停用，统一走数电票导入，避免返回示例数据。"""
    raise HTTPException(410, "该接口已停用，请使用数电票导入上传 XML/PDF/图片")


@router.post("/documents/import-invoice")
async def import_invoice_file(
    file: UploadFile = File(...),
    conversation_id: str | None = Form(None),
    token_tid: str = Depends(get_current_tenant),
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
    token_tid: str = Depends(get_current_tenant),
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
    return [
        {
            "id": d.id,
            "type": d.type,
            "invoice_no": d.invoice_no,
            "amount": float(d.amount) if d.amount else None,
            "tax_amount": float(d.tax_amount) if d.tax_amount else None,
            "issue_date": d.issue_date.isoformat() if d.issue_date else None,
            "seller": d.seller,
            "buyer": d.buyer,
            "verify_status": d.verify_status,
        }
        for d in docs
    ]


@router.post("/bank/transactions", status_code=201)
async def create_transaction(
    payload: BankTransactionIn,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    data = payload.model_dump()
    data["tenant_id"] = token_tid
    txn = BankTransaction(**data, status="pending")
    db.add(txn)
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
        stmt = stmt.where(BankTransaction.trans_date.like(f"{period}%"))
    stmt = stmt.order_by(BankTransaction.trans_date.desc())
    txns = list((await db.execute(stmt)).scalars().all())
    return [
        {
            "id": t.id,
            "trans_date": t.trans_date.isoformat(),
            "direction": t.direction,
            "amount": float(t.amount),
            "counterparty": t.counterparty,
            "summary": t.summary,
            "status": t.status,
        }
        for t in txns
    ]
