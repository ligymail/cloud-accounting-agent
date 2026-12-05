"""OCR 服务（可插拔）。生产接 RapidOCR，开发/测试用 mock。"""
from ..config import settings


async def recognize(text_or_url: str | None = None) -> dict:
    """识别原始凭证，返回结构化字段。

    生产环境：RapidOCR 识别图片 -> 版面分析 -> 字段抽取。
    当前 mock：返回示例字段，便于联调。
    """
    if settings.ocr_provider == "rapidocr":
        return await _rapidocr_recognize(text_or_url)
    return {
        "type": "invoice",
        "invoice_no": "25112000000012345678",
        "amount": "2860.00",
        "tax_amount": "130.00",
        "issue_date": "2026-12-04",
        "seller": "XX 数码城",
        "buyer": "云账示例企业",
        "verify_status": "verified",
    }


async def _rapidocr_recognize(text_or_url: str | None) -> dict:
    """RapidOCR 真实识别（需安装 rapidocr-onnxruntime）。"""
    try:
        from rapidocr_onnxruntime import RapidOCR  # type: ignore
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("未安装 rapidocr-onnxruntime") from e

    engine = RapidOCR()
    result, _ = engine(text_or_url or "")
    # 简化：将识别文本拼接后返回
    text = "\n".join(line[1] for line in result) if result else ""
    return {"type": "invoice", "ocr_text": text, "verify_status": "unverified"}
