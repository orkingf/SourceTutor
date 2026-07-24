# MVP 架构与数据模型

## 运行链路

```text
Browser → FastAPI → Ingestion / Parser / Retrieval / Tutor / Assessment → SQLite
```

MVP 是模块化单体。模块边界通过 service 文件表达，但共享一次部署和一个数据库，便于快速验证产品闭环。

## 课程对象

```text
Document
└─ Chapter
   ├─ LearningObjective
   ├─ Concept
   ├─ EvidenceChunk
   └─ Question
      └─ Attempt
```

- `Document` 保存来源、标题和三层导读。
- `Chapter` 保存顺序、摘要、学习目标和概念。
- `EvidenceChunk` 是检索和引用的最小单元。
- `Question` 对应明确学习目标，分为 recall、why、boundary。
- `Attempt` 保存答案、覆盖率、状态、遗漏概念和反馈。

## 证据问答

```text
问题分词 → 文档内关键词检索 → 章节标题加权 → 句子级重排
→ 证据充分性判断 → 结论与引用绑定
```

证据状态只有三种：`原文明确说明`、`根据原文推导`、`原文未提供`。该实现是可测试的检索基线，不把“生成了看似合理的答案”等同于“原文支持答案”。

## 安全边界

- 上传文件限制为 12 MB，只接受 PDF、Markdown 和纯文本。
- 网页导入限制为 4 MB，并拒绝本机、内网、链路本地和保留地址。
- SQLite 路径可通过 `LEARNING_ASSISTANT_DB` 覆盖，默认写入 `data/`。
- 当前版本不执行论文中的代码，也不渲染任意 HTML。
