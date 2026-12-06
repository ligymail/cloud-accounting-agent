"""认证流程测试：短信验证码注册 / 重复企业 / 手机号登录 / 找回密码。"""
import asyncio
import time

import httpx

from app.database import init_db
from app.main import app


def _phone(offset: int = 0) -> str:
    return "138" + f"{(int(time.time()) + offset) % 10**8:08d}"


async def _send_code(c: httpx.AsyncClient, phone: str, scene: str = "register") -> str:
    r = await c.post("/api/auth/sms/send", json={"phone": phone, "scene": scene})
    assert r.status_code == 200, r.text
    return r.json()["mock_code"]


async def main() -> None:
    await init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        phone = _phone()
        company = f"测试科技有限公司{phone[-4:]}"

        # 1. 注册
        code = await _send_code(c, phone)
        r = await c.post("/api/auth/register", json={
            "company_name": company, "name": "王老板", "phone": phone,
            "sms_code": code, "password": "123456",
        })
        assert r.status_code == 201, r.text
        data = r.json()
        token, tid = data["token"], data["tenant_id"]
        print("✓ 注册成功", data["name"], "tenant=", tid)

        # 2. 相同企业重复注册应 409
        phone2 = _phone(1)
        code2 = await _send_code(c, phone2)
        r = await c.post("/api/auth/register", json={
            "company_name": company, "name": "李老板", "phone": phone2,
            "sms_code": code2, "password": "123456",
        })
        assert r.status_code == 409, r.text
        assert "已经注册" in r.json()["detail"], r.text
        print("✓ 重复企业被拒:", r.json()["detail"])

        # 3. 相同手机号重复注册应 409
        r = await c.post("/api/auth/register", json={
            "company_name": company + "B", "name": "李老板", "phone": phone,
            "sms_code": "000000", "password": "123456",
        })
        assert r.status_code == 409, r.text
        print("✓ 重复手机号被拒:", r.json()["detail"])

        # 4. 手机号登录
        r = await c.post("/api/auth/login", json={"identifier": phone, "password": "123456"})
        assert r.status_code == 200, r.text
        print("✓ 手机号登录成功", r.json()["name"])

        # 5. 错误密码 401
        r = await c.post("/api/auth/login", json={"identifier": phone, "password": "wrong"})
        assert r.status_code == 401, r.text
        print("✓ 错误密码被拒:", r.json()["detail"])

        # 6. token 校验
        r = await c.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200, r.text
        print("✓ token 校验通过:", r.json())

        # 7. 找回密码
        reset_code = await _send_code(c, phone, "reset")
        r = await c.post("/api/auth/password/reset", json={
            "phone": phone, "sms_code": reset_code, "new_password": "654321",
        })
        assert r.status_code == 200, r.text
        r = await c.post("/api/auth/login", json={"identifier": phone, "password": "654321"})
        assert r.status_code == 200, r.text
        print("✓ 找回密码并登录成功")

        # 8. 注册企业自动带标准科目
        r = await c.get(
            f"/api/tenants/{tid}/accounts",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 200 and len(r.json()) == 27, r.text
        print("✓ 注册企业自动初始化 27 个标准科目")

    print("\n=== 认证测试全部通过 ===")


if __name__ == "__main__":
    asyncio.run(main())
