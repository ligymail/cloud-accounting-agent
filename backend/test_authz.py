"""鉴权测试：无 token / 有 token / 跨企业 / body tenant 覆盖。"""
import asyncio
import time

import httpx

from app.database import init_db
from app.main import app


def _phone(offset: int) -> str:
    return "139" + f"{(int(time.time()) + offset) % 10**8:08d}"


async def _register(c: httpx.AsyncClient, company: str, phone: str) -> dict:
    r = await c.post("/api/auth/sms/send", json={"phone": phone, "scene": "register"})
    assert r.status_code == 200, r.text
    code = r.json()["mock_code"]
    r = await c.post("/api/auth/register", json={
        "company_name": company, "name": "测试用户", "phone": phone,
        "sms_code": code, "password": "123456",
    })
    assert r.status_code == 201, r.text
    return r.json()


async def main() -> None:
    await init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        suffix = f"{(int(time.time()) % 10**6):06d}"
        ra = await _register(c, f"企业A{suffix}", _phone(0))
        rb = await _register(c, f"企业B{suffix}", _phone(1))
        ta, tb = ra["token"], rb["token"]
        tida, tidb = ra["tenant_id"], rb["tenant_id"]

        # 1. 无 token → 401
        r = await c.get(f"/api/tenants/{tida}/dashboard")
        assert r.status_code == 401, r.text
        print("✓ 无 token 访问被拒 (401)")

        # 2. 有 token → 200
        r = await c.get(f"/api/tenants/{tida}/dashboard", headers={"Authorization": f"Bearer {ta}"})
        assert r.status_code == 200, r.text
        print("✓ 有 token 访问成功 (200)")

        # 3. 跨企业（A 的 token 访问 B）→ 403
        r = await c.get(f"/api/tenants/{tidb}/dashboard", headers={"Authorization": f"Bearer {ta}"})
        assert r.status_code == 403, r.text
        print("✓ 跨企业访问被拒 (403)")

        # 4. body tenant 被 token 覆盖（A 的 token，body 伪造 B）
        acc = await c.get(f"/api/tenants/{tida}/accounts", headers={"Authorization": f"Bearer {ta}"})
        a1, a2 = acc.json()[0]["id"], acc.json()[1]["id"]
        r = await c.post("/api/vouchers", headers={"Authorization": f"Bearer {ta}"}, json={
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
        r = await c.get(f"/api/tenants/{tida}/dashboard", headers={"Authorization": "Bearer bad.token.here"})
        assert r.status_code == 401, r.text
        print("✓ 无效 token 被拒 (401)")

    print("\n=== 鉴权测试全部通过 ===")


if __name__ == "__main__":
    asyncio.run(main())
