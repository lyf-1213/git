# memory-mvp

忆思通（YiSiTong）—— AI 记忆系统 MVP

## 功能

- 事件入库：保存用户原始对话
- 偏好提取：从用户输入中提取偏好/规则
- 置信度提升：重复出现的偏好自动提升置信度
- 冲突检测：新旧偏好矛盾时自动处理
- 记忆召回：根据用户提问返回相关记忆
- 精准遗忘：自然语言描述即可删除指定记忆

## 快速开始

```bash
# 1. 运行测试（验证环境）
python test.py

# 2. 运行 Demo（看效果）
python demo.py

# 3. 生成模拟数据
python data_generator.py
```

## 项目结构

```
memory-mvp/
├── src/
│   ├── db.py                 # SQLite 数据库操作
│   ├── models.py             # 数据模型
│   ├── preference_extractor.py  # 偏好提取规则引擎
│   └── memory_pipeline.py    # 核心流水线
├── data/
│   └── app.db                # SQLite 数据库
├── data_generator.py         # 模拟数据生成
├── demo.py                   # 命令行 Demo
└── test.py                   # 测试套件
```
