"""报表与 dashboard API。"""
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..services.report_service import get_dashboard
from .deps import verify_tenant

router = APIRouter(tags=["report"])


def _default_period() -> str:
    return date.today().strftime("%Y-%m")


@router.get("/tenants/{tenant_id}/dashboard")
async def dashboard(
    tenant_id: str,
    _: str = Depends(verify_tenant),
    period: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    data = await get_dashboard(db, tenant_id, period or _default_period())
    return {k: float(v) if hasattr(v, "is_finite") else v for k, v in data.items()}
