"""认证依赖：从 JWT 解析当前租户。"""
from fastapi import Header, HTTPException

from ..security import decode_token


async def get_current_tenant(authorization: str | None = Header(None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "未登录")
    token = authorization.split(" ", 1)[1]
    try:
        payload = decode_token(token)
    except Exception:
        raise HTTPException(401, "登录已过期或无效")
    tenant_id = payload.get("tenant_id")
    if not tenant_id:
        raise HTTPException(401, "无效令牌")
    return tenant_id
