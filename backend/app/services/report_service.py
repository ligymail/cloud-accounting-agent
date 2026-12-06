"""报表聚合：dashboard、利润表等（从凭证分录实时汇总）。"""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models import Voucher, VoucherEntry, Account, TaxRisk


async def _period_entries(db: AsyncSession, tenant_id: str, period: str) -> list[VoucherEntry]:
    stmt = (
        select(VoucherEntry)
        .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
        .join(Account, VoucherEntry.account_id == Account.id)
        .where(
            Voucher.tenant_id == tenant_id,
            Voucher.period == period,
            Voucher.source_type != "closing",
        )
        .options(selectinload(VoucherEntry.account))
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


def _is_revenue(code: str) -> bool:
    return code.startswith("60")  # 6001 主营收入 / 6051 其他收入


def _is_cost_expense(code: str) -> bool:
    return code.startswith("64") or code.startswith("66") or code.startswith("68")


async def _quarter_revenue(db: AsyncSession, tenant_id: str, period: str) -> Decimal:
    """季度累计收入（不含税，6001/6051 贷方净额）。"""
    year, month = int(period[:4]), int(period[5:7])
    start = ((month - 1) // 3) * 3 + 1
    periods = [f"{year}-{m:02d}" for m in range(start, start + 3)]
    stmt = (
        select(VoucherEntry)
        .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
        .join(Account, VoucherEntry.account_id == Account.id)
        .where(
            Voucher.tenant_id == tenant_id,
            Voucher.period.in_(periods),
            Voucher.source_type != "closing",
            Account.code.in_(["6001", "6051"]),
        )
    )
    rows = list((await db.execute(stmt)).scalars().all())
    total = sum(
        (e.amount if e.direction == "credit" else -e.amount for e in rows),
        Decimal("0"),
    )
    return total.quantize(Decimal("0.01"))


async def get_dashboard(db: AsyncSession, tenant_id: str, period: str) -> dict:
    """聚合经营概况：收入/支出/净利润/现金流/待缴税。"""
    from .statement_service import cashflow as cashflow_report
    from .statement_service import income_statement

    inc = await income_statement(db, tenant_id, period, period)
    cf = await cashflow_report(db, tenant_id, period, period)
    revenue = Decimal(str(inc["revenue"]))
    expense = (
        Decimal(str(inc["cost"]))
        + Decimal(str(inc["tax_surcharge"]))
        + Decimal(str(inc["selling"]))
        + Decimal(str(inc["admin"]))
        + Decimal(str(inc["finance"]))
        + Decimal(str(inc["non_op_expense"]))
    )
    net_profit = Decimal(str(inc["net_profit"]))
    profit_before_tax = Decimal(str(inc["total_profit"]))
    cashflow = Decimal(str(cf["net_increase"]))

    # 待缴税：增值税按季度累计判断起征点，所得税以税前利润为基数
    from .tax_service import calc_cit, calc_surcharge, calc_vat_quarter

    quarter_revenue = await _quarter_revenue(db, tenant_id, period)
    vat = calc_vat_quarter("small", quarter_revenue)
    surcharge = calc_surcharge(vat, "small")
    cit = calc_cit(max(profit_before_tax, Decimal("0")))
    tax_payable = vat + surcharge + cit

    # 待确认凭证数 + 未处理风险数（用于首页提醒）
    pending = (
        await db.execute(
            select(Voucher.id).where(
                Voucher.tenant_id == tenant_id, Voucher.status.in_(("draft", "pending"))
            )
        )
    ).scalars().all()
    risks = (
        await db.execute(
            select(TaxRisk.id).where(
                TaxRisk.tenant_id == tenant_id, TaxRisk.status == "open"
            )
        )
    ).scalars().all()

    return {
        "period": period,
        "revenue": revenue,
        "expense": expense,
        "net_profit": net_profit,
        "cashflow": cashflow,
        "tax_payable": tax_payable,
        "pending_confirm": len(pending),
        "tax_risks": len(risks),
    }
