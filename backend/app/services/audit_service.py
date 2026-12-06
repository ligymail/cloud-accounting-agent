"""操作日志写入。"""
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import AuditLog

_ACTION_LABELS = {
    "create": "新增",
    "confirm": "确认",
    "review": "审核",
    "unreview": "反审核",
    "reverse": "红字冲销",
    "delete": "删除",
    "update": "修改",
    "attach": "上传附件",
}

_TARGET_LABELS = {
    "voucher": "凭证",
    "tenant": "企业档案",
    "asset": "固定资产",
    "accrual": "计提",
    "receivable": "往来款",
    "user": "操作员",
}


def action_label(action: str) -> str:
    return _ACTION_LABELS.get(action, action)


def target_label(target_type: str) -> str:
    return _TARGET_LABELS.get(target_type, target_type)


async def log(
    db: AsyncSession,
    tenant_id: str,
    action: str,
    target_type: str,
    target_id: str | None = None,
    detail: str | None = None,
    user_id: str | None = None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
        )
    )
