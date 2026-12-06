"""认证依赖：从 JWT 解析当前租户与角色。"""
from fastapi import Depends, Header, HTTPException

from ..database import get_db
from ..models import User
from ..security import decode_token


def _decode(authorization: str | None) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "未登录")
    token = authorization.split(" ", 1)[1]
    try:
        payload = decode_token(token)
    except Exception:
        raise HTTPException(401, "登录已过期或无效")
    if not payload.get("tenant_id"):
        raise HTTPException(401, "无效令牌")
    return payload


async def get_current_tenant(authorization: str | None = Header(None)) -> str:
    return _decode(authorization)["tenant_id"]


async def verify_tenant(tenant_id: str, authorization: str | None = Header(None)) -> str:
    """校验路径中的 tenant_id 与 token 所属企业一致。"""
    token_tid = await get_current_tenant(authorization)
    if token_tid != tenant_id:
        raise HTTPException(403, "无权访问该企业数据")
    return tenant_id


async def get_current_user(
    authorization: str | None = Header(None),
    db=Depends(get_db),
) -> User:
    payload = _decode(authorization)
    user = await db.get(User, payload.get("sub"))
    if not user or user.tenant_id != payload.get("tenant_id"):
        raise HTTPException(401, "用户不存在或已失效")
    return user


def require_roles(*roles: str):
    """角色校验依赖：仅允许指定角色执行操作，返回 token 所属企业 ID。"""

    async def _dep(user: User = Depends(get_current_user)) -> str:
        if roles and user.role not in roles:
            raise HTTPException(403, "当前操作员无此权限")
        return user.tenant_id

    return _dep
