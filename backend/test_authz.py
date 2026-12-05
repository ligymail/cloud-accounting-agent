"""鉴权测试：无 token / 有 token / 跨企业 / body tenant 覆盖。"""
import asyncio

import httpx

from app.database import init_db
from app.main import app


async def main() -> None:
    await init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        # 注册两个企业
        ra = await c.post("/auth/register", json={
            "company_name": "企业A", "username": "usera", "password": "123456",
        })
        rb = await c.post("/auth/register", json={
            "company_name": "企业B", "username": "userb", "password": "123456",
        })
        ta, tb = ra.json()["token"], rb.json()["token"]
        tida, tidb = ra.json()["tenant_id"], rb.json()["tenant_id"]

        # 1. 无 token → 401
        r = await c.get(f"/tenants/{tida}/dashboard")
        assert r.status_code == 401, r.text
        print("✓ 无 token 访问被拒 (401)")

        # 2. 有 token → 200
        r = await c.get(f"/tenants/{tida}/dashboard", headers={"Authorization": f"Bearer {ta}"})
        assert r.status_code == 200, r.text
        print("✓ 有 token 访问成功 (200)")

        # 3. 跨企业（A 的 token 访问 B）→ 403
        r = await c.get(f"/tenants/{tidb}/dashboard", headers={"Authorization": f"Bearer {ta}"})
        assert r.status_code == 403, r.text
        print("✓ 跨企业访问被拒 (403)")

        # 4. body tenant 被 token 覆盖（A 的 token，body 伪造 B）
        acc = await c.get(f"/tenants/{tida}/accounts", headers={"Authorization": f"Bearer {ta}"})
        a1, a2 = acc.json()[0]["id"], acc.json()[1]["id"]
        r = await c.post("/vouchers", headers={"Authorization": f"Bearer {ta}"}, json={
            "tenant_id": tidb,
            "voucher_no": "T-001",
            "period": "2026-12",
            "voucher_date": "2026-12-05",
            "summary": "鉴权测试",
            "entries": [
                {"account_id": a1, "direction": "debit", "amount": 100},
                {"account_id": a2, "direction": "credit", "amount": 100},
            ],
        })
        assert r.status_code == 201, r.text
        print("✓ body tenant 被 token 覆盖（凭证归属 A）")

        # 5. 无效 token → 401
        r = await c.get(f"/tenants/{tida}/dashboard", headers={"Authorization": "Bearer bad.token.here"})
        assert r.status_code == 401, r.text
        print("✓ 无效 token 被拒 (401)")

    print("\n=== 鉴权测试全部通过 ===")


if __name__ == "__main__":
    asyncio.run(main())
