"""DeepSeek 真实 LLM 接入测试。"""
import asyncio

from app.database import async_session, init_db
from app.seed import seed_demo
from app.services.agent_service import chat


async def main() -> None:
    await init_db()
    async with async_session() as db:
        tid = await seed_demo(db)
        result = await chat(db, tid, "这个月公司赚了多少钱？请简要分析经营状况")
        for m in result["messages"]:
            print(f"[{m['role']}] ({m['content_type']}): {m['content']}")
            if m.get("payload"):
                print("  payload:", m["payload"])
    print("\n=== DeepSeek 真实 LLM 测试完成 ===")


if __name__ == "__main__":
    asyncio.run(main())
