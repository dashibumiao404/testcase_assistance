# HVR Ticket Server 数据库 Catalog

本目录是面向人的 PostgreSQL 数据库 catalog。它同时记录目标仓库 `master` 分支的
`db/schema.sql`、`db/migrations/`、模型和 Repository 证据，以及通过 DataGrip MCP
查询到的测试实例 `hvr-ticket-server_test`。仓库静态结构和测试实例结构必须分开阅读。

## 阅读顺序

- [数据库全景.md](数据库全景.md)：范围、数量、初始化和连接状态。
- [数据库实例现状.md](数据库实例现状.md)：测试实例的真实表清单、数量和外键概况。
- [数据库结构差异.md](数据库结构差异.md)：仓库 schema 与测试实例的对象差异。
- [数据库全景.md](数据库全景.md) 和 [数据库实例现状.md](数据库实例现状.md) 内含测试实例 Mermaid 关系总览。
- [表目录.md](表目录.md)：45 张 `schema.sql` 表及 migration 历史表。
- [关系说明.md](关系说明.md)：显式 FK、唯一/索引约束和代码形成的隐式关系。
- [业务域图.mmd](业务域图.mmd)：全局业务域图。
- [核心工单关系图.mmd](核心工单关系图.mmd)：`tickets` 周边关系。
- [司机调度关系图.mmd](司机调度关系图.mmd)：司机、出勤、绑定、调度、会话关系。
- [事件分类关系图.mmd](事件分类关系图.mmd)：事件分类、模板、事件和异常关系。
- [数据库查询说明.md](数据库查询说明.md)：连接尝试与未来只读查询步骤。

## 标签

- **observed**：直接在 schema、migration 或代码中看到的事实。
- **inferred**：代码 JOIN、字段语义或仓储操作可以支持的业务关联，数据库未声明 FK。
- **unknown**：当前静态材料不能确认，尤其是 live DB 是否已经执行 migration、线上数据
基数、触发器实际存在状态和删除时的运行时结果。

## 重要边界

`db/init.go` 启动时只读取并逐条执行嵌入的 `schema.sql`。migration 文件不会由该入口
自动按日期顺序执行，除非有外部发布流程执行它们（observed，`db/init.go:28-38`）。
因此文档同时列出 schema 事实与 migration 事实，并把两者冲突处单独标注。本机
`127.0.0.1:5432` 的 `union-local` 当前不可用；测试实例 `hvr-ticket-server_test.public`
已经通过 `testAliyun` 连接完成元数据验证。
