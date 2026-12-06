"""凭证依据规则：按业务类型判断需要什么依据，并计算完整性。"""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import SourceDocument, Voucher, VoucherEntry, VoucherEvidenceException

# 可用的依据类型（SourceDocument.type）
DOC_TYPES = {
    "invoice",
    "contract",
    "receipt",
    "bank_slip",
    "payroll",
    "depreciation",
    "tax_payment",
    "other",
}
DOC_TYPE_LABELS = {
    "invoice": "发票",
    "contract": "合同",
    "receipt": "收据/回单",
    "bank_slip": "银行回单",
    "payroll": "工资表",
    "depreciation": "折旧/摊销表",
    "tax_payment": "完税凭证",
    "other": "其他依据",
}

# 依据标签 -> 可覆盖它的单据类型
_COVER = {
    "销售发票/合同": {"invoice", "contract"},
    "成本费用发票/内部凭证": {"invoice", "receipt", "contract", "other"},
    "银行回单/对账单": {"bank_slip", "receipt"},
    "完税凭证": {"tax_payment", "receipt"},
    "合同或发票": {"invoice", "contract"},
    "资产/折旧依据": {"depreciation", "invoice"},
    "工资表": {"payroll"},
    "业务依据": DOC_TYPES,
}

_REVENUE_CODES = {"6001", "6051", "6301", "6111"}
_EXPENSE_CODES = {"6401", "6403", "6601", "6602", "6603", "6711", "6801"}
_BANK_CODES = {"1001", "1002"}
_PAYROLL_CODES = {"2211", "2241"}
_ASSET_CODES = {"1601", "1602", "1701", "1702"}
_AR_AP_CODES = {"1122", "1123", "2202", "2203"}


def required_labels(voucher: Voucher) -> tuple[set[str], str | None]:
    """返回（必需依据标签，免依据原因）。"""
    if voucher.source_type in ("closing", "reverse"):
        return set(), "系统结转/红冲凭证，无需外部依据"

    codes = {e.account.code for e in voucher.entries}
    debit_codes = {e.account.code for e in voucher.entries if e.direction == "debit"}
    credit_codes = {e.account.code for e in voucher.entries if e.direction == "credit"}

    has_bank = bool(codes & _BANK_CODES)
    has_revenue = bool(credit_codes & _REVENUE_CODES)
    has_expense = bool(debit_codes & _EXPENSE_CODES)
    has_payroll = bool(codes & _PAYROLL_CODES)
    has_asset = bool(codes & _ASSET_CODES)
    has_arap = bool(codes & _AR_AP_CODES)
    tax_payment = "2221" in debit_codes and has_bank
    payroll_accrual = has_payroll and not has_bank
    tax_accrual = "6801" in debit_codes and "2221" in credit_codes and not has_bank
    depreciation = "1602" in codes or "1702" in codes

    if depreciation:
        return set(), "系统按资产台账自动计提折旧/摊销"
    if payroll_accrual:
        return set(), "系统按工资表自动计提工资/社保"
    if tax_accrual:
        return set(), "系统按税法自动计提企业所得税"

    labels: set[str] = set()
    if has_revenue:
        labels.add("销售发票/合同")
    if has_expense:
        labels.add("成本费用发票/内部凭证")
    if tax_payment:
        labels.add("完税凭证")
    if has_asset and "1601" in debit_codes:
        labels.add("资产/折旧依据")
    if has_bank and not (has_revenue or has_expense or tax_payment or has_asset):
        labels.add("银行回单/对账单")
    if has_arap and not has_bank and not has_revenue and not has_expense:
        labels.add("合同或发票")
    if not labels:
        labels.add("业务依据")
    return labels, None


def document_dict(doc: SourceDocument) -> dict:
    return {
        "id": doc.id,
        "type": doc.type,
        "type_label": DOC_TYPE_LABELS.get(doc.type, doc.type),
        "filename": (doc.structured_data or {}).get("filename"),
        "file_url": doc.file_url,
        "invoice_no": doc.invoice_no,
        "amount": float(doc.amount) if doc.amount is not None else None,
        "tax_amount": float(doc.tax_amount) if doc.tax_amount is not None else None,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
    }


def evaluate(
    voucher: Voucher,
    documents: list[SourceDocument],
    exception: VoucherEvidenceException | None,
) -> dict:
    required, exempt_reason = required_labels(voucher)
    docs = [document_dict(d) for d in documents]
    base = {
        "voucher_id": voucher.id,
        "voucher_no": voucher.voucher_no,
        "required": sorted(required),
        "documents": docs,
        "exception": (
            {"reason": exception.reason, "created_at": exception.created_at.isoformat()}
            if exception
            else None
        ),
    }

    if exempt_reason:
        return {**base, "status": "exempt", "reason": exempt_reason, "missing": []}
    if exception:
        return {**base, "status": "exempt", "reason": exception.reason, "missing": []}

    covered = set()
    for label in required:
        allowed = _COVER.get(label, DOC_TYPES)
        if any(d.type in allowed for d in documents):
            covered.add(label)
    missing = sorted(required - covered)
    if not documents:
        status = "missing"
    elif missing:
        status = "partial"
    else:
        status = "complete"
    return {**base, "status": status, "reason": None, "missing": missing}


async def for_voucher(db: AsyncSession, tenant_id: str, voucher: Voucher) -> dict:
    docs = list(
        (
            await db.execute(
                select(SourceDocument)
                .where(
                    SourceDocument.tenant_id == tenant_id,
                    SourceDocument.voucher_id == voucher.id,
                )
                .order_by(SourceDocument.created_at)
            )
        ).scalars()
    )
    exception = (
        await db.execute(
            select(VoucherEvidenceException).where(
                VoucherEvidenceException.voucher_id == voucher.id
            )
        )
    ).scalar_one_or_none()
    return evaluate(voucher, docs, exception)


async def completeness(db: AsyncSession, tenant_id: str, period: str) -> dict:
    stmt = (
        select(Voucher)
        .where(Voucher.tenant_id == tenant_id, Voucher.period == period)
        .options(selectinload(Voucher.entries).selectinload(VoucherEntry.account))
        .order_by(Voucher.voucher_date, Voucher.voucher_no)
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

    items = []
    counts = {"complete": 0, "partial": 0, "missing": 0, "exempt": 0}
    for v in vouchers:
        info = evaluate(v, docs_by_voucher.get(v.id, []), exceptions.get(v.id))
        counts[info["status"]] = counts.get(info["status"], 0) + 1
        amount = sum(
            (e.amount for e in v.entries if e.direction == "debit"), Decimal("0")
        )
        items.append(
            {
                **info,
                "voucher_date": v.voucher_date.isoformat(),
                "summary": v.summary,
                "amount": float(amount),
            }
        )

    unresolved = [i for i in items if i["status"] in ("missing", "partial")]
    return {
        "period": period,
        "total": len(items),
        "counts": counts,
        "unresolved_count": len(unresolved),
        "unresolved": unresolved,
        "items": items,
    }


async def missing_invoice_report(db: AsyncSession, tenant_id: str, period: str) -> dict:
    """缺票/无票支出报表：费用类凭证中没有发票依据的部分。"""
    data = await completeness(db, tenant_id, period)
    items = []
    amount_total = Decimal("0")
    no_evidence_total = Decimal("0")
    for item in data["items"]:
        if item["status"] == "exempt":
            continue
        if "成本费用发票/内部凭证" not in item.get("required", []):
            continue
        if any(doc["type"] == "invoice" for doc in item.get("documents", [])):
            continue
        amount = Decimal(str(item.get("amount") or 0))
        amount_total += amount
        kind = "no_evidence" if not item.get("documents") else "non_invoice"
        if kind == "no_evidence":
            no_evidence_total += amount
        items.append(
            {
                **item,
                "kind": kind,
                "kind_label": "无任何依据" if kind == "no_evidence" else "有依据但无发票",
            }
        )
    return {
        "period": period,
        "count": len(items),
        "amount_total": float(amount_total),
        "no_evidence_count": sum(1 for i in items if i["kind"] == "no_evidence"),
        "no_evidence_amount": float(no_evidence_total),
        "items": items,
    }
