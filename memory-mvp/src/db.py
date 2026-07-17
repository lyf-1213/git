"""
数据库操作 —— SQLite 封装

核心：events（事件表）和 memories（记忆表）
"""
import sqlite3
import os
from typing import Optional
from src.models import Event, Memory


DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "app.db")


def get_connection() -> sqlite3.Connection:
    """获取数据库连接（每次调用创建新连接，线程安全）"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # 让查询结果可以用列名访问
    conn.execute("PRAGMA journal_mode=WAL")  # 写入性能更好
    return conn


def init_db():
    """初始化数据库表结构（幂等，重复调用安全）"""
    conn = get_connection()
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     TEXT NOT NULL,
                content     TEXT NOT NULL,
                event_type  TEXT NOT NULL DEFAULT 'chat',
                session_id  TEXT DEFAULT '',
                created_at  TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS memories (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         TEXT NOT NULL,
                content         TEXT NOT NULL,
                memory_type     TEXT NOT NULL DEFAULT 'preference',
                confidence      REAL NOT NULL DEFAULT 0.5,
                scenario        TEXT NOT NULL DEFAULT 'default',
                version         INTEGER NOT NULL DEFAULT 1,
                supersedes_id   INTEGER,
                source_event_id INTEGER,
                status          TEXT NOT NULL DEFAULT 'active',
                created_at      TEXT NOT NULL
            );

            -- 索引：按用户查询加速
            CREATE INDEX IF NOT EXISTS idx_events_user ON events(user_id);
            CREATE INDEX IF NOT EXISTS idx_memories_user ON memories(user_id);
            CREATE INDEX IF NOT EXISTS idx_memories_status ON memories(status);
        """)
        conn.commit()
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════
# Event 操作
# ═══════════════════════════════════════════════════════════════════

def insert_event(event: Event) -> int:
    """插入一条事件，返回自增ID"""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO events (user_id, content, event_type, session_id, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (event.user_id, event.content, event.event_type, event.session_id, event.created_at)
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_events_by_user(user_id: str, limit: int = 100) -> list[Event]:
    """查询某个用户的事件列表（按时间倒序）"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM events WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit)
        ).fetchall()
        return [_row_to_event(r) for r in rows]
    finally:
        conn.close()


def get_all_events(limit: int = 1000) -> list[Event]:
    """获取所有事件"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [_row_to_event(r) for r in rows]
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════
# Memory 操作
# ═══════════════════════════════════════════════════════════════════

def insert_memory(memory: Memory) -> int:
    """插入一条记忆，返回自增ID"""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO memories (user_id, content, memory_type, confidence, scenario, "
            "version, supersedes_id, source_event_id, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (memory.user_id, memory.content, memory.memory_type, memory.confidence,
             memory.scenario, memory.version, memory.supersedes_id,
             memory.source_event_id, memory.status, memory.created_at)
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_active_memories(user_id: str) -> list[Memory]:
    """查询某个用户所有有效的记忆"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM memories WHERE user_id = ? AND status = 'active' ORDER BY confidence DESC",
            (user_id,)
        ).fetchall()
        return [_row_to_memory(r) for r in rows]
    finally:
        conn.close()


def search_memories_by_content(user_id: str, keyword: str) -> list[Memory]:
    """按关键词搜索记忆（最简单的搜索方式）"""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM memories WHERE user_id = ? AND status = 'active' AND content LIKE ?",
            (user_id, f"%{keyword}%")
        ).fetchall()
        return [_row_to_memory(r) for r in rows]
    finally:
        conn.close()


def expire_memory(memory_id: int):
    """将记忆标记为过期（逻辑删除）"""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE memories SET status = 'expired' WHERE id = ?", (memory_id,)
        )
        conn.commit()
    finally:
        conn.close()


def mark_as_superseded(memory_id: int):
    """将记忆标记为已被覆盖"""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE memories SET status = 'superseded' WHERE id = ?", (memory_id,)
        )
        conn.commit()
    finally:
        conn.close()


def get_memory_by_id(memory_id: int) -> Optional[Memory]:
    """根据ID查询单条记忆"""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM memories WHERE id = ?", (memory_id,)
        ).fetchone()
        return _row_to_memory(row) if row else None
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════
# 内部辅助函数
# ═══════════════════════════════════════════════════════════════════

def _row_to_event(row: sqlite3.Row) -> Event:
    return Event(
        id=row["id"],
        user_id=row["user_id"],
        content=row["content"],
        event_type=row["event_type"],
        session_id=row["session_id"],
        created_at=row["created_at"],
    )


def _row_to_memory(row: sqlite3.Row) -> Memory:
    return Memory(
        id=row["id"],
        user_id=row["user_id"],
        content=row["content"],
        memory_type=row["memory_type"],
        confidence=row["confidence"],
        scenario=row["scenario"],
        version=row["version"],
        supersedes_id=row["supersedes_id"],
        source_event_id=row["source_event_id"],
        status=row["status"],
        created_at=row["created_at"],
    )
