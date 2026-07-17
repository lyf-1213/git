"""
记忆处理器 —— 核心流水线

串联：事件入库 → 偏好提取 → 冲突检测 → 记忆存储
这是你整个 MVP 的"大脑"
"""
import logging
from typing import Optional
from src.models import Event, Memory
from src import db
from src.preference_extractor import (
    extract_preference,
    boost_confidence,
    is_similar_content,
)

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)


def process_event(event: Event) -> Optional[Memory]:
    """
    处理一条事件的完整流水线

    步骤：
    1. 事件入库（不管有没有提取到偏好，原始数据先存）
    2. 尝试提取偏好
    3. 如果是已存在的偏好，提升置信度
    4. 检查冲突（新旧冲突、场景冲突）
    5. 存入记忆库

    参数:
        event: 用户事件

    返回:
        如果提取到了记忆，返回 Memory 对象；否则返回 None
    """
    # 步骤 1：事件入库
    event_id = db.insert_event(event)
    logger.info(f"  📝 事件已入库 [id={event_id}] {event.content[:40]}")

    # 步骤 2：尝试提取偏好
    extracted = extract_preference(event.content)
    if not extracted:
        logger.info(f"  ➖ 未提取到偏好")
        return None

    content = extracted["content"]
    memory_type = extracted["memory_type"]
    confidence = extracted["confidence"]
    logger.info(f"  🔍 提取到{memory_type}: 「{content}」 (置信度: {confidence})")

    # 步骤 3：检查是否已有类似记忆
    existing = _find_existing_memory(event.user_id, content)
    if existing:
        # 已有相同记忆 → 提升置信度
        new_confidence = boost_confidence(None, existing)
        logger.info(f"  🔼 重复出现！置信度提升: {existing.confidence} → {new_confidence}")

        # 更新置信度实际上就是创建新版本
        memory = Memory(
            user_id=event.user_id,
            content=content,
            memory_type=memory_type,
            confidence=new_confidence,
            source_event_id=event_id,
            version=existing.version + 1,
            supersedes_id=existing.id,
        )
    else:
        # 全新记忆
        memory = Memory(
            user_id=event.user_id,
            content=content,
            memory_type=memory_type,
            confidence=confidence,
            source_event_id=event_id,
        )

    # 步骤 4：冲突检测
    conflict = _detect_conflict(memory)
    if conflict:
        logger.info(f"  ⚠️  检测到冲突: {conflict['type']}")
        memory = _resolve_conflict(memory, conflict)

    # 步骤 5：存入记忆库
    memory_id = db.insert_memory(memory)
    if memory.supersedes_id:
        # 覆盖旧版本
        db.mark_as_superseded(memory.supersedes_id)
        logger.info(f"  ✅ 新版本记忆已存储 [id={memory_id}]，旧版本 [id={memory.supersedes_id}] 已标记为 superseded")
    else:
        logger.info(f"  ✅ 新记忆已存储 [id={memory_id}]")

    return memory


def recall_for_query(user_id: str, query: str, top_k: int = 5) -> list[Memory]:
    """
    根据用户的当前查询，召回相关记忆

    当前版本：关键词匹配
    第 2 周升级目标：向量检索 + 混合排序

    参数:
        user_id: 用户ID
        query: 用户当前输入
        top_k: 最多返回多少条

    返回:
        相关的记忆列表
    """
    # 获取用户所有有效记忆
    memories = db.get_active_memories(user_id)
    if not memories:
        return []

    # 简单打分：按关键词匹配 + 置信度
    scored = []
    query_lower = query.lower()

    for mem in memories:
        score = 0.0

        # 关键词匹配加分
        content_lower = mem.content.lower()
        if content_lower in query_lower or query_lower in content_lower:
            score += 0.5

        # 置信度加权
        score += mem.confidence * 0.3

        # 记忆类型加权（规则优先于偏好）
        if mem.memory_type == "rule":
            score += 0.2

        scored.append((score, mem))

    # 按分数排序
    scored.sort(key=lambda x: x[0], reverse=True)
    return [mem for _, mem in scored[:top_k]]


def forget(user_id: str, query: str, preview: bool = True) -> list[Memory]:
    """
    精准遗忘 —— 根据自然语言描述找到相关记忆并标记为过期

    参数:
        user_id: 用户ID
        query: 遗忘描述，如"忘记我关于表格的偏好"
        preview: 是否只预览不执行（安全确认）

    返回:
        被标记为过期的记忆列表
    """
    # 简化实现：从查询中提取关键词
    keywords = query.replace("忘记", "").replace("遗忘", "").replace("删除", "")
    keywords = keywords.replace("我", "").replace("的", "").replace("关于", "").replace("那个", "")
    keywords = keywords.replace("偏好", "").replace("记忆", "").replace("规则", "").strip()

    if not keywords:
        # 如果没有提取到关键词，使用整个查询
        keywords = query

    # 搜索相关记忆
    candidates = db.search_memories_by_content(user_id, keywords)

    if preview:
        logger.info(f"\n🔍 找到 {len(candidates)} 条相关记忆：")
        for mem in candidates:
            logger.info(f"  [{mem.id}] {mem.content} (类型: {mem.memory_type}, 置信度: {mem.confidence})")
        logger.info("提示：调用 forget(user_id, query, preview=False) 确认执行")
        return candidates

    # 执行遗忘
    expired = []
    for mem in candidates:
        db.expire_memory(mem.id)
        expired.append(mem)
        logger.info(f"  🗑️ 已遗忘: {mem.content}")

    return expired


# ═══════════════════════════════════════════════════════════════════
# 内部辅助函数
# ═══════════════════════════════════════════════════════════════════

def _find_existing_memory(user_id: str, content: str) -> Optional[Memory]:
    """查找是否有内容相似的记忆"""
    memories = db.get_active_memories(user_id)
    for mem in memories:
        if is_similar_content(mem.content, content):
            return mem
    return None


def _detect_conflict(new_memory: Memory) -> Optional[dict]:
    """
    检测新记忆是否与现有记忆冲突

    返回冲突信息，或 None
    """
    existing = db.get_active_memories(new_memory.user_id)
    for mem in existing:
        # 替代冲突：记忆内容有矛盾
        if _is_contradictory(mem.content, new_memory.content):
            return {
                "type": "substitution",
                "old_memory": mem,
                "reason": f"「{mem.content}」与「{new_memory.content}」存在替代关系",
            }
    return None


def _is_contradictory(content_a: str, content_b: str) -> bool:
    """
    判断两条记忆是否矛盾
    简单版实现，第 3 周可以升级
    """
    # 简单规则：包含否定词切换
    negation_words = ["不要", "禁止", "别"]
    a_has_negation = any(w in content_a for w in negation_words)
    b_has_negation = any(w in content_b for w in negation_words)

    # 一个带否定一个不带，且内容相似 → 矛盾
    base_a = content_a
    base_b = content_b
    for w in negation_words:
        base_a = base_a.replace(w, "")
        base_b = base_b.replace(w, "")

    if a_has_negation != b_has_negation and is_similar_content(base_a, base_b):
        return True

    return False


def _resolve_conflict(new_memory: Memory, conflict: dict) -> Memory:
    """
    解决冲突
    规则：新版本覆盖旧版本，保留历史
    """
    old = conflict["old_memory"]
    new_memory.version = old.version + 1
    new_memory.supersedes_id = old.id
    return new_memory
