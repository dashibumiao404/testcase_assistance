# HVR Ticket Server 数据模型

本目录记录 `hvr-ticket-server` 的数据模型、事务边界、消息契约和司机 Socket.IO 快照。

## 阅读顺序

1. 先读 [CURRENT.md](CURRENT.md)，确认当前版本入口与历史 revision。
2. 读 [current/数据模型.md](current/数据模型.md)，获得主线总览与证据范围。
3. 数据库事实和测试实例状态阅读 [current/database/README.md](current/database/README.md)。
4. 按业务主题阅读 [current/业务模型/README.md](current/业务模型/README.md)，其中的 Mermaid 图直接嵌入 Markdown。
5. 领域对象、状态行为和跨边界字段继续阅读 [current/领域模型.md](current/领域模型.md)、[current/状态流转.md](current/状态流转.md) 和 [current/数据契约.md](current/数据契约.md)。
6. `current/diagrams/` 保留早期独立 Mermaid 图，新的专题文档以 Markdown 内嵌图为主要阅读入口。

## 主文档与专题图职责

`current/数据模型.md` 是当前版本的主线索引，串起数据库、领域、状态、Redis、Kafka 和 Socket.IO。专题文档分别展开一种边界，避免读者把推断当作代码直接保证。

数据库文档同时记录仓库 `schema.sql` 和测试实例 `hvr-ticket-server_test.public`，两者的差异见 [current/database/数据库结构差异.md](current/database/数据库结构差异.md)。

`01-数据模型总览.mmd` 展示从输入到持久化和输出的主链路。`02-数据库ER图.mmd` 聚焦 `tickets` 及其主要关联。`03-领域模型类图.mmd` 展示 Ticket、事件、车辆、站点和卡片投影。`04-工单状态机.mmd` 只表达已确认的新流程状态迁移。`05-数据流图.mmd` 展示人工、Kafka、数据库、Redis 和 Socket.IO 之间的数据流。

## 证据约定

`observed` 表示代码或契约直接出现，`inferred` 表示由多个直接证据串联出的行为，`unknown` 表示当前证据不足。当前文档源自 `master` commit `8f52ea66`，历史原文保留在 [revisions/8f52ea66/数据模型.md](revisions/8f52ea66/数据模型.md)，不得将 current 文档视为对历史原文的覆盖。
