"""数电票（全电发票）解析与自动入账：支持 XML / PDF / 图片。"""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from xml.etree import ElementTree as ET

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..models import Account, SourceDocument, Tenant, Voucher, VoucherEntry
from .voucher_service import hint_account_code


class InvoiceParseError(Exception):
    """发票无法识别。"""


class DuplicateInvoiceError(Exception):
    """发票已记账。"""


def _dec(value) -> Decimal | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        return Decimal(str(value).replace(",", "").strip()).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _text(root: ET.Element, name: str) -> str | None:
    for el in root.iter():
        if _local(el.tag) == name and (el.text or "").strip():
            return el.text.strip()
    return None


def _parse_date(raw: str | None) -> date | None:
    if not raw:
        return None
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y年%m月%d日", "%Y/%m/%d"):
        try:
            return datetime.strptime(raw[: len(fmt) + 2], fmt).date()
        except ValueError:
            continue
    match = re.search(r"(\d{4})\D+(\d{1,2})\D+(\d{1,2})", raw)
    if match:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    return None


def parse_invoice(content: bytes, filename: str | None, tenant_name: str | None = None) -> dict:
    """解析数电票，返回结构化字段。"""
    if not content:
        raise InvoiceParseError("文件内容为空")
    name = (filename or "").lower()
    head = content.lstrip()[:16]
    if name.endswith(".xml") or head.startswith(b"<"):
        return _parse_xml(content)
    if name.endswith(".pdf") or head.startswith(b"%PDF"):
        return _parse_pdf(content, tenant_name)
    if name.endswith((".jpg", ".jpeg", ".png", ".webp", ".bmp")) or head.startswith(
        (b"\xff\xd8\xff", b"\x89PNG")
    ):
        return _parse_image(content, tenant_name)
    raise InvoiceParseError("仅支持数电票 XML、PDF 或清晰图片")


def _parse_xml(content: bytes) -> dict:
    try:
        root = ET.fromstring(content)
    except ET.ParseError as e:
        raise InvoiceParseError("XML 解析失败，请上传标准数电票 XML 文件") from e

    invoice_no = _text(root, "InvoiceNumber") or _text(root, "EIid")
    issue_date = _parse_date(_text(root, "IssueTime"))
    total = _dec(_text(root, "TotalTax-includedAmount"))
    tax = _dec(_text(root, "TotalTaxAm"))
    excl = _dec(_text(root, "TotalAmWithoutTax"))
    seller = _text(root, "SellerName")
    buyer = _text(root, "BuyerName")
    item_name = _text(root, "ItemName")
    tax_rate = _text(root, "TaxRate")

    if not invoice_no:
        raise InvoiceParseError("未识别到发票号码")
    if total is None:
        raise InvoiceParseError("未识别到价税合计金额")

    return {
        "kind": "xml",
        "invoice_no": invoice_no,
        "issue_date": issue_date,
        "total": total,
        "tax": tax or Decimal("0.00"),
        "amount_excl": excl,
        "seller": seller,
        "buyer": buyer,
        "item_name": item_name,
        "tax_rate": tax_rate,
    }


def _parse_pdf(content: bytes, tenant_name: str | None = None) -> dict:
    try:
        from pypdf import PdfReader
    except ImportError as e:  # pragma: no cover
        raise InvoiceParseError("服务器缺少 PDF 解析组件（pypdf）") from e

    try:
        reader = PdfReader(BytesIO(content))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as e:
        raise InvoiceParseError("PDF 解析失败，请确认文件是数电票 PDF") from e
    if not text.strip():
        raise InvoiceParseError("PDF 中没有可识别的文字，请上传数电票 XML 文件")

    data = _parse_invoice_text(text, tenant_name)
    data["kind"] = "pdf"
    data["raw_text"] = text[:2000]
    return data


_OCR_ENGINE = None


def _get_ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR

        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def _parse_image(content: bytes, tenant_name: str | None = None) -> dict:
    if settings.ocr_provider != "rapidocr":
        raise InvoiceParseError("图片识别暂未开启，请上传数电票 XML 或 PDF")
    try:
        from PIL import Image
        import numpy as np

        image = Image.open(BytesIO(content)).convert("RGB")
        image.thumbnail((2200, 2200))
        result, _ = _get_ocr_engine()(np.array(image))
    except ImportError as e:  # pragma: no cover
        raise InvoiceParseError("服务器缺少图片识别组件") from e
    except Exception as e:
        raise InvoiceParseError("发票图片识别失败，请换一张清晰照片或上传 XML/PDF") from e

    text = "\n".join(line[1] for line in (result or []) if len(line) > 1)
    if not text.strip():
        raise InvoiceParseError("未识别到发票文字，请上传更清晰的照片或 XML/PDF")

    # OCR 常在发票号数字之间插入空格，解析时单独兼容
    data = _parse_invoice_text(text, tenant_name)
    data["kind"] = "image"
    data["raw_text"] = text[:2000]
    return data


def _parse_invoice_text(text: str, tenant_name: str | None) -> dict:
    text = text.replace("\u00a0", " ")
    match = re.search(r"(?<!\d)((?:\d[ \t]*){20})(?!\d)", text)
    if not match:
        raise InvoiceParseError("未识别到 20 位发票号码")
    invoice_no = re.sub(r"[ \t]+", "", match.group(1))

    issue_date = None
    match = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    if match:
        issue_date = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    else:
        match = re.search(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", text)
        if match:
            issue_date = _parse_date(match.group(0))
    if not issue_date:
        raise InvoiceParseError("未识别到开票日期")

    amounts = [_dec(v) for v in re.findall(r"[¥￥]\s*([\d,]+(?:\.\d{1,2})?)", text)]
    amounts = [a for a in amounts if a is not None]
    # OCR 照片常丢失 ¥ 符号，补充识别带两位小数的金额
    plain_amounts = [
        a
        for a in (
            _dec(v) for v in re.findall(r"(?<![\d.])([\d,]+\.\d{2})(?![\d.])", text)
        )
        if a is not None
    ]

    total = None
    for line in text.splitlines():
        if ("圆" in line or "元" in line) and re.search(r"[¥￥]", line):
            vals = re.findall(r"[¥￥]\s*([\d,]+(?:\.\d{1,2})?)", line)
            if vals:
                total = _dec(vals[-1])
    if total is None and amounts:
        total = max(amounts)
    if total is None and plain_amounts:
        total = max(plain_amounts)
    if total is None:
        raise InvoiceParseError("未识别到价税合计金额")

    excl = tax = None
    for a, b in re.findall(r"[¥￥]\s*([\d,]+\.\d{2})\s+[¥￥]\s*([\d,]+\.\d{2})", text):
        x, y = _dec(a), _dec(b)
        if x is None or y is None:
            continue
        if abs(x + y - total) <= Decimal("0.02"):
            excl, tax = x, y
            break
    if excl is None:
        for line in text.splitlines():
            if "合计" not in line or "价税合计" in line:
                continue
            vals = re.findall(r"(?<![\d.])([\d,]+\.\d{2})(?![\d.])", line)
            if len(vals) >= 2:
                x, y = _dec(vals[0]), _dec(vals[1])
                if x is not None and y is not None and abs(x + y - total) <= Decimal("0.02"):
                    excl, tax = x, y
                    break
    if excl is None:
        excl, tax = total, Decimal("0.00")

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    candidates: list[str] = []
    for line in lines:
        if len(line) <= 60 and re.search(r"(公司|厂|店|中心|事务所|工作室|合作社|集团)$", line):
            cleaned = re.sub(r"^.*?名称\s*[:：]\s*", "", line).strip()
            if cleaned not in candidates:
                candidates.append(cleaned)
    if tenant_name and tenant_name in text:
        buyer = tenant_name
        seller = next((c for c in candidates if c != tenant_name), None)
    else:
        buyer = candidates[0] if candidates else None
        seller = candidates[1] if len(candidates) > 1 else None

    item_name = next((line for line in lines if line.startswith("*")), None)
    if not item_name:
        star_line = next((line for line in lines if "*" in line), None)
        if star_line:
            item_name = star_line[star_line.index("*") :]
    rate = re.search(r"(\d+(?:\.\d+)?)\s*%", text)

    return {
        "invoice_no": invoice_no,
        "issue_date": issue_date,
        "total": total,
        "tax": tax,
        "amount_excl": excl,
        "seller": seller,
        "buyer": buyer,
        "item_name": item_name,
        "tax_rate": rate.group(1) if rate else None,
    }


def _next_voucher_no(existing: set[str], period: str) -> str:
    base = f"记-{period.replace('-', '')}-"
    seq = 1
    while f"{base}{seq:03d}" in existing:
        seq += 1
    return f"{base}{seq:03d}"


async def _ensure_invoice_unique(db: AsyncSession, tenant_id: str, invoice_no: str) -> None:
    dup = (
        await db.execute(
            select(SourceDocument).where(
                SourceDocument.tenant_id == tenant_id,
                SourceDocument.invoice_no == invoice_no,
            )
        )
    ).scalars().first()
    if dup:
        when = dup.issue_date.isoformat() if dup.issue_date else "此前"
        raise DuplicateInvoiceError(
            f"该发票已记账（发票号 {invoice_no}，{when}），不能重复记账"
        )


def _invoice_json(data: dict) -> dict:
    return {
        "kind": data["kind"],
        "invoice_no": data["invoice_no"],
        "issue_date": data["issue_date"].isoformat(),
        "total": str(data["total"]),
        "tax": str(data["tax"] or Decimal("0.00")),
        "amount_excl": str(data["amount_excl"]) if data["amount_excl"] is not None else None,
        "seller": data.get("seller"),
        "buyer": data.get("buyer"),
        "item_name": data.get("item_name"),
        "tax_rate": data.get("tax_rate"),
    }


async def _build_invoice_booking(
    db: AsyncSession, tenant_id: str, tenant: Tenant, data: dict
) -> dict:
    total: Decimal = data["total"]
    tax: Decimal = data["tax"] or Decimal("0.00")
    excl: Decimal | None = data["amount_excl"]
    issue_date: date = data["issue_date"]
    period = issue_date.strftime("%Y-%m")

    accounts = {
        a.code: a
        for a in (
            await db.execute(
                select(Account).where(
                    Account.tenant_id == tenant_id,
                    Account.code.in_(["6601", "6602", "1405", "1601", "2202", "2221"]),
                )
            )
        ).scalars()
    }
    expense_code = hint_account_code(data.get("item_name") or data.get("seller"))
    if expense_code not in accounts:
        expense_code = "6602"
    expense_acc = accounts.get(expense_code)
    payable_acc = accounts.get("2202")
    tax_acc = accounts.get("2221")
    if not expense_acc or not payable_acc:
        raise InvoiceParseError("企业会计科目未初始化，无法入账")

    use_input_tax = (
        tenant.tax_type == "general"
        and tax > 0
        and excl is not None
        and abs((excl + tax) - total) <= Decimal("0.02")
        and tax_acc is not None
    )

    entries: list[tuple[str, str, Decimal, str]] = []
    if use_input_tax:
        entries.append(
            (
                expense_acc.code,
                "debit",
                excl,
                f"数电票：{data.get('item_name') or data.get('seller') or '采购'}",
            )
        )
        entries.append((tax_acc.code, "debit", tax, "进项税额"))
    else:
        entries.append(
            (
                expense_acc.code,
                "debit",
                total,
                f"数电票：{data.get('item_name') or data.get('seller') or '采购'}",
            )
        )
    entries.append((payable_acc.code, "credit", total, f"应付 {data.get('seller') or '供应商'}"))

    existing_nos = set(
        (
            await db.execute(
                select(Voucher.voucher_no).where(
                    Voucher.tenant_id == tenant_id, Voucher.period == period
                )
            )
        ).scalars()
    )
    voucher_no = _next_voucher_no(existing_nos, period)

    return {
        "accounts": accounts,
        "entries": entries,
        "total": total,
        "tax": tax,
        "period": period,
        "voucher_no": voucher_no,
    }


async def prepare_invoice_import(
    db: AsyncSession,
    tenant_id: str,
    content: bytes,
    filename: str | None,
) -> dict:
    """解析数电票并生成待确认预览，不写入凭证。"""
    tenant = await db.get(Tenant, tenant_id)
    if not tenant:
        raise InvoiceParseError("企业不存在")
    data = parse_invoice(content, filename, tenant.name)
    await _ensure_invoice_unique(db, tenant_id, data["invoice_no"])
    booking = await _build_invoice_booking(db, tenant_id, tenant, data)

    accounts = booking["accounts"]
    entries = booking["entries"]
    total = booking["total"]
    seller = data.get("seller") or "供应商"
    issue_date = data["issue_date"]
    voucher_no = booking["voucher_no"]

    rows = [
        {"label": "发票号码", "sub": data["invoice_no"]},
        {"label": "开票日期", "sub": issue_date.isoformat()},
        {"label": "销售方", "sub": seller},
        {"label": "价税合计", "sub": f"¥{total:,.2f}"},
        {"label": "税额", "sub": f"¥{booking['tax']:,.2f}"},
        {"label": "拟生成凭证", "sub": voucher_no},
    ]
    vouchers = [
        {
            "summary": f"数电票入账：{seller}（{data['invoice_no']}）",
            "date": issue_date.isoformat(),
            "entries": [
                {
                    "direction": "借" if direction == "debit" else "贷",
                    "account": accounts[code].name,
                    "amount": f"{amount:,.2f}",
                }
                for code, direction, amount, _ in entries
            ],
            "total": f"{total:,.2f}",
        }
    ]
    prepared = {
        "invoice": _invoice_json(data),
        "entries": [
            {"code": code, "direction": direction, "amount": str(amount), "summary": summary}
            for code, direction, amount, summary in entries
        ],
        "period": booking["period"],
    }
    return {"prepared": prepared, "rows": rows, "vouchers": vouchers}


async def book_prepared_invoice(
    db: AsyncSession, tenant_id: str, prepared: dict
) -> dict:
    """按已确认的预览数据生成原始凭证与记账凭证（调用方负责 commit）。"""
    invoice = prepared["invoice"]
    invoice_no = invoice["invoice_no"]
    await _ensure_invoice_unique(db, tenant_id, invoice_no)

    issue_date = date.fromisoformat(invoice["issue_date"])
    period = issue_date.strftime("%Y-%m")
    total = Decimal(invoice["total"]).quantize(Decimal("0.01"))
    tax = Decimal(invoice.get("tax") or "0").quantize(Decimal("0.01"))
    seller = invoice.get("seller")
    buyer = invoice.get("buyer")

    entries = [
        (item["code"], item["direction"], Decimal(item["amount"]).quantize(Decimal("0.01")), item["summary"])
        for item in prepared["entries"]
    ]
    codes = sorted({code for code, _, _, _ in entries})
    accounts = {
        a.code: a
        for a in (
            await db.execute(
                select(Account).where(
                    Account.tenant_id == tenant_id, Account.code.in_(codes)
                )
            )
        ).scalars()
    }
    missing = [code for code in codes if code not in accounts]
    if missing:
        raise InvoiceParseError("企业会计科目未初始化，无法入账")

    existing_nos = set(
        (
            await db.execute(
                select(Voucher.voucher_no).where(
                    Voucher.tenant_id == tenant_id, Voucher.period == period
                )
            )
        ).scalars()
    )
    voucher_no = _next_voucher_no(existing_nos, period)

    doc = SourceDocument(
        tenant_id=tenant_id,
        type="invoice",
        invoice_no=invoice_no,
        amount=total,
        tax_amount=tax,
        issue_date=issue_date,
        seller=seller,
        buyer=buyer,
        verify_status="verified" if invoice.get("kind") == "xml" else "unverified",
        file_url=invoice.get("_file_url"),
        structured_data={**invoice, "filename": invoice.get("_filename")},
    )
    db.add(doc)
    await db.flush()

    voucher = Voucher(
        tenant_id=tenant_id,
        voucher_no=voucher_no,
        period=period,
        voucher_date=issue_date,
        summary=f"数电票入账：{seller or '供应商'}（{invoice_no}）",
        source_type="import",
        source_ref={"document_id": doc.id, "invoice_no": invoice_no},
        confidence=Decimal("99"),
        status="confirmed",
    )
    db.add(voucher)
    await db.flush()

    for i, (code, direction, amount, summary) in enumerate(entries, 1):
        db.add(
            VoucherEntry(
                voucher_id=voucher.id,
                account_id=accounts[code].id,
                direction=direction,
                amount=amount,
                summary=summary,
                line_no=i,
            )
        )
    doc.voucher_id = voucher.id
    await db.flush()

    rows = [
        {"label": "发票号码", "sub": invoice_no},
        {"label": "开票日期", "sub": issue_date.isoformat()},
        {"label": "销售方", "sub": seller or "未识别"},
        {"label": "价税合计", "sub": f"¥{total:,.2f}"},
        {"label": "税额", "sub": f"¥{tax:,.2f}"},
        {"label": "凭证号", "sub": voucher_no},
    ]
    messages = [
        {
            "role": "agent",
            "content_type": "summary_card",
            "content": f"数电票已入账：{seller or '供应商'} ¥{total:,.2f}",
            "payload": {"title": "数电票已入账", "rows": rows},
        }
    ]
    voucher_out = {
        "id": voucher.id,
        "voucher_no": voucher_no,
        "period": period,
        "voucher_date": issue_date.isoformat(),
        "summary": voucher.summary,
        "status": "confirmed",
        "entries": [
            {
                "account_code": code,
                "account_name": accounts[code].name,
                "direction": direction,
                "amount": float(amount),
            }
            for code, direction, amount, _ in entries
        ],
    }
    return {
        "document_id": doc.id,
        "voucher_no": voucher_no,
        "voucher": voucher_out,
        "messages": messages,
    }


async def import_invoice(
    db: AsyncSession,
    tenant_id: str,
    content: bytes,
    filename: str | None,
) -> dict:
    """兼容入口：解析并直接入账（API 已改为先确认后入账）。"""
    preview = await prepare_invoice_import(db, tenant_id, content, filename)
    result = await book_prepared_invoice(db, tenant_id, preview["prepared"])
    await db.commit()
    invoice = preview["prepared"]["invoice"]
    return {
        "document_id": result["document_id"],
        "invoice": {
            "invoice_no": invoice["invoice_no"],
            "issue_date": invoice["issue_date"],
            "total": float(invoice["total"]),
            "tax": float(invoice["tax"]),
            "seller": invoice.get("seller"),
            "buyer": invoice.get("buyer"),
            "item_name": invoice.get("item_name"),
            "kind": invoice.get("kind"),
        },
        "voucher": result["voucher"],
        "messages": result["messages"],
    }
