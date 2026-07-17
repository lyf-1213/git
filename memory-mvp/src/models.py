"""
数据模型 —— 定义 Event（事件）和 Memory（记忆）的数据结构

用 dataclass 而不是数据库 ORM，减少学习成本。
你之后想换成 Pydantic 或 SQLAlchemy 都很容易。
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Event:
    """用户产生的一条原始事件"""
    user_id: str
    content: str
    event_type: str = "chat"          # chat(对话) / config(配置) / command(命令)
    session_id: str = ""               # 会话ID
    id: Optional[int] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class Memory:
    """从事件中提取出的记忆（偏好/事实/规则）"""
    user_id: str
    content: str                       # 记忆内容，如"用表格输出"
    memory_type: str = "preference"    # preference(偏好) / fact(事实) / rule(规则)
    confidence: float = 0.5            # 置信度 0~1
    source_event_id: Optional[int] = None   # 来源事件的ID（可追溯）
    scenario: str = "default"          # 适用场景
    version: int = 1                   # 版本号
    supersedes_id: Optional[int] = None     # 覆盖了哪条旧记忆
    status: str = "active"             # active(有效) / superseded(被覆盖) / expired(过期)
    id: Optional[int] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
