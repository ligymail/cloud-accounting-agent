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
        .where(Voucher.tenant_id == tenant_id, Voucher.period == period)
        .options(selectinload(VoucherEntry.account))
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


def _is_revenue(code: str) -> bool:
    return code.startswith("60")  # 6001 主营收入 / 6051 其他收入


def _is_cost_expense(code: str) -> bool:
    return code.startswith("64") or code.startswith("66")  # 6401 成本 / 660x 费用


async def get_dashboard(db: AsyncSession, tenant_id: str, period: str) -> dict:
    """聚合经营概况：收入/支出/净利润/现金流/待缴税。"""
    entries = await _period_entries(db, tenant_id, period)
    revenue = Decimal("0")
    expense = Decimal("0")
    cashflow = Decimal("0")
    for e in entries:
        code = e.account.code
        if _is_revenue(code) and e.direction == "credit":
            revenue += e.amount
        elif _is_cost_expense(code) and e.direction == "debit":
            expense += e.amount
        # 净现金流 = 银行存款(1002) 借方-贷方净额（真实资金净流入）
        if code == "1002":
            cashflow += e.amount if e.direction == "debit" else -e.amount
    net_profit = revenue - expense

    # 待缴税：简化按增值税 + 附加 + 所得税估算
    from .tax_service import calc_cit, calc_surcharge, calc_vat

    # 暂按小规模估算，具体由税务模块算
    vat = calc_vat("small", revenue)
    surcharge = calc_surcharge(vat, "small")
    cit = calc_cit(net_profit)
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
