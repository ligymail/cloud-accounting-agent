"""第三阶段：往来单位辅助核算、银行流水对账、企业所得税汇算清缴、往来收付款。"""
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import (
    Account,
    AccountingPeriod,
    BankTransaction,
    Counterparty,
    ReceivableItem,
    Tenant,
    Voucher,
    VoucherEntry,
)
from ..services import audit_service
from ..services import tax_service
from .business import _get_or_create_account, _next_voucher_no
from .deps import require_roles, verify_tenant

router = APIRouter(tags=["phase3"])

# 需要按往来单位辅助核算的科目
AUX_CODES = {"1122", "1123", "2202", "2203"}
AUX_LABELS = {
    "1122": "应收账款",
    "1123": "预付账款",
    "2202": "应付账款",
    "2203": "预收账款",
}


def _counterparty_of(entry: VoucherEntry) -> str:
    value = (entry.aux or {}).get("counterparty")
    return (value or "").strip()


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
        raise HTTPException(400, f"{period} 已结账，不能记账")


async def _create_voucher(
    db: AsyncSession,
    tenant_id: str,
    period: str,
    voucher_date: date,
    summary: str,
    entries: list[dict],
    source_type: str = "manual",
    source_ref: dict | None = None,
) -> Voucher:
    """通用凭证写入：entries 每项含 account/direction/amount/summary/aux。"""
    await _ensure_period_open(db, tenant_id, period)
    existing = set(
        (
            await db.execute(
                select(Voucher.voucher_no).where(
                    Voucher.tenant_id == tenant_id, Voucher.period == period
                )
            )
        ).scalars()
    )
    voucher = Voucher(
        tenant_id=tenant_id,
        voucher_no=_next_voucher_no(existing, period),
        period=period,
        voucher_date=voucher_date,
        summary=summary,
        source_type=source_type,
        source_ref=source_ref,
        status="confirmed",
    )
    db.add(voucher)
    await db.flush()
    for i, e in enumerate(entries, 1):
        db.add(
            VoucherEntry(
                voucher_id=voucher.id,
                account_id=e["account"].id,
                direction=e["direction"],
                amount=e["amount"],
                summary=e.get("summary"),
                aux=e.get("aux"),
                line_no=i,
            )
        )
    await db.flush()
    return voucher


# ---------- 往来单位辅助核算 ----------
@router.get("/tenants/{tenant_id}/aux/summary")
async def aux_summary(
    tenant_id: str,
    period: str,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """按往来单位 + 辅助科目汇总：期初、本期借贷、期末余额。"""
    rows = (
        await db.execute(
            select(VoucherEntry, Voucher, Account)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(
                Voucher.tenant_id == tenant_id,
                Account.code.in_(AUX_CODES),
                Voucher.period <= period,
            )
            .order_by(Voucher.voucher_date, Voucher.voucher_no)
        )
    ).all()

    buckets: dict[tuple[str, str], dict] = {}
    for entry, voucher, account in rows:
        name = _counterparty_of(entry) or "未指定"
        key = (name, account.code)
        row = buckets.setdefault(
            key,
            {
                "counterparty": name,
                "account_code": account.code,
                "account_name": account.name,
                "direction": account.direction,
                "opening": Decimal("0"),
                "debit": Decimal("0"),
                "credit": Decimal("0"),
            },
        )
        amount = Decimal(str(entry.amount))
        is_debit = entry.direction == "debit"
        if voucher.period < period:
            row["opening"] += amount if is_debit else -amount
        elif is_debit:
            row["debit"] += amount
        else:
            row["credit"] += amount

    result = []
    for row in buckets.values():
        closing = row["opening"] + row["debit"] - row["credit"]
        if row["opening"] == 0 and row["debit"] == 0 and row["credit"] == 0:
            continue
        result.append(
            {
                "counterparty": row["counterparty"],
                "account_code": row["account_code"],
                "account_name": row["account_name"],
                "direction": row["direction"],
                "opening": float(row["opening"]),
                "debit": float(row["debit"]),
                "credit": float(row["credit"]),
                "closing": float(closing),
            }
        )
    result.sort(key=lambda r: (r["counterparty"], r["account_code"]))
    return {"period": period, "rows": result}


@router.get("/tenants/{tenant_id}/aux/ledger")
async def aux_ledger(
    tenant_id: str,
    account_code: str,
    counterparty: str,
    period: str,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """往来单位辅助明细账：指定科目 + 往来单位，按期间计算余额。"""
    account = (
        await db.execute(
            select(Account).where(
                Account.tenant_id == tenant_id, Account.code == account_code
            )
        )
    ).scalar_one_or_none()
    if not account:
        raise HTTPException(404, "科目不存在")

    rows = (
        await db.execute(
            select(VoucherEntry, Voucher)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .where(
                Voucher.tenant_id == tenant_id,
                VoucherEntry.account_id == account.id,
                Voucher.period <= period,
            )
            .order_by(Voucher.voucher_date, Voucher.voucher_no, VoucherEntry.line_no)
        )
    ).all()

    opening = Decimal("0")
    items = []
    for entry, voucher in rows:
        if (_counterparty_of(entry) or "未指定") != counterparty:
            continue
        amount = Decimal(str(entry.amount))
        is_debit = entry.direction == "debit"
        if voucher.period < period:
            opening += amount if is_debit else -amount
            continue
        items.append(
            {
                "date": voucher.voucher_date.isoformat(),
                "voucher_no": voucher.voucher_no,
                "summary": voucher.summary or entry.summary or "",
                "debit": float(amount) if is_debit else 0.0,
                "credit": float(amount) if not is_debit else 0.0,
            }
        )

    direction = account.direction or "debit"
    balance = opening if direction == "debit" else -opening
    for item in items:
        delta = Decimal(str(item["debit"])) - Decimal(str(item["credit"]))
        balance += delta if direction == "debit" else -delta
        item["balance"] = float(balance)

    return {
        "account": {
            "code": account.code,
            "name": account.name,
            "direction": direction,
        },
        "counterparty": counterparty,
        "period": period,
        "opening": float(opening),
        "rows": items,
        "closing": float(balance),
    }


@router.get("/tenants/{tenant_id}/aux/counterparties")
async def aux_counterparties(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    """辅助核算中出现过的往来单位 + 已登记的往来单位档案。"""
    names: set[str] = set()
    registered = list(
        (
            await db.execute(
                select(Counterparty.name).where(Counterparty.tenant_id == tenant_id)
            )
        ).scalars()
    )
    names.update(n for n in registered if n)
    rows = (
        await db.execute(
            select(VoucherEntry.aux)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(Voucher.tenant_id == tenant_id, Account.code.in_(AUX_CODES))
        )
    ).scalars()
    for aux in rows:
        name = ((aux or {}).get("counterparty") or "").strip()
        if name:
            names.add(name)
    return {"items": sorted(names)}


# ---------- 银行流水对账 ----------
@router.post("/tenants/{tenant_id}/bank/transactions", status_code=201)
async def create_bank_transaction(
    tenant_id: str,
    payload: dict,
    _=Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """手工录入一条银行流水（对账待处理）。"""
    direction = payload.get("direction")
    if direction not in ("income", "expense"):
        raise HTTPException(400, "direction 必须为 income 或 expense")
    try:
        amount = Decimal(str(payload.get("amount") or 0)).quantize(Decimal("0.01"))
    except Exception:
        raise HTTPException(400, "金额格式不正确")
    if amount <= 0:
        raise HTTPException(400, "金额必须大于 0")
    trans_date = payload.get("trans_date") or date.today().isoformat()
    txn = BankTransaction(
        tenant_id=tenant_id,
        trans_date=datetime.strptime(trans_date, "%Y-%m-%d").date(),
        direction=direction,
        amount=amount,
        counterparty=(payload.get("counterparty") or "").strip() or None,
        summary=(payload.get("summary") or "").strip() or None,
        category_hint=payload.get("category_hint"),
        status="pending",
    )
    db.add(txn)
    await db.commit()
    await db.refresh(txn)
    return {"id": txn.id, "status": txn.status}


@router.post("/tenants/{tenant_id}/bank/transactions/{txn_id}/post")
async def post_bank_transaction(
    tenant_id: str,
    txn_id: str,
    payload: dict,
    _=Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """将银行流水生成记账凭证：收入借银行存款，支出贷银行存款。"""
    txn = await db.get(BankTransaction, txn_id)
    if not txn or txn.tenant_id != tenant_id:
        raise HTTPException(404, "银行流水不存在")
    if txn.status == "posted":
        raise HTTPException(400, "该流水已生成凭证，请勿重复记账")

    account_code = (payload.get("account_code") or "").strip()
    if not account_code:
        account_code = "1122" if txn.direction == "income" else "6602"
    account = (
        await db.execute(
            select(Account).where(
                Account.tenant_id == tenant_id, Account.code == account_code
            )
        )
    ).scalar_one_or_none()
    if not account:
        raise HTTPException(400, f"科目 {account_code} 不存在")
    cash = await _get_or_create_account(db, tenant_id, "1002", "银行存款", "asset", "debit")

    counterparty = (payload.get("counterparty") or txn.counterparty or "").strip()
    aux = (
        {"counterparty": counterparty}
        if counterparty and account.code in AUX_CODES
        else None
    )
    amount = Decimal(str(txn.amount))
    summary = (
        (payload.get("summary") or txn.summary or "").strip()
        or (f"{counterparty} 银行流水" if counterparty else "银行流水入账")
    )
    other_summary = f"{account.name} {counterparty}".strip()

    if txn.direction == "income":
        entries = [
            {"account": cash, "direction": "debit", "amount": amount, "summary": "银行存款"},
            {
                "account": account,
                "direction": "credit",
                "amount": amount,
                "summary": other_summary,
                "aux": aux,
            },
        ]
    else:
        entries = [
            {
                "account": account,
                "direction": "debit",
                "amount": amount,
                "summary": other_summary,
                "aux": aux,
            },
            {"account": cash, "direction": "credit", "amount": amount, "summary": "银行存款"},
        ]

    period = txn.trans_date.strftime("%Y-%m")
    voucher = await _create_voucher(
        db,
        tenant_id,
        period,
        txn.trans_date,
        summary,
        entries,
        source_type="bank",
        source_ref={"bank_transaction_id": txn.id},
    )
    txn.status = "posted"
    txn.matched_voucher_id = voucher.id
    if counterparty:
        txn.counterparty = counterparty
    await audit_service.log(
        db,
        tenant_id,
        "create",
        "bank",
        txn.id,
        detail=f"银行流水入账 {voucher.voucher_no} {amount:,.2f}",
    )
    await db.commit()
    return {
        "id": txn.id,
        "status": txn.status,
        "voucher_id": voucher.id,
        "voucher_no": voucher.voucher_no,
    }


# ---------- 企业所得税年度汇算清缴 ----------
_CIT_ROW_LABELS = [
    ("revenue", "一、营业收入"),
    ("cost", "减：营业成本"),
    ("tax_surcharge", "减：税金及附加"),
    ("selling", "减：销售费用"),
    ("admin", "减：管理费用"),
    ("finance", "减：财务费用"),
    ("non_operating", "加：营业外收支净额"),
    ("profit", "三、利润总额"),
    ("adjust_add", "加：纳税调整增加额"),
    ("taxable", "四、应纳税所得额"),
    ("cit_due", "应纳所得税额"),
    ("prepaid", "减：已预缴所得税额"),
    ("payable", "应补（退）所得税额"),
]


@router.get("/tenants/{tenant_id}/cit-settlement")
async def cit_settlement(
    tenant_id: str,
    year: int,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """年度企业所得税（A 类简化）测算：收入、成本费用、纳税调整与应补退税额。"""
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(404, "租户不存在")

    periods = [f"{year}-{m:02d}" for m in range(1, 13)]
    rows = (
        await db.execute(
            select(VoucherEntry, Voucher, Account)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(
                Voucher.tenant_id == tenant_id,
                Voucher.period.in_(periods),
                Voucher.source_type != "closing",
            )
        )
    ).all()

    def _net(code: str, debit_positive: bool = True) -> Decimal:
        total = Decimal("0")
        for entry, _v, account in rows:
            if account.code != code:
                continue
            amount = Decimal(str(entry.amount))
            if entry.direction == "debit":
                total += amount if debit_positive else -amount
            else:
                total += -amount if debit_positive else amount
        return total.quantize(Decimal("0.01"))

    revenue = (-_net("6001") + -_net("6051")).quantize(Decimal("0.01"))
    cost = _net("6401")
    tax_surcharge = _net("6403")
    selling = _net("6601")
    admin = _net("6602")
    finance = _net("6603")
    non_operating = (_net("6301") + -_net("6711")).quantize(Decimal("0.01"))
    profit = (revenue - cost - tax_surcharge - selling - admin - finance + non_operating).quantize(
        Decimal("0.01")
    )

    # 业务招待费：发生额 60% 与营业收入 5‰ 孰低，超支部分纳税调增
    entertainment = Decimal("0")
    for entry, _v, account in rows:
        if account.code == "6602" and entry.direction == "debit" and "招待" in (
            entry.summary or ""
        ):
            entertainment += Decimal(str(entry.amount))
    entertainment = entertainment.quantize(Decimal("0.01"))
    entertainment_limit = min(
        (entertainment * Decimal("0.6")).quantize(Decimal("0.01")),
        (revenue * Decimal("0.005")).quantize(Decimal("0.01")),
    )
    adjust_add = max(entertainment - entertainment_limit, Decimal("0")).quantize(
        Decimal("0.01")
    )
    taxable = max(profit + adjust_add, Decimal("0")).quantize(Decimal("0.01"))
    cit_due = tax_service.calc_cit(taxable)
    prepaid = max(_net("6801"), Decimal("0"))
    payable = (cit_due - prepaid).quantize(Decimal("0.01"))

    values = {
        "revenue": revenue,
        "cost": cost,
        "tax_surcharge": tax_surcharge,
        "selling": selling,
        "admin": admin,
        "finance": finance,
        "non_operating": non_operating,
        "profit": profit,
        "adjust_add": adjust_add,
        "taxable": taxable,
        "cit_due": cit_due,
        "prepaid": prepaid,
        "payable": payable,
    }
    table = [
        {"key": key, "label": label, "value": float(values[key])}
        for key, label in _CIT_ROW_LABELS
    ]
    return {
        "year": year,
        "tax_type": tenant.tax_type,
        "rate": 0.05 if taxable <= Decimal("3000000") else 0.25,
        "rows": table,
        "adjustments": {
            "entertainment": float(entertainment),
            "entertainment_limit": float(entertainment_limit),
            "entertainment_addback": float(adjust_add),
        },
        "summary": {
            "profit": float(profit),
            "taxable": float(taxable),
            "cit_due": float(cit_due),
            "prepaid": float(prepaid),
            "payable": float(payable),
        },
    }


# ---------- 往来收付款单据流 ----------
async def _get_item(db: AsyncSession, tenant_id: str, item_id: str) -> ReceivableItem:
    item = await db.get(ReceivableItem, item_id)
    if not item or item.tenant_id != tenant_id:
        raise HTTPException(404, "往来款不存在")
    return item


async def _settle_with_voucher(
    db: AsyncSession,
    tenant_id: str,
    item_id: str,
    amount: Decimal,
    pay_account_code: str,
    partner_code: str,
    summary_prefix: str,
) -> dict:
    item = await _get_item(db, tenant_id, item_id)
    balance = Decimal(str(item.balance))
    if balance <= 0:
        raise HTTPException(400, "该往来款已结清")
    amount = amount.quantize(Decimal("0.01"))
    if amount <= 0:
        raise HTTPException(400, "金额必须大于 0")
    if amount > balance:
        raise HTTPException(400, "收付款金额不能大于未结余额")

    partner = await db.get(Counterparty, item.counterparty_id)
    name = partner.name if partner else "往来单位"
    pay_account = await _get_or_create_account(
        db, tenant_id, pay_account_code, "银行存款" if pay_account_code == "1002" else "库存现金", "asset", "debit"
    )
    aux_account = await _get_or_create_account(
        db,
        tenant_id,
        partner_code,
        AUX_LABELS.get(partner_code, "往来科目"),
        "asset" if partner_code.startswith("11") else "liability",
        "debit" if partner_code.startswith("11") else "credit",
    )
    aux = {"counterparty": name}
    voucher_date = date.today()
    period = voucher_date.strftime("%Y-%m")
    summary = f"{summary_prefix}{name}"
    if partner_code.startswith("11"):
        # 应收/预付：借 银行存款 / 贷 应收
        entries = [
            {"account": pay_account, "direction": "debit", "amount": amount, "summary": "银行存款"},
            {"account": aux_account, "direction": "credit", "amount": amount, "summary": f"{summary_prefix}{name}", "aux": aux},
        ]
    else:
        # 应付/预收：借 应付 / 贷 银行存款
        entries = [
            {"account": aux_account, "direction": "debit", "amount": amount, "summary": f"{summary_prefix}{name}", "aux": aux},
            {"account": pay_account, "direction": "credit", "amount": amount, "summary": "银行存款"},
        ]
    voucher = await _create_voucher(
        db,
        tenant_id,
        period,
        voucher_date,
        summary,
        entries,
        source_type="receivable",
        source_ref={"receivable_item_id": item.id},
    )
    item.balance = (balance - amount).quantize(Decimal("0.01"))
    item.status = "settled" if item.balance == 0 else "open"
    if item.voucher_id is None:
        item.voucher_id = voucher.id
    await audit_service.log(
        db,
        tenant_id,
        "update",
        "receivable",
        item.id,
        detail=f"{summary} {amount:,.2f} → 凭证 {voucher.voucher_no}",
    )
    await db.commit()
    return {
        "id": item.id,
        "voucher_id": voucher.id,
        "voucher_no": voucher.voucher_no,
        "balance": float(item.balance),
        "status": item.status,
    }


@router.post("/tenants/{tenant_id}/receivables/{item_id}/collect")
async def collect_receivable(
    tenant_id: str,
    item_id: str,
    payload: dict | None = None,
    _=Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """应收收款：生成收款凭证并冲减应收余额。"""
    item = await _get_item(db, tenant_id, item_id)
    if item.direction != "receivable":
        raise HTTPException(400, "该记录不是应收款")
    amount = Decimal(str((payload or {}).get("amount") or item.balance))
    return await _settle_with_voucher(
        db, tenant_id, item_id, amount, "1002", "1122", "收回应收款："
    )


@router.post("/tenants/{tenant_id}/receivables/{item_id}/pay")
async def pay_payable(
    tenant_id: str,
    item_id: str,
    payload: dict | None = None,
    _=Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """应付付款：生成付款凭证并冲减应付余额。"""
    item = await _get_item(db, tenant_id, item_id)
    if item.direction != "payable":
        raise HTTPException(400, "该记录不是应付款")
    amount = Decimal(str((payload or {}).get("amount") or item.balance))
    return await _settle_with_voucher(
        db, tenant_id, item_id, amount, "1002", "2202", "支付应付款："
    )
