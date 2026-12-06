"""财务报表：利润表、资产负债表、现金流量表（从凭证实时汇总）。"""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Account, Voucher, VoucherEntry

CASH_CODES = {"1001", "1002"}
INVESTING_CODES = {"1601", "1602", "1701", "1702"}
FINANCING_CODES = {"2001", "4001", "4103", "4104"}


async def _rows(db: AsyncSession, tenant_id: str, start: str | None = None, end: str | None = None):
    stmt = (
        select(VoucherEntry, Voucher, Account)
        .join(Voucher, VoucherEntry.voucher_id == Voucher.id)
        .join(Account, VoucherEntry.account_id == Account.id)
        .where(Voucher.tenant_id == tenant_id)
    )
    if start:
        stmt = stmt.where(Voucher.period >= start)
    if end:
        stmt = stmt.where(Voucher.period <= end)
    return (await db.execute(stmt)).all()


def _signed(entry: VoucherEntry) -> Decimal:
    """借方为正、贷方为负。"""
    amount = Decimal(str(entry.amount))
    return amount if entry.direction == "debit" else -amount


async def income_statement(
    db: AsyncSession, tenant_id: str, start: str, end: str
) -> dict:
    """利润表：按损益类科目汇总，排除结转凭证，避免结账后清零。"""
    rows = await _rows(db, tenant_id, start, end)

    def net(code: str) -> Decimal:
        total = Decimal("0")
        for entry, voucher, account in rows:
            if voucher.source_type == "closing":
                continue
            if account.code == code:
                total += _signed(entry)
        return total.quantize(Decimal("0.01"))

    revenue = (-(net("6001") + net("6051"))).quantize(Decimal("0.01"))
    cost = net("6401")
    tax_surcharge = net("6403")
    selling = net("6601")
    admin = net("6602")
    finance = net("6603")
    non_op_income = (-(net("6301") + net("6111"))).quantize(Decimal("0.01"))
    non_op_expense = net("6711")
    income_tax = net("6801")
    operating_profit = (revenue - cost - tax_surcharge - selling - admin - finance).quantize(
        Decimal("0.01")
    )
    total_profit = (operating_profit + non_op_income - non_op_expense).quantize(
        Decimal("0.01")
    )
    net_profit = (total_profit - income_tax).quantize(Decimal("0.01"))
    return {
        "start": start,
        "end": end,
        "revenue": float(revenue),
        "cost": float(cost),
        "tax_surcharge": float(tax_surcharge),
        "selling": float(selling),
        "admin": float(admin),
        "finance": float(finance),
        "operating_profit": float(operating_profit),
        "non_op_income": float(non_op_income),
        "non_op_expense": float(non_op_expense),
        "total_profit": float(total_profit),
        "income_tax": float(income_tax),
        "net_profit": float(net_profit),
    }


async def balance_sheet(db: AsyncSession, tenant_id: str, period: str) -> dict:
    """资产负债表：期初 + 截至期间全部凭证（含结转）的科目余额。"""
    accounts = list(
        (
            await db.execute(
                select(Account).where(Account.tenant_id == tenant_id).order_by(Account.code)
            )
        ).scalars()
    )
    rows = await _rows(db, tenant_id, end=period)
    delta: dict[str, Decimal] = {}
    for entry, _voucher, account in rows:
        delta[account.code] = delta.get(account.code, Decimal("0")) + _signed(entry)

    assets: list[dict] = []
    liabilities: list[dict] = []
    equity: list[dict] = []
    asset_total = Decimal("0")
    liability_total = Decimal("0")
    equity_total = Decimal("0")
    pnl_net = Decimal("0")
    capital = Decimal("0")
    retained = Decimal("0")
    profit_account = Decimal("0")

    for acc in accounts:
        closing = (Decimal(str(acc.opening_balance or 0)) + delta.get(acc.code, Decimal("0"))).quantize(
            Decimal("0.01")
        )
        item = {"code": acc.code, "name": acc.name, "direction": acc.direction, "closing": float(closing)}
        if acc.category == "asset":
            if closing != 0:
                assets.append(item)
            asset_total += closing
        elif acc.category == "liability":
            if closing != 0:
                liabilities.append({**item, "closing": float(-closing)})
            liability_total += -closing
        elif acc.category == "equity":
            equity_total += -closing
            if acc.code == "4001":
                capital += -closing
            elif acc.code == "4103":
                profit_account += -closing
            elif acc.code == "4104":
                retained += -closing
            elif closing != 0:
                equity.append({**item, "closing": float(-closing)})
        elif acc.category == "pnl":
            # 未结账时损益余额即为本年利润；已结账时损益为 0，利润在 4103
            pnl_net += -closing

    current_profit = (profit_account + pnl_net).quantize(Decimal("0.01"))
    equity_total = (equity_total + pnl_net).quantize(Decimal("0.01"))
    equity.insert(0, {"code": "4001", "name": "实收资本", "closing": float(capital)})
    equity.append({"code": "4104", "name": "未分配利润", "closing": float(retained)})
    equity.append({"code": "4103", "name": "本年利润", "closing": float(current_profit)})

    asset_total = asset_total.quantize(Decimal("0.01"))
    liability_total = liability_total.quantize(Decimal("0.01"))
    return {
        "period": period,
        "assets": assets,
        "liabilities": liabilities,
        "equity": equity,
        "assets_total": float(asset_total),
        "liabilities_total": float(liability_total),
        "equity_total": float(equity_total),
        "liabilities_equity_total": float((liability_total + equity_total).quantize(Decimal("0.01"))),
        "balanced": abs(asset_total - (liability_total + equity_total)) < Decimal("0.005"),
    }


async def cashflow(db: AsyncSession, tenant_id: str, start: str, end: str) -> dict:
    """现金流量表：现金口径为库存现金 + 银行存款，内部划转不计入。"""
    accounts = list(
        (
            await db.execute(select(Account).where(Account.tenant_id == tenant_id))
        ).scalars()
    )
    bufs: dict[str, Decimal] = {"operating": Decimal("0"), "investing": Decimal("0"), "financing": Decimal("0")}
    inflow = {"operating": Decimal("0"), "investing": Decimal("0"), "financing": Decimal("0")}
    outflow = {"operating": Decimal("0"), "investing": Decimal("0"), "financing": Decimal("0")}

    # 期初现金 = 科目期初 + 本期之前的现金发生额
    opening = sum(
        (Decimal(str(a.opening_balance or 0)) for a in accounts if a.code in CASH_CODES),
        Decimal("0"),
    )
    before = await _rows(db, tenant_id, end=None)
    by_voucher: dict[str, dict] = {}
    for entry, voucher, account in before:
        if voucher.period >= start:
            continue
        if account.code in CASH_CODES:
            opening += _signed(entry)

    rows = await _rows(db, tenant_id, start, end)
    for entry, voucher, account in rows:
        node = by_voucher.setdefault(voucher.id, {"voucher": voucher, "items": []})
        node["items"].append((entry, account))

    for node in by_voucher.values():
        items = node["items"]
        cash_items = [(e, a) for e, a in items if a.code in CASH_CODES]
        if not cash_items:
            continue
        others = [(e, a) for e, a in items if a.code not in CASH_CODES]
        if not others:
            # 库存现金与银行存款之间的内部划转，不影响现金总额
            continue
        net = sum((_signed(e) for e, _a in cash_items), Decimal("0"))
        if net == 0:
            continue
        codes = {a.code for _e, a in others}
        if codes & INVESTING_CODES:
            category = "investing"
        elif codes & FINANCING_CODES:
            category = "financing"
        else:
            category = "operating"
        bufs[category] += net
        if net > 0:
            inflow[category] += net
        else:
            outflow[category] += -net

    opening = opening.quantize(Decimal("0.01"))
    net_increase = sum(bufs.values(), Decimal("0")).quantize(Decimal("0.01"))
    return {
        "start": start,
        "end": end,
        "operating": {
            "inflow": float(inflow["operating"].quantize(Decimal("0.01"))),
            "outflow": float(outflow["operating"].quantize(Decimal("0.01"))),
            "net": float(bufs["operating"].quantize(Decimal("0.01"))),
        },
        "investing": {
            "inflow": float(inflow["investing"].quantize(Decimal("0.01"))),
            "outflow": float(outflow["investing"].quantize(Decimal("0.01"))),
            "net": float(bufs["investing"].quantize(Decimal("0.01"))),
        },
        "financing": {
            "inflow": float(inflow["financing"].quantize(Decimal("0.01"))),
            "outflow": float(outflow["financing"].quantize(Decimal("0.01"))),
            "net": float(bufs["financing"].quantize(Decimal("0.01"))),
        },
        "net_increase": float(net_increase),
        "opening_cash": float(opening),
        "closing_cash": float((opening + net_increase).quantize(Decimal("0.01"))),
    }
