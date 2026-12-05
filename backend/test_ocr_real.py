"""RapidOCR 真实识别测试：生成模拟发票图片 -> OCR 识别 -> 字段抽取。"""
import asyncio

from PIL import Image, ImageDraw, ImageFont


def _font(size):
    for p in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    ):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


async def main() -> None:
    # 1. 生成模拟发票图片
    img = Image.new("RGB", (640, 260), "white")
    d = ImageDraw.Draw(img)
    f = _font(26)
    d.text((30, 30), "Invoice No: 25112000000012345678", fill="black", font=f)
    d.text((30, 85), "Amount: 2860.00 CNY", fill="black", font=f)
    d.text((30, 140), "Tax: 130.00 CNY", fill="black", font=f)
    d.text((30, 195), "Seller: XX Digital City", fill="black", font=f)
    img.save("/tmp/test_invoice.png")

    # 2. RapidOCR 识别
    from rapidocr_onnxruntime import RapidOCR

    engine = RapidOCR()
    result, elapse = engine("/tmp/test_invoice.png")
    print(f"识别耗时: {elapse} ms")
    print("识别文本:")
    texts = []
    for line in result:
        t = line[1]
        conf = float(line[2])
        texts.append(t)
        print(f"  [{conf:.3f}] {t}")

    # 3. 简单字段抽取（正则）
    import re

    joined = "\n".join(texts)
    invoice_no = re.search(r"(\d{20})", joined)
    amount = re.search(r"Amount:\s*([\d.]+)", joined)
    print("\n字段抽取:")
    print("  发票号:", invoice_no.group(1) if invoice_no else "未识别")
    print("  金额:", amount.group(1) if amount else "未识别")

    assert result, "OCR 未返回结果"
    assert any("Invoice" in t or "Amount" in t for t in texts), "关键字段识别失败"
    print("\n=== RapidOCR 真实识别测试通过 ===")


if __name__ == "__main__":
    asyncio.run(main())
