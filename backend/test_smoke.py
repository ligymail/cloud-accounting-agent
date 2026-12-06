"""后端冒烟测试：覆盖核心流程（凭证/借贷平衡/算税/dashboard/agent/工资）。"""
import asyncio

import httpx

from app.database import async_session, init_db
from app.main import app
from app.seed import seed


async def main() -> None:
    from sqlalchemy import select

    from app.config import settings
    from app.models import User
    from app.security import create_token

    settings.llm_provider = "mock"  # 冒烟测试用规则引擎，避免依赖外部 LLM

    await init_db()
    async with async_session() as db:
        tid = await seed(db)
        user = (
            await db.execute(select(User).where(User.tenant_id == tid).limit(1))
        ).scalar_one()
        token = create_token(user.id, tid)

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"Authorization": f"Bearer {token}"},
    ) as client:
        # 1. 健康检查
        r = await client.get("/health")
        assert r.status_code == 200, r.text
        print("✓ 健康检查", r.json())

        # 2. 科目列表
        r = await client.get(f"/api/tenants/{tid}/accounts")
        assert r.status_code == 200
        accounts = r.json()
        acc = {a["code"]: a["id"] for a in accounts}
        assert "1002" in acc and "6001" in acc and "6602" in acc
        print(f"✓ 标准科目 {len(accounts)} 个")

        # 3. 创建收入凭证（借贷平衡）
        r = await client.post("/api/vouchers", json={
            "tenant_id": tid, "voucher_no": "记-2026-001", "period": "2026-12",
            "voucher_date": "2026-12-04", "summary": "确认本月收入",
            "entries": [
                {"account_id": acc["1002"], "direction": "debit", "amount": "86420.00"},
                {"account_id": acc["6001"], "direction": "credit", "amount": "86420.00"},
            ],
        })
        assert r.status_code == 201, r.text
        print("✓ 收入凭证创建", r.json()["voucher_no"], "状态", r.json()["status"])

        # 4. 借贷不平衡应被拒绝
        r = await client.post("/api/vouchers", json={
            "tenant_id": tid, "voucher_no": "记-2026-002", "period": "2026-12",
            "voucher_date": "2026-12-05", "summary": "不平衡",
            "entries": [
                {"account_id": acc["1002"], "direction": "debit", "amount": "100.00"},
            ],
        })
        assert r.status_code == 400, r.text
        print("✓ 借贷不平衡被拒绝:", r.json()["detail"])

        # 5. 费用 + 成本凭证
        for no, code, amt, summary in [
            ("记-2026-003", "6602", "23780.00", "管理费用"),
            ("记-2026-004", "6401", "28400.00", "主营业务成本"),
        ]:
            r = await client.post("/api/vouchers", json={
                "tenant_id": tid, "voucher_no": no, "period": "2026-12",
                "voucher_date": "2026-12-05", "summary": summary,
                "entries": [
                    {"account_id": acc[code], "direction": "debit", "amount": amt},
                    {"account_id": acc["1002"], "direction": "credit", "amount": amt},
                ],
            })
            assert r.status_code == 201, r.text
        print("✓ 费用/成本凭证创建")

        # 6. dashboard 聚合
        r = await client.get(f"/api/tenants/{tid}/dashboard?period=2026-12")
        assert r.status_code == 200
        dash = r.json()
        assert dash["revenue"] == 86420.0 and dash["expense"] == 52180.0
        assert dash["net_profit"] == 34240.0
        print("✓ dashboard 聚合", dash)

        # 7. 算税
        r = await client.post("/api/tax/calc", json={"tenant_id": tid, "period": "2026-12"})
        assert r.status_code == 200
        print("✓ 算税", r.json()["taxes"])

        # 8. 工资个税
        r = await client.post(f"/api/tenants/{tid}/payrolls/calc", json={
            "gross_salary": 20000, "social_personal": 2000,
            "provident_personal": 1000, "special_deduct": 3000,
        })
        assert r.status_code == 200
        p = r.json()
        assert p["gross_salary"] == 20000.0 and p["net_salary"] < 20000.0
        print("✓ 工资个税计算", p)

        # 9. Agent 对话
        r = await client.post("/api/agent/chat", json={"tenant_id": tid, "message": "这个月赚多少？"})
        assert r.status_code == 200
        msgs = r.json()["messages"]
        assert any(m["content_type"] == "kpi_card" for m in msgs)
        print("✓ Agent 对话", [m["content_type"] for m in msgs])

    print("\n=== 全部 9 项冒烟测试通过 ===")


if __name__ == "__main__":
    asyncio.run(main())
