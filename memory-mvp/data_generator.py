"""
数据生成器 —— 生成模拟用户行为数据
用来测试你的偏好提取和召回功能

用面向对象的方式写，你之后可以加更多生成策略
"""
import random
from datetime import datetime, timedelta
from src.models import Event


class DataGenerator:
    """模拟用户行为数据生成器"""

    # ── 模拟用户 ──
    USERS = ["user_alice", "user_bob", "user_charlie"]

    # ── 模拟对话模板（会提取出偏好的） ──
    PREFERENCE_EVENTS = [
        # 高置信度（明确表达）
        "以后都用表格输出",
        "以后就用简洁模式",
        "每次都按 Markdown 格式",
        "以后别用表情符号",
        "帮我设置成中文界面",
        "禁止显示敏感信息",

        # 中等置信度（表达喜好）
        "我喜欢详细的分析报告",
        "我喜欢用暗色主题",
        "用图表展示就挺好",
        "还是命令行方式习惯",
        "我比较偏好简洁的回答",

        # 低置信度（顺便一提）
        "这个表格格式挺好的",
        "暗色主题也不错",
        "我觉得语音输入可以",

        # 规则型
        "不要显示太多细节",
        "别再自动格式化代码",
        "以后别给我推荐",
    ]

    # ── 无偏好的普通对话 ──
    CHAT_EVENTS = [
        "今天天气怎么样",
        "帮我查一下CPU使用率",
        "汇报今天的服务器状态",
        "帮我查一下磁盘空间",
        "分析一下这个日志文件",
        "重启 nginx 服务",
        "查看系统运行时间",
        "帮我查一下内存使用",
        "检查网络连接状态",
        "查看系统负载情况",
        "查看 auditd 服务状态",
        "帮我列一下当前进程",
        "查看防火墙规则",
        "这个错误是什么意思",
        "帮我看看 22 端口",
    ]

    def __init__(self, seed: int = 42):
        random.seed(seed)

    def generate_events(self, num_users: int = 3,
                        events_per_user: int = 20,
                        preference_ratio: float = 0.4) -> list[Event]:
        """
        生成模拟事件数据

        参数:
            num_users: 用户数量
            events_per_user: 每个用户生成多少条事件
            preference_ratio: 其中包含偏好的比例

        返回:
            Event 列表
        """
        events = []
        now = datetime.now()

        for user_idx in range(num_users):
            user_id = self.USERS[user_idx]

            for i in range(events_per_user):
                # 决定这条事件是否包含偏好
                if random.random() < preference_ratio:
                    content = random.choice(self.PREFERENCE_EVENTS)
                    event_type = "config" if random.random() < 0.3 else "chat"
                else:
                    content = random.choice(self.CHAT_EVENTS)
                    event_type = "chat"

                # 时间从早到晚（模拟真实时间线）
                created_at = now - timedelta(
                    hours=random.randint(0, 72),
                    minutes=random.randint(0, 59)
                )

                event = Event(
                    user_id=user_id,
                    content=content,
                    event_type=event_type,
                    created_at=created_at.isoformat(),
                )
                events.append(event)

        # 按时间排序
        events.sort(key=lambda e: e.created_at)
        return events


def generate_and_save(output_file: str = None):
    """生成数据并保存到数据库"""
    from src.db import insert_event, init_db

    # 初始化数据库
    init_db()

    # 生成数据
    generator = DataGenerator()
    events = generator.generate_events(
        num_users=3,
        events_per_user=20,
        preference_ratio=0.4,  # 40% 的事件包含偏好
    )

    # 插入数据库
    for event in events:
        insert_event(event)

    print(f"✅ 已生成 {len(events)} 条模拟事件")
    print(f"  用户: user_alice, user_bob, user_charlie")
    print(f"  每条事件包含偏好的概率: 40%")
    print()
    print("=" * 50)
    print("📊 数据分布：")
    for user_id in DataGenerator.USERS:
        user_events = [e for e in events if e.user_id == user_id]
        preference_count = sum(
            1 for e in user_events
            if any(kw in e.content for kw in ["以后", "喜欢", "挺好", "不要", "禁止", "设置", "配置", "每次都", "习惯", "偏好"])
        )
        print(f"  {user_id}: {len(user_events)} 条事件, 含偏好约 {preference_count} 条")

    return events


if __name__ == "__main__":
    generate_and_save()
