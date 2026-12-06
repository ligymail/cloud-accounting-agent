"""数据库引擎与会话（SQLAlchemy 2.0 async）。"""
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from .config import settings

engine = create_async_engine(settings.database_url, echo=False)


@event.listens_for(engine.sync_engine, "connect")
def _enable_sqlite_fk(dbapi_conn, connection_record):
    """SQLite 默认不启用外键，需手动开启。"""
    if settings.database_url.startswith("sqlite"):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    """FastAPI 依赖：提供异步会话。"""
    async with async_session() as session:
        yield session


async def init_db() -> None:
    """建表（开发/测试用；生产建议 Alembic 迁移）。"""
    from . import models  # noqa: F401  确保模型已注册

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if settings.database_url.startswith("sqlite"):
            cols = await conn.run_sync(
                lambda sync_conn: [
                    row[1] for row in sync_conn.exec_driver_sql("PRAGMA table_info(accounts)")
                ]
            )
            if "opening_balance" not in cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE accounts ADD COLUMN opening_balance NUMERIC(14,2) NOT NULL DEFAULT 0"
                )
            emp_cols = await conn.run_sync(
                lambda sync_conn: [
                    row[1] for row in sync_conn.exec_driver_sql("PRAGMA table_info(employees)")
                ]
            )
            for col in ("social_personal", "social_company", "special_monthly", "cume_taxable", "cume_tax_paid"):
                if col not in emp_cols:
                    await conn.exec_driver_sql(
                        f"ALTER TABLE employees ADD COLUMN {col} NUMERIC(14,2) NOT NULL DEFAULT 0"
                    )
            asset_cols = await conn.run_sync(
                lambda sync_conn: [
                    row[1] for row in sync_conn.exec_driver_sql("PRAGMA table_info(fixed_assets)")
                ]
            )
            if "one_time_deduction" not in asset_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE fixed_assets ADD COLUMN one_time_deduction BOOLEAN NOT NULL DEFAULT 0"
                )
            tenant_cols = await conn.run_sync(
                lambda sync_conn: [
                    row[1] for row in sync_conn.exec_driver_sql("PRAGMA table_info(tenants)")
                ]
            )
            if "accounting_standard" not in tenant_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE tenants ADD COLUMN accounting_standard VARCHAR(20) NOT NULL DEFAULT 'small_business'"
                )
