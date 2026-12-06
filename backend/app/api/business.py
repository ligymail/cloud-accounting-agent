"""业务 API：工资、资产、往来款、税务、会计期间。"""
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..database import get_db
from ..models import (
    Account,
    AccountingPeriod,
    Accrual,
    Counterparty,
    Employee,
    FixedAsset,
    Payroll,
    ReceivableItem,
    TaxDeclaration,
    TaxRisk,
    Tenant,
    Voucher,
    VoucherEntry,
)
from ..schemas import (
    CounterpartyIn,
    EmployeeIn,
    FixedAssetIn,
    ReceivableItemIn,
)
from ..services import tax_service
from ..services import audit_service, evidence_service
from ..services.report_service import get_dashboard
from ..services.voucher_service import calc_depreciation
from .deps import get_current_tenant, require_roles, verify_tenant

router = APIRouter(tags=["business"])


def _next_voucher_no(existing: set[str], period: str) -> str:
    base = f"记-{period.replace('-', '')}-"
    seq = 1
    while f"{base}{seq:03d}" in existing:
        seq += 1
    return f"{base}{seq:03d}"


# ---------- 员工 ----------
@router.post("/tenants/{tenant_id}/employees", status_code=201)
async def create_employee(
    tenant_id: str,
    payload: EmployeeIn,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    emp = Employee(tenant_id=tenant_id, **payload.model_dump(exclude={"tenant_id"}))
    db.add(emp)
    await db.commit()
    await db.refresh(emp)
    return {"id": emp.id, "name": emp.name}


@router.get("/tenants/{tenant_id}/employees")
async def list_employees(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    stmt = select(Employee).where(Employee.tenant_id == tenant_id)
    emps = list((await db.execute(stmt)).scalars().all())
    return [
        {
            "id": e.id,
            "name": e.name,
            "position": e.position,
            "salary_base": float(e.salary_base) if e.salary_base else None,
            "social_personal": float(e.social_personal or 0),
            "social_company": float(e.social_company or 0),
            "special_monthly": float(e.special_monthly or 0),
            "cume_taxable": float(e.cume_taxable or 0),
            "cume_tax_paid": float(e.cume_tax_paid or 0),
            "status": e.status,
        }
        for e in emps
    ]


# ---------- 工资计算 ----------
@router.post("/tenants/{tenant_id}/payrolls/calc")
async def calc_payroll(
    tenant_id: str,
    payload: dict,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """计算个税与实发工资（累计预扣简化）。"""
    gross = Decimal(str(payload.get("gross_salary", 0)))
    social_personal = Decimal(str(payload.get("social_personal", 0)))
    provident_personal = Decimal(str(payload.get("provident_personal", 0)))
    special_deduct = Decimal(str(payload.get("special_deduct", 0)))

    taxable = gross - Decimal("5000") - social_personal - provident_personal - special_deduct
    taxable = max(taxable, Decimal("0"))
    prior_taxable = Decimal(str(payload.get("prior_cumulative_taxable", 0)))
    prior_tax = Decimal(str(payload.get("prior_tax_paid", 0)))
    cumulative_taxable = prior_taxable + taxable
    cumulative_tax = tax_service.calc_iit(cumulative_taxable)
    tax = max(cumulative_tax - prior_tax, Decimal("0"))
    net = gross - social_personal - provident_personal - tax

    return {
        "gross_salary": float(gross),
        "taxable": float(taxable),
        "cumulative_taxable": float(cumulative_taxable),
        "tax": float(tax),
        "cumulative_tax": float(cumulative_tax),
        "net_salary": float(net),
    }


@router.post("/tenants/{tenant_id}/payrolls/run")
async def run_payroll(
    tenant_id: str,
    payload: dict,
    _=Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """生成本月工资：累计预扣算税、更新员工累计数并生成计提/发放/社保凭证。"""
    period = (payload.get("period") or "").strip()
    if not period:
        raise HTTPException(400, "缺少 period")
    p = (
        await db.execute(
            select(AccountingPeriod).where(
                AccountingPeriod.tenant_id == tenant_id,
                AccountingPeriod.period == period,
            )
        )
    ).scalar_one_or_none()
    if p and p.status == "closed":
        raise HTTPException(400, f"{period} 已结账，不能生成工资")

    existing = (
        await db.execute(
            select(Payroll).where(Payroll.tenant_id == tenant_id, Payroll.period == period)
        )
    ).scalars().first()
    if existing:
        raise HTTPException(400, f"{period} 工资已生成，请勿重复操作")

    employees = list(
        (
            await db.execute(
                select(Employee).where(
                    Employee.tenant_id == tenant_id,
                    Employee.status == "active",
                    Employee.salary_base.is_not(None),
                )
            )
        ).scalars()
    )
    if not employees:
        raise HTTPException(400, "暂无在职员工或未设置月薪")

    rows = []
    total_gross = Decimal("0")
    total_net = Decimal("0")
    total_personal = Decimal("0")
    total_company = Decimal("0")
    total_tax = Decimal("0")
    for emp in employees:
        gross = Decimal(str(emp.salary_base or 0)).quantize(Decimal("0.01"))
        social_personal = Decimal(str(emp.social_personal or 0)).quantize(Decimal("0.01"))
        social_company = Decimal(str(emp.social_company or 0)).quantize(Decimal("0.01"))
        special = Decimal(str(emp.special_monthly or 0)).quantize(Decimal("0.01"))
        taxable = max(gross - Decimal("5000") - social_personal - special, Decimal("0"))
        prior_taxable = Decimal(str(emp.cume_taxable or 0))
        prior_tax = Decimal(str(emp.cume_tax_paid or 0))
        cumulative_taxable = prior_taxable + taxable
        cumulative_tax = tax_service.calc_iit(cumulative_taxable)
        tax = max(cumulative_tax - prior_tax, Decimal("0")).quantize(Decimal("0.01"))
        net = (gross - social_personal - tax).quantize(Decimal("0.01"))

        db.add(
            Payroll(
                tenant_id=tenant_id,
                employee_id=emp.id,
                period=period,
                gross_salary=gross,
                social_ins_company=social_company,
                social_ins_personal=social_personal,
                provident_company=Decimal("0"),
                provident_personal=Decimal("0"),
                cumulative_income=cumulative_taxable,
                cumulative_deduct=taxable,
                tax=tax,
                net_salary=net,
                status="paid",
            )
        )
        emp.cume_taxable = cumulative_taxable
        emp.cume_tax_paid = cumulative_tax

        total_gross += gross
        total_net += net
        total_personal += social_personal
        total_company += social_company
        total_tax += tax
        rows.append(
            {
                "employee": emp.name,
                "gross": float(gross),
                "social_personal": float(social_personal),
                "social_company": float(social_company),
                "tax": float(tax),
                "net": float(net),
                "cumulative_taxable": float(cumulative_taxable),
            }
        )

    await db.flush()
    existing_nos = set(
        (
            await db.execute(
                select(Voucher.voucher_no).where(
                    Voucher.tenant_id == tenant_id, Voucher.period == period
                )
            )
        ).scalars()
    )
    vdate = datetime.strptime(f"{period}-25", "%Y-%m-%d").date()

    async def post(summary: str, entries: list[tuple[str, str, Decimal, str]]) -> str:
        nonlocal existing_nos
        codes = sorted({code for code, _, _, _ in entries})
        accounts = {
            acc.code: acc
            for acc in (
                await db.execute(
                    select(Account).where(
                        Account.tenant_id == tenant_id, Account.code.in_(codes)
                    )
                )
            ).scalars()
        }
        missing = [code for code in codes if code not in accounts]
        if missing:
            raise HTTPException(400, f"科目未初始化：{','.join(missing)}")
        vno = _next_voucher_no(existing_nos, period)
        existing_nos.add(vno)
        voucher = Voucher(
            tenant_id=tenant_id,
            voucher_no=vno,
            period=period,
            voucher_date=vdate,
            summary=summary,
            source_type="payroll",
            status="confirmed",
        )
        db.add(voucher)
        await db.flush()
        for i, (code, direction, amount, line_summary) in enumerate(entries, 1):
            db.add(
                VoucherEntry(
                    voucher_id=voucher.id,
                    account_id=accounts[code].id,
                    direction=direction,
                    amount=amount,
                    summary=line_summary,
                    line_no=i,
                )
            )
        return vno

    vouchers = []
    vouchers.append(
        await post(
            f"计提工资（{period}）",
            [("6602", "debit", total_gross, "计提工资"), ("2211", "credit", total_gross, "应付职工薪酬")],
        )
    )
    if total_company > 0:
        vouchers.append(
            await post(
                f"计提单位社保（{period}）",
                [
                    ("6602", "debit", total_company, "单位社会保险费"),
                    ("2211", "credit", total_company, "应付职工薪酬—社保（单位）"),
                ],
            )
        )
    pay_entries: list[tuple[str, str, Decimal, str]] = [
        ("2211", "debit", total_gross, "发放工资")
    ]
    if total_net > 0:
        pay_entries.append(("1002", "credit", total_net, "银行存款"))
    if total_personal > 0:
        pay_entries.append(("2241", "credit", total_personal, "代扣个人社保"))
    if total_tax > 0:
        pay_entries.append(("2221", "credit", total_tax, "代扣个人所得税"))
    vouchers.append(await post(f"发放工资（{period}）", pay_entries))
    if total_company + total_personal > 0:
        social_entries: list[tuple[str, str, Decimal, str]] = []
        if total_company > 0:
            social_entries.append(("2211", "debit", total_company, "缴纳单位社保"))
        if total_personal > 0:
            social_entries.append(("2241", "debit", total_personal, "缴纳个人社保"))
        social_entries.append(("1002", "credit", total_company + total_personal, "银行存款"))
        vouchers.append(await post(f"缴纳社保（{period}）", social_entries))

    await audit_service.log(
        db,
        tenant_id,
        "create",
        "payroll",
        period,
        detail=f"生成工资凭证 {','.join(vouchers)}，实发 {float(total_net):,.2f}",
    )
    await db.commit()
    return {
        "period": period,
        "rows": rows,
        "vouchers": vouchers,
        "totals": {
            "gross": float(total_gross),
            "social_personal": float(total_personal),
            "social_company": float(total_company),
            "tax": float(total_tax),
            "net": float(total_net),
        },
    }


# ---------- 固定资产 ----------
@router.post("/tenants/{tenant_id}/assets", status_code=201)
async def create_asset(
    tenant_id: str,
    payload: FixedAssetIn,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    monthly = calc_depreciation(
        payload.original_value, payload.residual_rate, payload.useful_life_months
    )
    asset = FixedAsset(
        tenant_id=tenant_id,
        **payload.model_dump(exclude={"tenant_id"}),
        monthly_depreciation=monthly,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return {"id": asset.id, "name": asset.name, "monthly_depreciation": float(monthly)}


@router.get("/tenants/{tenant_id}/assets")
async def list_assets(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    stmt = select(FixedAsset).where(FixedAsset.tenant_id == tenant_id)
    assets = list((await db.execute(stmt)).scalars().all())
    return [
        {
            "id": a.id,
            "name": a.name,
            "category": a.category,
            "original_value": float(a.original_value),
            "monthly_depreciation": float(a.monthly_depreciation),
            "accumulated_depreciation": float(a.accumulated_depreciation),
            "one_time_deduction": bool(a.one_time_deduction),
            "status": a.status,
        }
        for a in assets
    ]


# ---------- 月末计提 ----------
async def _get_or_create_account(
    db: AsyncSession, tenant_id: str, code: str, name: str, category: str, direction: str
) -> Account:
    acc = (
        await db.execute(
            select(Account).where(Account.tenant_id == tenant_id, Account.code == code)
        )
    ).scalar_one_or_none()
    if acc:
        return acc
    acc = Account(
        tenant_id=tenant_id,
        code=code,
        name=name,
        category=category,
        direction=direction,
        is_system=True,
    )
    db.add(acc)
    await db.flush()
    return acc


@router.post("/tenants/{tenant_id}/accruals")
async def run_accruals(
    tenant_id: str,
    period: str,
    _=Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """月末自动计提：固定资产折旧 + 无形资产摊销，并生成记账凭证（同期间防重复）。"""
    p = (
        await db.execute(
            select(AccountingPeriod).where(
                AccountingPeriod.tenant_id == tenant_id,
                AccountingPeriod.period == period,
            )
        )
    ).scalar_one_or_none()
    if p and p.status == "closed":
        raise HTTPException(400, f"{period} 已结账，不能计提")

    assets = list(
        (
            await db.execute(
                select(FixedAsset).where(
                    FixedAsset.tenant_id == tenant_id, FixedAsset.status == "active"
                )
            )
        ).scalars()
    )

    posted_sources = set(
        (
            await db.execute(
                select(Accrual.source_id).where(
                    Accrual.tenant_id == tenant_id,
                    Accrual.period == period,
                    Accrual.type.in_(["depreciation", "amortization"]),
                )
            )
        ).scalars()
    )

    expense_acc = await _get_or_create_account(
        db, tenant_id, "6602", "管理费用", "pnl", "debit"
    )
    dep_acc = await _get_or_create_account(
        db, tenant_id, "1602", "累计折旧", "asset", "credit"
    )
    amort_acc = await _get_or_create_account(
        db, tenant_id, "1702", "累计摊销", "asset", "credit"
    )

    results = []
    credit_lines: list[tuple[Account, Decimal, str]] = []
    total = Decimal("0")
    for a in assets:
        if a.id in posted_sources:
            continue
        depreciable = Decimal(str(a.original_value)) * (
            Decimal("1") - Decimal(str(a.residual_rate or 0))
        )
        remaining = depreciable - Decimal(str(a.accumulated_depreciation or 0))
        if remaining <= 0:
            a.status = "fully"
            continue
        amount = min(Decimal(str(a.monthly_depreciation)), remaining).quantize(Decimal("0.01"))
        if amount <= 0:
            continue

        acc = Accrual(
            tenant_id=tenant_id,
            period=period,
            type="depreciation" if a.category == "fixed" else "amortization",
            amount=amount,
            source_id=a.id,
        )
        db.add(acc)
        a.accumulated_depreciation = (
            Decimal(str(a.accumulated_depreciation or 0)) + amount
        ).quantize(Decimal("0.01"))
        if a.accumulated_depreciation >= depreciable:
            a.status = "fully"
        credit_lines.append(
            (
                dep_acc if a.category == "fixed" else amort_acc,
                amount,
                f"计提{'折旧' if a.category == 'fixed' else '摊销'}：{a.name}",
            )
        )
        total += amount
        results.append(
            {"name": a.name, "type": acc.type, "amount": float(amount)}
        )

    voucher_info = None
    if total > 0 and credit_lines:
        existing_nos = set(
            (
                await db.execute(
                    select(Voucher.voucher_no).where(
                        Voucher.tenant_id == tenant_id, Voucher.period == period
                    )
                )
            ).scalars()
        )
        vno = _next_voucher_no(existing_nos, period)
        voucher = Voucher(
            tenant_id=tenant_id,
            voucher_no=vno,
            period=period,
            voucher_date=datetime.strptime(f"{period}-01", "%Y-%m-%d").date(),
            summary="计提固定资产折旧及无形资产摊销",
            source_type="accrual",
            status="confirmed",
        )
        db.add(voucher)
        await db.flush()

        entries: list[tuple[Account, str, Decimal, str]] = [
            (expense_acc, "debit", total, "计提折旧摊销")
        ]
        for acc, amount, summary in credit_lines:
            entries.append((acc, "credit", amount, summary))
        for i, (acc, direction, amount, summary) in enumerate(entries, 1):
            db.add(
                VoucherEntry(
                    voucher_id=voucher.id,
                    account_id=acc.id,
                    direction=direction,
                    amount=amount,
                    summary=summary,
                    line_no=i,
                )
            )
        await db.flush()
        # 回填本次计提记录的凭证号，便于追溯
        for acc_row in (
            await db.execute(
                select(Accrual).where(
                    Accrual.tenant_id == tenant_id,
                    Accrual.period == period,
                    Accrual.voucher_id.is_(None),
                )
            )
        ).scalars():
            acc_row.voucher_id = voucher.id
        voucher_info = {"id": voucher.id, "voucher_no": vno, "total": float(total)}
        await audit_service.log(
            db,
            tenant_id,
            "create",
            "accrual",
            voucher.id,
            detail=f"{vno} 计提折旧摊销 {float(total):,.2f}",
        )

    await db.commit()
    return {"period": period, "accruals": results, "voucher": voucher_info}


# ---------- 往来款 ----------
@router.post("/tenants/{tenant_id}/counterparties", status_code=201)
async def create_counterparty(
    tenant_id: str,
    payload: CounterpartyIn,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    cp = Counterparty(tenant_id=tenant_id, **payload.model_dump(exclude={"tenant_id"}))
    db.add(cp)
    await db.commit()
    await db.refresh(cp)
    return {"id": cp.id, "name": cp.name}


@router.post("/tenants/{tenant_id}/receivables", status_code=201)
async def create_receivable(
    tenant_id: str,
    payload: ReceivableItemIn,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    balance = payload.balance if payload.balance is not None else payload.amount
    item = ReceivableItem(
        tenant_id=tenant_id,
        counterparty_id=payload.counterparty_id,
        direction=payload.direction,
        amount=payload.amount,
        balance=balance,
        due_date=payload.due_date,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return {"id": item.id, "balance": float(item.balance)}


@router.get("/tenants/{tenant_id}/receivables")
async def list_receivables(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(ReceivableItem, Counterparty.name)
        .join(Counterparty, ReceivableItem.counterparty_id == Counterparty.id)
        .where(ReceivableItem.tenant_id == tenant_id)
        .order_by(ReceivableItem.due_date)
    )
    rows = list((await db.execute(stmt)).all())
    return [
        {
            "id": item.id,
            "counterparty": name,
            "direction": item.direction,
            "balance": float(item.balance),
            "due_date": item.due_date.isoformat(),
            "status": item.status,
        }
        for item, name in rows
    ]


@router.post("/tenants/{tenant_id}/receivables/{item_id}/settle")
async def settle_receivable(
    tenant_id: str,
    item_id: str,
    payload: dict,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """往来款核销：按金额冲减余额，余额为 0 时标记已结清。"""
    item = await db.get(ReceivableItem, item_id)
    if not item or item.tenant_id != tenant_id:
        raise HTTPException(404, "往来款不存在")
    amount = Decimal(str(payload.get("amount") or 0)).quantize(Decimal("0.01"))
    if amount <= 0:
        amount = Decimal(str(item.balance))
    if amount > Decimal(str(item.balance)):
        raise HTTPException(400, "核销金额不能大于未结余额")
    item.balance = (Decimal(str(item.balance)) - amount).quantize(Decimal("0.01"))
    item.status = "settled" if item.balance == 0 else "open"
    await audit_service.log(
        db,
        tenant_id,
        "update",
        "receivable",
        item_id,
        detail=f"核销 {amount:,.2f}，剩余 {float(item.balance):,.2f}",
    )
    await db.commit()
    return {"id": item.id, "balance": float(item.balance), "status": item.status}


# ---------- 会计期间 / 结账 ----------
@router.get("/tenants/{tenant_id}/periods")
async def list_periods(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(AccountingPeriod)
        .where(AccountingPeriod.tenant_id == tenant_id)
        .order_by(AccountingPeriod.period)
    )
    periods = list((await db.execute(stmt)).scalars().all())
    return [
        {
            "period": p.period,
            "status": p.status,
            "closed_at": p.closed_at.isoformat() if p.closed_at else None,
        }
        for p in periods
    ]


@router.post("/tenants/{tenant_id}/periods/close")
async def close_period(
    tenant_id: str,
    payload: dict,
    _=Depends(require_roles("owner", "accountant")),
    db: AsyncSession = Depends(get_db),
):
    """月末结账：将指定会计期间置为 closed。"""
    period = payload.get("period")
    if not period:
        raise HTTPException(400, "缺少会计期间 period")
    stmt = select(AccountingPeriod).where(
        AccountingPeriod.tenant_id == tenant_id, AccountingPeriod.period == period
    )
    p = (await db.execute(stmt)).scalar_one_or_none()
    if p and p.status == "closed":
        raise HTTPException(400, f"{period} 已结账，不能重复结账")
    if not p:
        p = AccountingPeriod(tenant_id=tenant_id, period=period, status="open")
        db.add(p)
        await db.flush()

    if settings.require_evidence_on_close:
        comp = await evidence_service.completeness(db, tenant_id, period)
        if comp["unresolved_count"]:
            names = "、".join(
                item["voucher_no"] for item in comp["unresolved"][:5]
            )
            more = "等" if comp["unresolved_count"] > 5 else ""
            raise HTTPException(
                400,
                f"本期还有 {comp['unresolved_count']} 张凭证缺少记账依据"
                f"（{names}{more}），请补传发票/回单等依据，或登记暂缺原因后再结账",
            )

    # 自动生成损益结转凭证
    accounts = {
        a.code: a
        for a in (
            await db.execute(select(Account).where(Account.tenant_id == tenant_id))
        ).scalars()
    }
    rows = (
        await db.execute(
            select(VoucherEntry, Account.code)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(Voucher.tenant_id == tenant_id, Voucher.period == period)
        )
    ).all()
    nets: dict[str, Decimal] = {}
    for entry, code in rows:
        nets[code] = nets.get(code, Decimal("0")) + (
            entry.amount if entry.direction == "debit" else -entry.amount
        )
    revenue_codes = ["6001", "6051", "6301", "6111"]
    expense_codes = ["6401", "6403", "6601", "6602", "6603", "6711", "6801"]
    lines: list[tuple[str, str, Decimal, str]] = []
    revenue_total = Decimal("0")
    for code in revenue_codes:
        net = nets.get(code, Decimal("0"))
        if net < 0 and code in accounts:
            lines.append((code, "debit", -net, "结转收入"))
            revenue_total += -net
    expense_total = Decimal("0")
    for code in expense_codes:
        net = nets.get(code, Decimal("0"))
        if net > 0 and code in accounts:
            lines.append((code, "credit", net, "结转费用"))
            expense_total += net
    if revenue_total > 0 and "4103" in accounts:
        lines.append(("4103", "credit", revenue_total, "结转本年利润"))
    if expense_total > 0 and "4103" in accounts:
        lines.append(("4103", "debit", expense_total, "结转本年利润"))

    if lines:
        existing_nos = set(
            (
                await db.execute(
                    select(Voucher.voucher_no).where(
                        Voucher.tenant_id == tenant_id, Voucher.period == period
                    )
                )
            ).scalars()
        )
        vno = _next_voucher_no(existing_nos, period)
        voucher = Voucher(
            tenant_id=tenant_id,
            voucher_no=vno,
            period=period,
            voucher_date=datetime.strptime(f"{period}-01", "%Y-%m-%d").date(),
            summary="月末结转损益",
            source_type="closing",
            status="confirmed",
        )
        db.add(voucher)
        await db.flush()
        for i, (code, direction, amount, summary) in enumerate(lines, 1):
            db.add(
                VoucherEntry(
                    voucher_id=voucher.id,
                    account_id=accounts[code].id,
                    direction=direction,
                    amount=amount,
                    summary=summary,
                    line_no=i,
                )
            )

    p.status = "closed"
    p.closed_at = datetime.now(timezone.utc)
    await db.commit()
    return {"period": period, "status": p.status, "closing_entries": len(lines)}


@router.post("/tenants/{tenant_id}/periods/reopen")
async def reopen_period(
    tenant_id: str,
    payload: dict,
    _=Depends(require_roles("owner")),
    db: AsyncSession = Depends(get_db),
):
    """反结账：删除本期间结转凭证并恢复为未结账，要求后续期间均已反结账。"""
    period = payload.get("period")
    if not period:
        raise HTTPException(400, "缺少会计期间 period")
    p = (
        await db.execute(
            select(AccountingPeriod).where(
                AccountingPeriod.tenant_id == tenant_id,
                AccountingPeriod.period == period,
            )
        )
    ).scalar_one_or_none()
    if not p or p.status != "closed":
        raise HTTPException(400, f"{period} 未结账，无需反结账")
    later_closed = (
        await db.execute(
            select(AccountingPeriod.period).where(
                AccountingPeriod.tenant_id == tenant_id,
                AccountingPeriod.period > period,
                AccountingPeriod.status == "closed",
            )
        )
    ).scalars().first()
    if later_closed:
        raise HTTPException(400, f"请先反结账后续期间 {later_closed}")

    closing_vouchers = list(
        (
            await db.execute(
                select(Voucher).where(
                    Voucher.tenant_id == tenant_id,
                    Voucher.period == period,
                    Voucher.source_type == "closing",
                )
            )
        ).scalars()
    )
    removed = []
    for v in closing_vouchers:
        await db.execute(delete(VoucherEntry).where(VoucherEntry.voucher_id == v.id))
        removed.append(v.voucher_no)
        await db.delete(v)
    p.status = "open"
    p.closed_at = None
    await audit_service.log(
        db,
        tenant_id,
        "update",
        "period",
        period,
        detail=f"反结账，删除结转凭证 {','.join(removed) or '无'}",
    )
    await db.commit()
    return {"period": period, "status": p.status, "removed_vouchers": removed}


# ---------- 税务 ----------
@router.post("/tax/calc")
async def calc_tax(
    payload: dict,
    token_tid: str = Depends(get_current_tenant),
    db: AsyncSession = Depends(get_db),
):
    """算税：增值税 + 附加税 + 企业所得税。"""
    tenant_id = token_tid
    period = payload.get("period")
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise HTTPException(404, "租户不存在")

    year, month = int(period[:4]), int(period[5:7])
    start = ((month - 1) // 3) * 3 + 1
    quarter_periods = [f"{year}-{m:02d}" for m in range(start, start + 3)]
    quarter_start, quarter_end = quarter_periods[0], quarter_periods[-1]

    from ..services.statement_service import income_statement

    inc = await income_statement(db, tenant_id, quarter_start, quarter_end)
    revenue = Decimal(str(inc["revenue"])).quantize(Decimal("0.01"))
    profit_before_tax = Decimal(str(inc["total_profit"])).quantize(Decimal("0.01"))

    vat = tax_service.calc_vat_quarter(tenant.tax_type, revenue)
    surcharge = tax_service.calc_surcharge(vat, tenant.tax_type)

    # 业务招待费：发生额 60% 与营业收入 5‰ 孰低可扣除，超出部分纳税调增
    ent_rows = (
        await db.execute(
            select(VoucherEntry.summary, VoucherEntry.amount)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(
                Voucher.tenant_id == tenant_id,
                Voucher.period.in_(quarter_periods),
                Voucher.source_type != "closing",
                Account.code == "6602",
                VoucherEntry.direction == "debit",
            )
        )
    ).all()
    entertainment = sum(
        (Decimal(str(amount)) for summary, amount in ent_rows if "招待" in (summary or "")),
        Decimal("0"),
    ).quantize(Decimal("0.01"))
    entertainment_limit = min(
        (entertainment * Decimal("0.6")).quantize(Decimal("0.01")),
        (revenue * Decimal("0.005")).quantize(Decimal("0.01")),
    )
    entertainment_addback = max(entertainment - entertainment_limit, Decimal("0"))

    # 固定资产一次性税前扣除：原值 − 年折旧额（税会差异调减）
    assets = list(
        (
            await db.execute(
                select(FixedAsset).where(
                    FixedAsset.tenant_id == tenant_id,
                    FixedAsset.one_time_deduction.is_(True),
                    FixedAsset.status != "disposed",
                )
            )
        ).scalars()
    )
    one_time_deduction = sum(
        (
            max(
                Decimal(str(a.original_value))
                - Decimal(str(a.monthly_depreciation or 0)) * Decimal("12"),
                Decimal("0"),
            )
            for a in assets
        ),
        Decimal("0"),
    ).quantize(Decimal("0.01"))

    # 印花税（技术/买卖合同）：收入 + 预收账款贷方发生额，万分之三；小规模减半
    pre_rows = (
        await db.execute(
            select(VoucherEntry.direction, VoucherEntry.amount)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(
                Voucher.tenant_id == tenant_id,
                Voucher.period.in_(quarter_periods),
                Voucher.source_type != "closing",
                Account.code == "2203",
            )
        )
    ).all()
    pre_received = sum(
        (
            Decimal(str(amount)) if direction == "credit" else -Decimal(str(amount))
            for direction, amount in pre_rows
        ),
        Decimal("0"),
    )
    stamp_base = (revenue + max(pre_received, Decimal("0"))).quantize(Decimal("0.01"))
    stamp_rate = Decimal("0.00015") if tenant.tax_type == "small" else Decimal("0.0003")
    stamp = (stamp_base * stamp_rate).quantize(Decimal("0.01"))

    taxable_profit = max(
        profit_before_tax + entertainment_addback - one_time_deduction, Decimal("0")
    ).quantize(Decimal("0.01"))
    cit = tax_service.calc_cit(taxable_profit)

    return {
        "period": period,
        "quarter": f"{year}Q{(month - 1) // 3 + 1}",
        "tax_type": tenant.tax_type,
        "revenue": float(revenue),
        "net_profit": float(Decimal(str(inc["net_profit"]))),
        "adjustments": {
            "profit_before_tax": float(profit_before_tax),
            "entertainment": float(entertainment),
            "entertainment_limit": float(entertainment_limit),
            "entertainment_addback": float(entertainment_addback),
            "one_time_deduction": float(one_time_deduction),
            "stamp_base": float(stamp_base),
            "taxable_profit": float(taxable_profit),
        },
        "taxes": {
            "vat": float(vat),
            "surcharge": float(surcharge),
            "stamp": float(stamp),
            "cit": float(cit),
            "total": float(vat + surcharge + stamp + cit),
        },
    }


@router.get("/tenants/{tenant_id}/tax/risks")
async def list_tax_risks(
    tenant_id: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(TaxRisk)
        .where(TaxRisk.tenant_id == tenant_id)
        .order_by(TaxRisk.created_at.desc())
    )
    risks = list((await db.execute(stmt)).scalars().all())
    return [
        {"id": r.id, "type": r.type, "level": r.level, "message": r.message, "status": r.status}
        for r in risks
    ]
