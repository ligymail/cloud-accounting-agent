"""原始凭证 + OCR + 银行流水 API。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import BankTransaction, SourceDocument
from ..schemas import BankTransactionIn, SourceDocumentIn
from ..services.ocr_service import recognize
from .deps import get_current_tenant, verify_tenant

router = APIRouter(tags=["documents"])


@router.post("/documents/recognize")
async def recognize_document(_: str = Depends(get_current_tenant)):
    """OCR 识别（可插拔 RapidOCR，默认 mock）。"""
    return await recognize()


@router.post("/documents", status_code=201)
async def create_document(
    payload: SourceDocumentIn,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    data = payload.model_dump()
    data["tenant_id"] = token_tid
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
