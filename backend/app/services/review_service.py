"""会计复核：用老板听得懂的话检查账目问题。"""
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Account, Voucher, VoucherEntry


def _money(value: Decimal) -> str:
    return f"¥{value:,.2f}"


async def review_books(db: AsyncSession, tenant_id: str, period: str) -> dict:
    rows = (
        await db.execute(
            select(VoucherEntry, Account, Voucher)
            .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
            .join(Account, VoucherEntry.account_id == Account.id)
            .where(Voucher.tenant_id == tenant_id, Voucher.period <= period)
        )
    ).all()

    balance: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    period_debit: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    period_credit: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    period_vouchers: dict[str, dict] = {}

    for entry, account, voucher in rows:
        signed = entry.amount if entry.direction == "debit" else -entry.amount
        balance[account.code] += signed
        if voucher.period == period:
            if entry.direction == "debit":
                period_debit[account.code] += entry.amount
            else:
                period_credit[account.code] += entry.amount
            slot = period_vouchers.setdefault(
                voucher.id, {"summary": voucher.summary or "", "total": Decimal("0")}
            )
            if entry.direction == "debit":
                slot["total"] += entry.amount

    findings: list[dict] = []

    cash = balance["1001"] + balance["1002"]
    if cash < 0:
        findings.append(
            {
                "level": "high",
                "title": "账上的钱是负数",
                "detail": f"现金和银行存款合计 {_money(cash)}，说明有支出没记对应的钱从哪里来。",
                "suggestion": "检查是否漏记收款，或同一笔支出重复记了。",
            }
        )

    receivable = balance["1122"]
    if receivable > 0:
        findings.append(
            {
                "level": "medium",
                "title": "还有客户欠款没收回",
                "detail": f"客户总共还欠你 {_money(receivable)}。",
                "suggestion": "收到钱后，点「记一笔 → 收了钱」登记回款。",
            }
        )

    payable = -balance["2202"]
    if payable > 0:
        findings.append(
            {
                "level": "info",
                "title": "还欠供应商的钱",
                "detail": f"目前欠供应商 {_money(payable)}。",
                "suggestion": "付款后，点「记一笔 → 付了钱 → 供应商货款」。",
            }
        )

    tax_payable = -balance["2221"]
    if tax_payable > 0:
        findings.append(
            {
                "level": "info",
                "title": "有税费还没缴",
                "detail": f"账上待缴税费 {_money(tax_payable)}。",
                "suggestion": "在申报期内，点「记一笔 → 交税」登记缴纳。",
            }
        )

    wages_payable = -balance["2211"]
    if wages_payable > 0:
        findings.append(
            {
                "level": "info",
                "title": "有工资还没发",
                "detail": f"已计提但还没发放的工资 {_money(wages_payable)}。",
                "suggestion": "发放后，点「记一笔 → 发工资」登记。",
            }
        )

    if period_credit["6001"] > 0 and period_debit["6401"] == 0:
        findings.append(
            {
                "level": "info",
                "title": "有收入但没记成本",
                "detail": f"本月确认收入 {_money(period_credit['6001'])}，但没有记录主营业务成本。",
                "suggestion": "如果这批货有采购，点「记一笔 → 收票」登记供应商发票。",
            }
        )

    duplicates: dict[tuple[str, Decimal], int] = defaultdict(int)
    for slot in period_vouchers.values():
        if slot["total"] > 0:
            duplicates[(slot["summary"], slot["total"])] += 1
    dup_count = sum(1 for count in duplicates.values() if count > 1)
    if dup_count:
        findings.append(
            {
                "level": "info",
                "title": "可能有重复记账",
                "detail": f"发现 {dup_count} 组摘要和金额都相同的凭证。",
                "suggestion": "到「流水」里核对一下，如重复可在凭证详情中删除。",
            }
        )

    high = sum(1 for x in findings if x["level"] == "high")
    medium = sum(1 for x in findings if x["level"] == "medium")
    info = sum(1 for x in findings if x["level"] == "info")
    score = max(0, 100 - high * 25 - medium * 10 - info * 3)
    if high:
        level = "high"
    elif medium:
        level = "medium"
    elif info:
        level = "info"
    else:
        level = "good"

    if level == "good":
        summary = "账目看起来很清楚，暂时没发现需要处理的问题。"
    elif level == "high":
        summary = "发现需要优先处理的问题，建议先看第一条。"
    elif level == "medium":
        summary = "账目整体正常，有几件事建议尽快处理。"
    else:
        summary = "账目整体正常，有几条小提示供你参考。"

    return {
        "period": period,
        "score": score,
        "level": level,
        "summary": summary,
        "checked_vouchers": len(period_vouchers),
        "findings": findings,
    }
