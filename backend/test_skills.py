"""中国会计准则技能包测试：加载、问题匹配与提示词注入。"""
from app.services.skill_service import build_skill_context, load_skills, select_skills


def main() -> None:
    skills = load_skills()
    assert len(skills) == 25, f"期望 25 个技能，实际 {len(skills)}"
    print(f"✓ 技能包加载成功：{len(skills)} 个技能")

    cases = [
        ("小规模纳税人销售商品10000元怎么写记账凭证", "journal-entry"),
        ("小规模纳税人增值税怎么计算", "vat-accounting"),
        ("月末结账要做哪些步骤", "month-end-close"),
        ("企业所得税汇算清缴怎么处理", "income-tax"),
        ("审计应收账款要做哪些程序", "receivables-audit"),
        ("营业收入和净利润怎么分析", "profit-loss"),
    ]
    for message, expected in cases:
        got = [s["name"] for s in select_skills(message)]
        print(f"  {message} -> {got}")
        assert expected in got, f"{message} 未匹配到 {expected}，实际 {got}"

    context = build_skill_context("小规模纳税人销售商品10000元怎么写记账凭证")
    assert "借贷" in context and "编制流程" in context
    assert len(context) <= 7200, len(context)
    print(f"✓ 技能注入内容长度 {len(context)} 字符")

    assert build_skill_context("你好") == ""
    print("✓ 无关问题不注入技能")

    from app.services.agent_service import _build_system_prompt

    dash = {
        "period": "2026-12",
        "revenue": 0,
        "expense": 0,
        "net_profit": 0,
        "tax_payable": 0,
    }
    prompt = _build_system_prompt(dash, "小规模纳税人销售商品10000元怎么写记账凭证")
    assert "【中国会计准则技能库】" in prompt and "journal-entry" in prompt
    assert "输出要求" in prompt
    prompt2 = _build_system_prompt(dash, "你好")
    assert "技能库" not in prompt2
    print("✓ 系统提示词按问题注入技能")

    print("\n=== 技能包测试全部通过 ===")


if __name__ == "__main__":
    main()
