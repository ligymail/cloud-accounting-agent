"""业务 API：工资、资产、往来款、税务、会计期间。"""
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import (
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
)
from ..schemas import (
    CounterpartyIn,
    EmployeeIn,
    FixedAssetIn,
    ReceivableItemIn,
)
from ..services import tax_service
from ..services.report_service import get_dashboard
from ..services.voucher_service import calc_depreciation
from .deps import get_current_tenant, verify_tenant

router = APIRouter(tags=["business"])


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
    tax = tax_service.calc_iit(taxable)
    net = gross - social_personal - provident_personal - tax

    return {
        "gross_salary": float(gross),
        "taxable": float(taxable if taxable > 0 else 0),
        "tax": float(tax),
        "net_salary": float(net),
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
            "status": a.status,
        }
        for a in assets
    ]


# ---------- 月末计提 ----------
@router.post("/tenants/{tenant_id}/accruals")
async def run_accruals(
    tenant_id: str, period: str, _: str = Depends(verify_tenant), db: AsyncSession = Depends(get_db)
):
    """月末自动计提：固定资产折旧 + 无形资产摊销。"""
    stmt = select(FixedAsset).where(
        FixedAsset.tenant_id == tenant_id, FixedAsset.status == "active"
    )
    assets = list((await db.execute(stmt)).scalars().all())
    results = []
    for a in assets:
        acc = Accrual(
            tenant_id=tenant_id,
            period=period,
            type="depreciation" if a.category == "fixed" else "amortization",
            amount=a.monthly_depreciation,
            source_id=a.id,
        )
        db.add(acc)
        results.append({"type": acc.type, "amount": float(acc.amount)})
    await db.commit()
    return {"period": period, "accruals": results}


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
    _: str = Depends(verify_tenant),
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
    if not p:
        p = AccountingPeriod(tenant_id=tenant_id, period=period, status="open")
        db.add(p)
        await db.flush()
    p.status = "closed"
    p.closed_at = datetime.now(timezone.utc)
    await db.commit()
    return {"period": period, "status": p.status}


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

    dash = await get_dashboard(db, tenant_id, period)
    revenue = dash["revenue"]
    net_profit = dash["net_profit"]

    vat = tax_service.calc_vat(tenant.tax_type, revenue)
    surcharge = tax_service.calc_surcharge(vat, tenant.tax_type)
    cit = tax_service.calc_cit(net_profit)

    return {
        "period": period,
        "tax_type": tenant.tax_type,
        "revenue": float(revenue),
        "net_profit": float(net_profit),
        "taxes": {
            "vat": float(vat),
            "surcharge": float(surcharge),
            "cit": float(cit),
            "total": float(vat + surcharge + cit),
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
