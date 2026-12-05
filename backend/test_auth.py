"""认证流程测试：注册 / 重复注册 / 登录 / 错误密码 / token 校验。"""
import asyncio

import httpx

from app.database import init_db
from app.main import app


async def main() -> None:
    await init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        # 1. 注册
        r = await c.post("/auth/register", json={
            "company_name": "测试科技有限公司", "username": "testuser",
            "password": "123456", "name": "王老板",
        })
        assert r.status_code == 201, r.text
        data = r.json()
        token, tid = data["token"], data["tenant_id"]
        print("✓ 注册成功", data["name"], "tenant=", tid)

        # 2. 重复注册应 409
        r = await c.post("/auth/register", json={
            "company_name": "另一家", "username": "testuser", "password": "123456",
        })
        assert r.status_code == 409, r.text
        print("✓ 重复注册被拒:", r.json()["detail"])

        # 3. 登录
        r = await c.post("/auth/login", json={"username": "testuser", "password": "123456"})
        assert r.status_code == 200, r.text
        print("✓ 登录成功", r.json()["name"])

        # 4. 错误密码 401
        r = await c.post("/auth/login", json={"username": "testuser", "password": "wrong"})
        assert r.status_code == 401, r.text
        print("✓ 错误密码被拒:", r.json()["detail"])

        # 5. token 校验
        r = await c.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200, r.text
        print("✓ token 校验通过:", r.json())

        # 6. 注册企业自动带标准科目
        r = await c.get(f"/tenants/{tid}/accounts")
        assert r.status_code == 200 and len(r.json()) == 27
        print("✓ 注册企业自动初始化 27 个标准科目")

    print("\n=== 认证测试全部通过 ===")


if __name__ == "__main__":
    asyncio.run(main())
