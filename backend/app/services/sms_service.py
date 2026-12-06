"""短信验证码发送：阿里云短信 SendSms（RPC 签名），本地可用 mock。"""
import base64
import hashlib
import hmac
import logging
import secrets
import urllib.parse
import uuid
from datetime import datetime, timezone

import httpx

from ..config import settings

logger = logging.getLogger("uvicorn.error")

_ALIYUN_ENDPOINT = "https://dysmsapi.aliyuncs.com/"

_FRIENDLY_ERRORS = {
    "isv.MOBILE_NUMBER_ILLEGAL": "手机号格式不正确，请检查后重试",
    "isv.BUSINESS_LIMIT_CONTROL": "验证码发送过于频繁，请稍后再试",
    "isv.SMS_SIGNATURE_ILLEGAL": "短信签名未通过审核，请联系管理员",
    "isv.SMS_TEMPLATE_ILLEGAL": "短信模板未通过审核，请联系管理员",
    "isv.AMOUNT_NOT_ENOUGH": "短信余额不足，请联系管理员",
    "isv.ACCOUNT_NOT_EXISTS": "短信服务账号异常，请联系管理员",
    "InvalidAccessKeyId": "短信服务鉴权失败，请联系管理员",
    "SignatureDoesNotMatch": "短信服务鉴权失败，请联系管理员",
}


class SmsSendError(Exception):
    pass


def generate_code() -> str:
    if settings.sms_mock_code:
        return settings.sms_mock_code
    return f"{secrets.randbelow(1_000_000):06d}"


def _percent_encode(value: str) -> str:
    return urllib.parse.quote(str(value), safe="~")


def _sign(params: dict[str, str], secret: str) -> str:
    canonical = "&".join(
        f"{_percent_encode(k)}={_percent_encode(v)}" for k, v in sorted(params.items())
    )
    string_to_sign = "POST&%2F&" + _percent_encode(canonical)
    digest = hmac.new(
        (secret + "&").encode("utf-8"), string_to_sign.encode("utf-8"), hashlib.sha1
    ).digest()
    return base64.b64encode(digest).decode("ascii")


async def send_sms(phone: str, code: str) -> None:
    """发送短信验证码。mock 模式仅写日志，aliyun 模式调用阿里云短信 API。"""
    if settings.sms_provider != "aliyun":
        logger.warning("[SMS-MOCK] 验证码 %s 已生成（手机号 %s）", code, phone)
        return

    if not settings.aliyun_access_key_id or not settings.aliyun_access_key_secret:
        raise SmsSendError("短信服务未配置：缺少阿里云 AccessKey")

    params = {
        "AccessKeyId": settings.aliyun_access_key_id,
        "Action": "SendSms",
        "Format": "JSON",
        "PhoneNumbers": phone,
        "RegionId": settings.sms_region,
        "SignName": settings.sms_sign_name,
        "SignatureMethod": "HMAC-SHA1",
        "SignatureNonce": uuid.uuid4().hex,
        "SignatureVersion": "1.0",
        "TemplateCode": settings.sms_template_code,
        "TemplateParam": f'{{"code":"{code}"}}',
        "Timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "Version": "2017-05-25",
    }
    params["Signature"] = _sign(params, settings.aliyun_access_key_secret)

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(_ALIYUN_ENDPOINT, data=params)
        data = resp.json()
    except (httpx.HTTPError, ValueError) as e:
        logger.error("[SMS] 调用阿里云失败：%s", e)
        raise SmsSendError("短信发送失败，请稍后重试") from e

    if data.get("Code") != "OK":
        raw_code = str(data.get("Code") or "")
        message = _FRIENDLY_ERRORS.get(raw_code) or data.get("Message") or "未知错误"
        logger.error("[SMS] 发送失败：%s", data)
        raise SmsSendError(f"短信发送失败：{message}")

    logger.info("[SMS] 验证码已发送至 %s，RequestId=%s", phone, data.get("RequestId"))
