"""报表与 dashboard API。"""
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..services.report_service import get_dashboard
from ..services.review_service import review_books
from ..services.statement_service import balance_sheet, cashflow, income_statement
from .deps import verify_tenant

router = APIRouter(tags=["report"])


def _default_period() -> str:
    return date.today().strftime("%Y-%m")


@router.get("/tenants/{tenant_id}/dashboard")
async def dashboard(
    tenant_id: str,
    _: str = Depends(verify_tenant),
    period: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    data = await get_dashboard(db, tenant_id, period or _default_period())
    return {k: float(v) if hasattr(v, "is_finite") else v for k, v in data.items()}


def _range(start: str | None, end: str | None, period: str | None) -> tuple[str, str]:
    if start and end:
        return start, end
    base = period or _default_period()
    return base, base


@router.get("/tenants/{tenant_id}/reports/income-statement")
async def income_statement_api(
    tenant_id: str,
    period: str | None = None,
    start: str | None = None,
    end: str | None = None,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """利润表（可跨月汇总，排除结转凭证）。"""
    s, e = _range(start, end, period)
    return await income_statement(db, tenant_id, s, e)


@router.get("/tenants/{tenant_id}/reports/balance-sheet")
async def balance_sheet_api(
    tenant_id: str,
    period: str | None = None,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """资产负债表（截至期间，含结转）。"""
    return await balance_sheet(db, tenant_id, period or _default_period())


@router.get("/tenants/{tenant_id}/reports/cashflow")
async def cashflow_api(
    tenant_id: str,
    period: str | None = None,
    start: str | None = None,
    end: str | None = None,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """现金流量表（经营/投资/筹资分类）。"""
    s, e = _range(start, end, period)
    return await cashflow(db, tenant_id, s, e)


@router.get("/tenants/{tenant_id}/review")
async def review_api(
    tenant_id: str,
    period: str | None = None,
    _: str = Depends(verify_tenant),
    db: AsyncSession = Depends(get_db),
):
    """会计复核：检查账目异常，用白话给出处理建议。"""
    return await review_books(db, tenant_id, period or _default_period())

