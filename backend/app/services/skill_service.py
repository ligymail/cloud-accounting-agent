"""中国会计准则技能包：加载与按问题检索，注入 Agent 系统提示词。"""
import re
from pathlib import Path

_SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"

# 业务/审计关键词 → 技能名（用于中文问题匹配，权重高于通用文本相似度）
_KEYWORDS: dict[str, list[str]] = {
    "accounting-framework": ["会计准则", "小企业会计准则", "企业会计准则", "适用准则", "准则选择"],
    "chart-of-accounts": ["会计科目", "科目表", "科目编码", "明细科目", "科目设置"],
    "journal-entry": ["记账凭证", "凭证", "分录", "借贷", "摘要", "冲销", "红字"],
    "profit-loss": ["利润表", "净利润", "营业收入", "成本费用", "利润"],
    "balance-sheet": ["资产负债表", "所有者权益", "资产总额", "负债合计", "余额"],
    "cash-flow": ["现金流量", "现金流", "经营活动", "投资活动", "筹资活动"],
    "gross-net-margin": ["毛利率", "净利率", "利润率", "毛利", "费用率"],
    "vat-accounting": ["增值税", "进项", "销项", "进项税额", "销项税额", "征收率", "专票", "普票", "数电票"],
    "income-tax": ["企业所得税", "所得税", "汇算清缴", "应纳税所得额", "递延所得税"],
    "individual-tax": ["个税", "个人所得税", "专项附加扣除", "综合所得", "经营所得"],
    "month-end-close": ["月末", "结账", "月结", "计提", "结转"],
    "coa-reference": ["科目表", "会计科目", "科目编码", "明细科目"],
    "tax-rates-reference": ["税率", "征收率", "速查", "附加税", "印花税"],
    "audit-master": ["审计", "审计项目", "审计流程", "审计计划"],
    "risk-assessment": ["风险评估", "重大错报风险", "内部控制"],
    "materiality": ["重要性水平", "实际执行的重要性", "重要性"],
    "cash-audit": ["货币资金", "银行函证", "现金盘点", "余额调节表"],
    "receivables-audit": ["应收账款", "账龄分析", "坏账准备", "函证"],
    "inventory-audit": ["存货", "监盘", "计价测试", "截止测试"],
    "fixed-assets-audit": ["固定资产", "折旧", "实地检查"],
    "payables-audit": ["应付账款", "完整性", "截止测试"],
    "revenue-audit": ["收入确认", "收入审计", "分析程序", "截止测试"],
    "expenses-audit": ["费用审计", "抽凭", "费用测试"],
    "audit-adjustments": ["审计调整", "调整分录", "重分类", "滚调"],
    "audit-report": ["审计报告", "审计意见", "无保留意见", "保留意见", "否定意见"],
}

_INDEX: list[dict] | None = None


def _bigrams(text: str) -> set[str]:
    text = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]", "", text)
    return {text[i : i + 2] for i in range(len(text) - 1)}


def _parse_skill(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    name = path.parent.name
    description = ""
    heading_text = ""
    body = text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            front, body = parts[1], parts[2]
            for line in front.splitlines():
                line = line.strip()
                if line.startswith("name:"):
                    name = line.split(":", 1)[1].strip()
                elif line.startswith("description:"):
                    description = line.split(":", 1)[1].strip()
    body = body.strip()
    for line in body.splitlines():
        if line.startswith("#"):
            heading_text += line + "\n"
    return {
        "name": name,
        "category": path.parent.parent.name,
        "description": description,
        "body": body,
        "index_text": description + "\n" + heading_text + "\n" + body[:400],
    }


def load_skills() -> list[dict]:
    """加载技能包（按目录缓存）。"""
    global _INDEX
    if _INDEX is not None:
        return _INDEX
    skills: list[dict] = []
    if _SKILLS_DIR.is_dir():
        for path in sorted(_SKILLS_DIR.rglob("SKILL.md")):
            try:
                skill = _parse_skill(path)
            except OSError:
                continue
            skill["bigrams"] = _bigrams(skill["index_text"])
            skill["keywords"] = _KEYWORDS.get(skill["name"], [])
            skills.append(skill)
    _INDEX = skills
    return skills


def _score(message: str, message_bigrams: set[str], skill: dict) -> float:
    score = 0.0
    for kw in skill["keywords"]:
        if kw in message:
            score += 3.0 + min(len(kw), 5) * 0.4
    score += len(message_bigrams & skill["bigrams"]) * 0.6
    return score


def select_skills(message: str, limit: int = 2, min_score: float = 2.5) -> list[dict]:
    """根据用户问题选择最相关的技能。"""
    message = message or ""
    message_bigrams = _bigrams(message)
    scored = [( _score(message, message_bigrams, s), s) for s in load_skills()]
    scored = [item for item in scored if item[0] >= min_score]
    scored.sort(key=lambda item: item[0], reverse=True)
    return [s for _, s in scored[:limit]]


def build_skill_context(message: str, max_chars: int = 7000) -> str:
    """生成注入系统提示词的技能内容；无匹配时返回空串。"""
    skills = select_skills(message)
    if not skills:
        return ""
    chunks = ["\n\n【中国会计准则技能库】以下为本地技能包中的专业规则，涉及相同业务时必须严格遵循："]
    remaining = max_chars
    for skill in skills:
        body = skill["body"]
        if len(body) > remaining:
            body = body[:remaining] + "\n（技能内容已截断）"
        chunks.append(f"\n\n### 技能：{skill['name']}（{skill['category']}）\n{body}")
        remaining -= len(body)
        if remaining <= 0:
            break
    chunks.append("\n\n以上技能规则优先于通用经验；如技能未覆盖，再按会计准则的一般原则回答。")
    return "".join(chunks)
