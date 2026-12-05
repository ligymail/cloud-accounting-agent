"""DeepSeek LLM 测试：结构化卡片 + 多轮上下文 + 反编造。"""
import asyncio

from app.database import async_session, init_db
from app.seed import seed_demo
from app.services.agent_service import chat


def _print(title, result):
    print(f"\n=== {title} ===")
    for m in result["messages"]:
        if m["role"] != "agent":
            continue
        print(f"[{m['content_type']}] {m['content']}")
        if m.get("payload"):
            print("  payload:", m["payload"])


async def main() -> None:
    await init_db()
    async with async_session() as db:
        tid = await seed_demo(db)

        # 第 1 轮：问净利润
        r1 = await chat(db, tid, "这个月净利润多少？", None)
        cid = r1["conversation_id"]
        _print("第 1 轮：问净利润", r1)

        # 第 2 轮：多轮上下文（引用上一轮）
        r2 = await chat(db, tid, "那毛利率大概是多少？", cid)
        _print("第 2 轮：多轮上下文（毛利率）", r2)

        # 第 3 轮：反编造（数据外的问题）
        r3 = await chat(db, tid, "公司银行存款余额有多少？", cid)
        _print("第 3 轮：反编造（数据外）", r3)

    print("\n=== DeepSeek LLM 完整测试完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
