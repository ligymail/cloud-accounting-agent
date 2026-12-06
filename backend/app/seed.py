"""种子数据：标准会计科目 + 示例企业/用户。"""
import asyncio
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .database import async_session, init_db
from .models import Account, Tenant, User, Voucher, VoucherEntry

# (科目编码, 名称, 类别, 余额方向)
STANDARD_ACCOUNTS = [
    ("1001", "库存现金", "asset", "debit"),
    ("1002", "银行存款", "asset", "debit"),
    ("1122", "应收账款", "asset", "debit"),
    ("1123", "预付账款", "asset", "debit"),
    ("1221", "其他应收款", "asset", "debit"),
    ("1405", "库存商品", "asset", "debit"),
    ("1601", "固定资产", "asset", "debit"),
    ("1602", "累计折旧", "asset", "credit"),
    ("1701", "无形资产", "asset", "debit"),
    ("1702", "累计摊销", "asset", "credit"),
    ("2001", "短期借款", "liability", "credit"),
    ("2202", "应付账款", "liability", "credit"),
    ("2203", "预收账款", "liability", "credit"),
    ("2211", "应付职工薪酬", "liability", "credit"),
    ("2221", "应交税费", "liability", "credit"),
    ("2241", "其他应付款", "liability", "credit"),
    ("4001", "实收资本", "equity", "credit"),
    ("4103", "本年利润", "equity", "credit"),
    ("4104", "利润分配", "equity", "credit"),
    ("5001", "生产成本", "cost", "debit"),
    ("6001", "主营业务收入", "pnl", "credit"),
    ("6051", "其他业务收入", "pnl", "credit"),
    ("6301", "营业外收入", "pnl", "credit"),
    ("6111", "其他收益", "pnl", "credit"),
    ("6401", "主营业务成本", "pnl", "debit"),
    ("6403", "税金及附加", "pnl", "debit"),
    ("6601", "销售费用", "pnl", "debit"),
    ("6602", "管理费用", "pnl", "debit"),
    ("6603", "财务费用", "pnl", "debit"),
    ("6711", "营业外支出", "pnl", "debit"),
    ("6801", "所得税费用", "pnl", "debit"),
]


async def seed(db: AsyncSession, tenant_name: str = "云账示例企业") -> str:
    """创建示例企业 + 用户 + 标准科目，返回 tenant_id。"""
    tenant = Tenant(name=tenant_name, tax_type="small", industry="信息技术")
    db.add(tenant)
    await db.flush()

    db.add(User(tenant_id=tenant.id, name="李总", role="owner"))
    await seed_accounts(db, tenant.id)
    await db.commit()
    return tenant.id


async def seed_accounts(db: AsyncSession, tenant_id: str) -> None:
    """仅创建标准科目（供注册流程复用）。"""
    for code, name, cat, direction in STANDARD_ACCOUNTS:
        db.add(
            Account(
                tenant_id=tenant_id,
                code=code,
                name=name,
                category=cat,
                direction=direction,
                is_system=True,
            )
        )


async def seed_demo(db: AsyncSession, tenant_name: str = "云账示例企业") -> str:
    """演示数据：企业 + 科目 + 示例凭证（收入/成本/费用），返回 tenant_id。"""
    tid = await seed(db, tenant_name)

    accounts = (
        (await db.execute(select(Account).where(Account.tenant_id == tid))).scalars().all()
    )
    acc = {a.code: a.id for a in accounts}

    demos = [
        ("记-2026-001", "2026-12-04", "确认本月收入",
         [("1002", "debit", "86420.00"), ("6001", "credit", "86420.00")]),
        ("记-2026-002", "2026-12-05", "主营业务成本",
         [("6401", "debit", "28400.00"), ("1002", "credit", "28400.00")]),
        ("记-2026-003", "2026-12-05", "管理费用",
         [("6602", "debit", "23780.00"), ("1002", "credit", "23780.00")]),
    ]
    for no, d, summary, entries in demos:
        v = Voucher(
            tenant_id=tid,
            voucher_no=no,
            period="2026-12",
            voucher_date=date.fromisoformat(d),
            summary=summary,
            source_type="auto",
            confidence=95,
            status="confirmed",
        )
        db.add(v)
        await db.flush()
        for i, (code, direction, amt) in enumerate(entries, 1):
            db.add(
                VoucherEntry(
                    voucher_id=v.id,
                    account_id=acc[code],
                    direction=direction,
                    amount=Decimal(amt),
                    line_no=i,
                )
            )
    await db.commit()
    return tid


async def _main() -> None:
    await init_db()
    async with async_session() as db:
        tid = await seed(db)
        print(f"种子数据完成，示例企业 tenant_id={tid}")


if __name__ == "__main__":
    asyncio.run(_main())
