"""数电票导入测试：XML 自动入账、重复拦截、PDF 解析与入账。"""
import asyncio
from decimal import Decimal

import httpx

from app.database import init_db
from app.main import app
from app.services.invoice_service import parse_invoice

XML_PATH = "/tmp/invoice-test/test.xml"
PDF_PATH = "/tmp/invoice-test/test.pdf"


async def main() -> None:
    await init_db()
    xml = open(XML_PATH, "rb").read()
    pdf = open(PDF_PATH, "rb").read()

    parsed = parse_invoice(pdf, "test.pdf", "长沙市岳麓区联腾信息科技有限公司")
    assert parsed["invoice_no"] == "26112000005242889326", parsed
    assert parsed["total"] == Decimal("1546.00"), parsed
    assert parsed["tax"] == Decimal("87.51"), parsed
    assert parsed["seller"] == "北京引力弹弓科技有限公司", parsed
    assert parsed["buyer"] == "长沙市岳麓区联腾信息科技有限公司", parsed
    print("✓ PDF 解析正确:", parsed["seller"], parsed["total"], parsed["tax"])

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        r = await c.post("/api/bootstrap")
        assert r.status_code == 200, r.text
        h = {"Authorization": f"Bearer {r.json()['token']}"}

        r = await c.post(
            "/api/documents/import-invoice",
            headers=h,
            files={"file": ("test.xml", xml, "application/xml")},
        )
        assert r.status_code == 200, r.text
        data = r.json()
        print("✓ XML 导入成功:", data["invoice"]["invoice_no"], data["invoice"]["total"])
        entries = data["voucher"]["entries"]
        debit = sum(e["amount"] for e in entries if e["direction"] == "debit")
        credit = sum(e["amount"] for e in entries if e["direction"] == "credit")
        assert abs(debit - credit) < 0.01, entries
        print("✓ 凭证借贷平衡:", debit, "=", credit, entries)

        r = await c.post(
            "/api/documents/import-invoice",
            headers=h,
            files={"file": ("test.xml", xml, "application/xml")},
        )
        assert r.status_code == 409, r.text
        print("✓ 重复导入被拒:", r.json()["detail"])

        r = await c.post("/api/bootstrap")
        h2 = {"Authorization": f"Bearer {r.json()['token']}"}
        r = await c.post(
            "/api/documents/import-invoice",
            headers=h2,
            files={"file": ("test.pdf", pdf, "application/pdf")},
        )
        assert r.status_code == 200, r.text
        print("✓ PDF 导入成功:", r.json()["invoice"]["invoice_no"])

        r = await c.post(
            "/api/documents/import-invoice",
            headers=h2,
            files={"file": ("test.pdf", pdf, "application/pdf")},
        )
        assert r.status_code == 409, r.text
        print("✓ PDF 重复导入被拒:", r.json()["detail"])

    print("\n=== 数电票导入测试全部通过 ===")


if __name__ == "__main__":
    asyncio.run(main())
