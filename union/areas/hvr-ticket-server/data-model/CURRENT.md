# 当前数据模型

当前基线为 `hvr-ticket-server` 的 `master` commit `8f52ea66`。

## 入口

- 当前主文档：[current/数据模型.md](current/数据模型.md)
- 数据库模型：[current/数据库模型.md](current/数据库模型.md)
- 数据库目录：[current/database/README.md](current/database/README.md)
- 业务模型：[current/业务模型/README.md](current/业务模型/README.md)
- 领域模型：[current/领域模型.md](current/领域模型.md)
- 状态流转：[current/状态流转.md](current/状态流转.md)
- 数据契约：[current/数据契约.md](current/数据契约.md)
- Mermaid 图：新专题图嵌入对应 Markdown，早期独立图保留在 [current/diagrams](current/diagrams/)

## 历史

本次基线对应的历史 revision 主文档为 [revisions/8f52ea66/数据模型.md](revisions/8f52ea66/数据模型.md)。历史文档保留当时的完整证据索引、待确认项和原始叙述，current 层用于按主题阅读，不修改或替代该 revision。

## 范围

覆盖工单 `tickets` 持久化、Go 领域模型、人工建单与司机执行事务、Redis dispatcher、Kafka 事件消费、HTTP Socket.IO 入口、司机快照和字段转换路径。证据标签沿用 `observed`、`inferred`、`unknown`。
