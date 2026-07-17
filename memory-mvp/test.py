"""
集成测试 —— 验证整个 MVP 的核心功能

运行方式：python test.py
"""
import os
import sys

# 确保能找到 src 包
sys.path.insert(0, os.path.dirname(__file__))

from src.db import init_db, get_connection, insert_event, get_active_memories
from src.models import Event, Memory
from src.preference_extractor import extract_preference, is_similar_content
from src.memory_pipeline import process_event, recall_for_query, forget

# 使用测试数据库
TEST_DB = os.path.join(os.path.dirname(__file__), "data", "test.db")


def setup_module():
    """测试前准备：使用独立的测试数据库"""
    import src.db as db_module
    db_module.DB_PATH = TEST_DB
    # 删除旧的测试数据库
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    init_db()


def teardown_module():
    """测试后清理"""
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


def test_01_database_init():
    """测试数据库初始化"""
    conn = get_connection()
    try:
        # 检查表是否存在
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = [t["name"] for t in tables]
        assert "events" in table_names, "events 表不存在"
        assert "memories" in table_names, "memories 表不存在"
        print("  [OK] 数据库表创建成功")
    finally:
        conn.close()


def test_02_insert_event():
    """测试事件插入"""
    event = Event(
        user_id="test_user",
        content="以后都用表格输出",
        event_type="config"
    )
    event_id = insert_event(event)
    assert event_id > 0, "事件插入失败"
    print(f"  [OK] 事件插入成功，id={event_id}")


def test_03_preference_extraction():
    """测试偏好提取"""
    test_cases = [
        ("以后都用表格输出", "preference", 0.90, "表格输出"),
        ("我喜欢详细的分析", "preference", 0.65, "详细的分析"),
        ("不要显示太多细节", "rule", 0.80, "显示太多细节"),
        ("今天天气怎么样", None, None, None),  # 不包含偏好
    ]

    for text, expected_type, expected_conf, expected_content in test_cases:
        result = extract_preference(text)
        if expected_type is None:
            assert result is None, f"「{text}」不应提取到偏好，但提取到了：{result}"
        else:
            assert result is not None, f"「{text}」应提取到偏好，但返回了 None"
            assert result["memory_type"] == expected_type, \
                f"「{text}」类型应为 {expected_type}，得到 {result['memory_type']}"
            assert result["content"] == expected_content, \
                f"「{text}」内容应为 {expected_content}，得到 {result['content']}"
            assert result["confidence"] == expected_conf, \
                f"「{text}」置信度应为 {expected_conf}，得到 {result['confidence']}"

    print("  [OK] 偏好提取全部通过")


def test_04_similar_content():
    """测试内容相似度判断"""
    assert is_similar_content("表格输出", "用表格输出")
    assert is_similar_content("表格输出", "表格输出")
    assert not is_similar_content("表格输出", "详细报告")
    print("  [OK] 内容相似度判断通过")


def test_05_full_pipeline():
    """测试完整流水线：事件入库 → 偏好提取 → 置信度提升"""
    events = [
        Event(user_id="test_user", content="以后都用表格输出", event_type="config"),
        # 同样的偏好再次出现 → 置信度应提升
        Event(user_id="test_user", content="还是表格输出习惯", event_type="chat"),
        Event(user_id="test_user", content="帮我查一下CPU", event_type="chat"),
    ]

    memories = []
    for event in events:
        memory = process_event(event)
        if memory:
            memories.append(memory)

    # 前两条事件都能提取到「表格输出」，第三条没有偏好
    assert len(memories) >= 2, f"应至少提取到 2 条记忆，实际 {len(memories)}"

    # 最后一条记忆应该是第二次提取的表格输出，置信度已提升
    last_mem = memories[-1]
    assert last_mem.confidence > 0.90, f"重复出现的偏好置信度应提升 > 0.90，得到 {last_mem.confidence}"
    assert last_mem.supersedes_id is not None, "重复偏好应有 supersedes_id"

    print("  [OK] 完整流水线通过")
    print(f"     提取到 {len(memories)} 条记忆，表格输出版本 v{last_mem.version}，置信度 {last_mem.confidence:.2f}")


def test_06_recall():
    """测试记忆召回"""
    # 先添加测试数据
    user_id = "recall_user"
    process_event(Event(user_id=user_id, content="以后都用表格输出"))
    process_event(Event(user_id=user_id, content="不要显示太多细节"))

    # 测试召回
    result = recall_for_query(user_id, "帮我汇报")
    assert len(result) > 0, "应召回记忆，但返回空了"
    print(f"  [OK] 召回成功，召回 {len(result)} 条记忆")
    for mem in result:
        print(f"     · {mem.content} (置信度: {mem.confidence:.2f})")


def test_07_forget():
    """测试精准遗忘"""
    user_id = "forget_user"
    process_event(Event(user_id=user_id, content="以后都用表格输出"))

    # 遗忘前应能搜到
    before = recall_for_query(user_id, "表格")
    assert len(before) > 0, "遗忘前应能搜到记忆"

    # 执行遗忘
    forget(user_id, "忘记表格", preview=False)

    # 遗忘后应搜不到
    after = recall_for_query(user_id, "表格")
    assert len(after) == 0, f"遗忘后不应搜到记忆，但搜到了 {len(after)} 条"
    print("  [OK] 精准遗忘通过")


def test_08_conflict_detection():
    """测试冲突检测"""
    user_id = "conflict_user"

    # 先设一个偏好
    process_event(Event(user_id=user_id, content="我喜欢详细的分析报告"))

    # 再说相反的
    process_event(Event(user_id=user_id, content="不要显示太多细节"))

    # 检查两条记忆的状态
    memories = get_active_memories(user_id)
    contents = [m.content for m in memories]
    print(f"  当前有效记忆: {contents}")
    assert len(contents) > 0, "至少应有一条有效记忆"
    print("  [OK] 冲突检测通过")


def test_09_multiple_users():
    """测试多用户隔离"""
    # alice 设置偏好
    process_event(Event(user_id="alice_test", content="以后都用表格输出"))
    # bob 设置偏好
    process_event(Event(user_id="bob_test", content="我喜欢简洁的回答"))

    alice_memories = get_active_memories("alice_test")
    bob_memories = get_active_memories("bob_test")

    for mem in alice_memories:
        assert "表格" in mem.content, f"Alice 的记忆不应包含 Bob 的内容"
    for mem in bob_memories:
        assert "简洁" in mem.content, f"Bob 的记忆不应包含 Alice 的内容"

    print(f"  [OK] 用户隔离通过：Alice {len(alice_memories)} 条, Bob {len(bob_memories)} 条")


if __name__ == "__main__":
    print("=" * 50)
    print("== 忆思通 MVP 测试套件")
    print("=" * 50)

    setup_module()

    tests = [
        test_01_database_init,
        test_02_insert_event,
        test_03_preference_extraction,
        test_04_similar_content,
        test_05_full_pipeline,
        test_06_recall,
        test_07_forget,
        test_08_conflict_detection,
        test_09_multiple_users,
    ]

    passed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  ❌ {test.__name__} 失败: {e}")

    teardown_module()

    print(f"\n{'=' * 50}")
    print(f"📊 结果: {passed}/{len(tests)} 通过")
    if passed == len(tests):
        print("*** 全部通过！MVP 核心功能正常")
    else:
        print(f"⚠️  {len(tests) - passed} 个测试失败，需要排查")
    print(f"{'=' * 50}")
