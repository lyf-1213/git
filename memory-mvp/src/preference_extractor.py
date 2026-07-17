"""
偏好提取器 —— 从用户说的话中提取偏好/规则

当前版本：基于正则表达式的规则引擎 v1
第 2 周升级目标：接入 LLM 做更智能的提取
"""
import re
from typing import Optional
from src.models import Memory


# 提取规则配置
# 每条规则：(正则, 记忆类型, 基础置信度, 提取哪个分组)
_EXTRACT_RULES = [
    # ── 高置信度（用户明确表达的偏好）──
    (r"以后都用(.+)",              "preference", 0.90, 1),
    (r"以后.*就(?:用|按|照)(.+)",  "preference", 0.85, 1),
    (r"每次都(?:用|按|照)(.+)",    "preference", 0.85, 1),
    (r"帮我(?:设置|配置|改成)(.+)","preference", 0.80, 1),

    # ── 中等置信度（用户表达喜好）──
    (r"我喜欢(.+)",               "preference", 0.65, 1),
    (r"我(?:比较)?(?:喜欢|偏爱)(.+)","preference", 0.60, 1),
    (r"用(.+)就挺好",            "preference", 0.55, 1),
    (r"还是(.+)(?:好|方便|习惯)", "preference", 0.55, 1),

    # ── 规则型（不要/禁止类）──
    (r"不要(.+)",                 "rule",      0.80, 1),
    (r"别再(.+)",                 "rule",      0.75, 1),
    (r"禁止(.+)",                 "rule",      0.85, 1),
    (r"以后别(.+)",               "rule",      0.80, 1),

    # ── 低置信度（顺便一提，还不确定）──
    (r"(.+)挺好的",               "preference", 0.35, 1),
    (r"(.+)也不错",               "preference", 0.30, 1),
    (r"我觉得(.+)可以",           "preference", 0.35, 1),
]


def extract_preference(event_text: str) -> Optional[dict]:
    """
    从用户输入中提取偏好信息

    参数:
        event_text: 用户的原始输入文本

    返回:
        {
            "content": "提取出的内容",
            "memory_type": "preference / rule / fact",
            "confidence": 0.0 ~ 1.0,
        }
        如果没有匹配任何规则，返回 None
    """
    for pattern, mem_type, confidence, group_idx in _EXTRACT_RULES:
        match = re.search(pattern, event_text)
        if match:
            content = match.group(group_idx).strip()
            # 限制提取内容的长度，防止提取到无意义的长句
            if len(content) > 50:
                content = content[:50] + "..."

            return {
                "content": content,
                "memory_type": mem_type,
                "confidence": confidence,
            }

    return None


def boost_confidence(memory: Memory, existing: Memory) -> float:
    """
    如果同一偏好再次出现，提升置信度
    规则：同一内容每次出现 +0.15，最高 1.0
    """
    return min(1.0, existing.confidence + 0.15)


def is_similar_content(content_a: str, content_b: str) -> bool:
    """
    判断两条记忆内容是否相似（简单版）
    第 2 周升级目标：用向量相似度代替
    """
    # 简单的包含关系判断
    a = content_a.strip().lower()
    b = content_b.strip().lower()
    return a == b or a in b or b in a
