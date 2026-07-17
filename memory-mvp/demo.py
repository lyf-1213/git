"""
忆思通 MVP Demo —— 命令行交互演示

跑这个文件就能看到完整的"写→存→搜→用→忘"闭环
"""
import logging
from src.db import init_db
from src.models import Event
from src.memory_pipeline import process_event, recall_for_query, forget

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

SEPARATOR = "=" * 60


def demo():
    """演示整个记忆系统的工作流程"""
    # ── 初始化 ──
    init_db()
    print(SEPARATOR)
    print("🧠  忆思通记忆系统 MVP Demo")
    print(SEPARATOR)

    # ═══════════════════════════════════════════════════════════════
    # 场景 1：用户表达偏好 → 系统提取并存储
    # ═══════════════════════════════════════════════════════════════
    print("\n📌 场景 1：用户表达偏好")
    print("-" * 40)

    events_scene1 = [
        Event(user_id="user_alice", content="以后都用表格输出", event_type="config"),
        Event(user_id="user_alice", content="我喜欢详细的分析报告", event_type="chat"),
        Event(user_id="user_alice", content="帮我查一下CPU使用率", event_type="chat"),
        Event(user_id="user_bob", content="不要显示太多细节", event_type="config"),
        Event(user_id="user_bob", content="用简洁模式就挺好", event_type="chat"),
    ]

    for event in events_scene1:
        print(f"\n  用户 {event.user_id} > {event.content}")
        process_event(event)

    # ═══════════════════════════════════════════════════════════════
    # 场景 2：重复偏好 → 置信度提升
    # ═══════════════════════════════════════════════════════════════
    print(f"\n\n📌 场景 2：重复出现的偏好 → 置信度提升")
    print("-" * 40)

    events_scene2 = [
        Event(user_id="user_alice", content="用表格格式就挺好", event_type="chat"),
        Event(user_id="user_alice", content="还是表格输出习惯", event_type="chat"),
    ]

    for event in events_scene2:
        print(f"\n  用户 {event.user_id} > {event.content}")
        process_event(event)

    # ═══════════════════════════════════════════════════════════════
    # 场景 3：用户提问 → 召回相关记忆
    # ═══════════════════════════════════════════════════════════════
    print(f"\n\n📌 场景 3：用户提问 → 召回相关偏好")
    print("-" * 40)

    queries = [
        ("user_alice", "帮我汇报一下今天的服务器状态"),
        ("user_bob", "帮我查查系统情况"),
    ]

    for user_id, query in queries:
        print(f"\n  用户 {user_id} > {query}")
        memories = recall_for_query(user_id, query)
        if memories:
            print(f"  🔍 召回 {len(memories)} 条相关记忆：")
            for mem in memories:
                print(f"     · [{mem.memory_type}] {mem.content} (置信度: {mem.confidence:.2f})")
        else:
            print(f"  ➖ 无相关记忆")

    # ═══════════════════════════════════════════════════════════════
    # 场景 4：冲突检测（"不要显示细节" vs "用简洁模式"）
    # ═══════════════════════════════════════════════════════════════
    print(f"\n\n📌 场景 4：冲突检测")
    print("-" * 40)

    # user_charlie 先说要详细，再说要简洁
    events_scene4 = [
        Event(user_id="user_charlie", content="我喜欢详细的报告", event_type="config"),
        Event(user_id="user_charlie", content="不要显示太多细节", event_type="config"),
    ]

    for event in events_scene4:
        print(f"\n  用户 {event.user_id} > {event.content}")
        process_event(event)

    # ═══════════════════════════════════════════════════════════════
    # 场景 5：精准遗忘
    # ═══════════════════════════════════════════════════════════════
    print(f"\n\n📌 场景 5：精准遗忘")
    print("-" * 40)

    print(f"\n  用户 user_alice > 忘记我关于表格的偏好")
    forget("user_alice", "忘记表格", preview=False)

    # 验证是否真的忘了
    print(f"\n  验证：user_alice 问「帮我汇报」")
    memories = recall_for_query("user_alice", "帮我汇报")
    if not memories:
        print(f"  ➖ 已无相关记忆，遗忘生效 ✅")
    else:
        for mem in memories:
            print(f"     · {mem.content}")

    # ═══════════════════════════════════════════════════════════════
    # 总结
    # ═══════════════════════════════════════════════════════════════
    print(f"\n\n{SEPARATOR}")
    print("✅ Demo 运行完成！")
    print(SEPARATOR)
    print("\n你的记忆系统已实现：")
    print("  ✅ 事件入库（原始数据不丢）")
    print("  ✅ 偏好提取（规则引擎）")
    print("  ✅ 置信度提升（重复出现更高可信）")
    print("  ✅ 冲突检测（新旧矛盾自动处理）")
    print("  ✅ 记忆召回（根据用户提问返回）")
    print("  ✅ 精准遗忘（自然语言描述删除）")
    print(f"\n数据存储在: data/app.db")
    print("可以用 SQLite 浏览器打开查看")


if __name__ == "__main__":
    demo()
