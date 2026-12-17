---
name: project-analysis
description: Analyze a local backend project when the user asks to analyze, understand, map, onboard, review, document, or extract the data model of a repository such as "分析 didi-server" or "分析 hvr-ticket-server 的数据模型". Automatically resolves the project under /Users/ep/backend, defaults to master, selects the appropriate analysis scope, and delegates independent scopes to sub-agents when the repository size or request justifies it.
metadata:
  short-description: 自动分析项目并生成可维护的代码、数据模型和 Review 资料
---

# Project Analysis

这是 `/Users/ep/backend/union` 的统一项目分析入口。用户只需要说明项目名称和想了解的方向，不需要知道本 Skill、规范文件或输出目录的路径。

## 自动识别项目

- 将用户提供的项目名解析为 `/Users/ep/backend/<项目名>`。
- 如果用户提供绝对路径，使用该路径并从路径末级目录识别项目名。
- 如果存在多个同名目录，先列出候选并选择最符合用户上下文的仓库；无法判断时才询问。
- 默认分析 `master` 分支。用户明确指定分支时遵循用户指定。
- 分析前记录完整 commit、分支、工作区状态和分析时间。

## 自动选择分析范围

根据用户请求选择一个或多个模式：

- “分析项目”“分析 xx-server”“了解项目”使用项目知识分析，覆盖启动、架构、主要调用链、错误路径、依赖边界、配置、接口和待确认项。
- “分析数据模型”“分析数据库”“梳理表关系”使用数据模型分析，覆盖数据库、领域对象、状态机、Redis、消息和 API/Socket.IO 契约。
- “审查项目”“做 Review”“检查代码质量”使用项目 Review，关注行为风险、并发、一致性、测试、依赖、部署和安全边界。
- “生成 Repomix”“打包给 Agent”“生成代码快照”使用 Repomix 快照规范，只生成面向模型的代码输入，不把快照当作架构文档。
- 用户没有限定方向时，先做项目知识分析；仓库较大或用户明确要全面分析时，拆分项目知识和数据模型两个独立范围。

### 数据库连接路由

当用户要求分析真实数据库、测试环境表结构、实际表关系或数据规模时：

- 优先检查当前已打开的 DataGrip MCP 项目和数据库数据源。
- 通过 DataGrip MCP 查询数据库、schema、表、列、主键、外键、索引和只读统计信息。
- 先确认目标数据库名称和 schema，不根据数据源名称猜测目标。
- 只执行元数据查询和明确的只读 SQL，不执行 DDL、DML、schema 初始化或迁移。
- 将“数据库实例事实”和“仓库 `schema.sql`/migration 事实”分开记录，主动报告结构漂移。
- 不把 DataGrip 的账号、密码、完整连接 URL 或敏感数据写入文档。
- 当前 DataGrip 项目路径可以从 MCP 返回的已打开项目列表中确定，不要求用户重复填写。
- 如果没有可用 DataGrip 数据源，再检查本地连接配置；连接失败时继续进行静态 schema 分析，并明确标记 live DB 结果为 `unknown`。

## 自动读取规范

执行前读取适用的本地规范：

- 项目分析和代码知识分析读取 `/Users/ep/backend/union/.agents/instructions/项目分析规范.md`。
- 数据模型模式读取 `/Users/ep/backend/union/.agents/instructions/数据模型分析规范.md`。
- 所有模式读取 `/Users/ep/backend/union/.agents/instructions/版本与最新入口规范.md`。
- 代码知识模式使用 `/Users/ep/backend/union/.agents/skills/codebase-knowledge-builder/SKILL.md`。

不要要求用户在提示中重复这些路径。不要修改第三方 Skill 文件。

## 子 Agent 委派

可以根据任务复杂度自动委派子 Agent：

- 大型仓库、全面分析或同时需要代码知识和数据模型时，分别委派独立子 Agent。
- 子 Agent 任务必须写明目标仓库、分支、commit、分析范围、输出目录、只读边界和交付文件。
- 不同子 Agent 不得写入同一个最终文件或同一个 revision 目录。
- 委派完成后，主 Agent 检查文件路径、引用、版本信息、敏感值和目标仓库 Git 状态，再向用户汇报。
- 子 Agent 长时间没有产出时，收敛任务范围，优先交付主文档和验证记录，不无限扩展扫描范围。

## 输出位置

统一写入：

```text
/Users/ep/backend/union/areas/<项目名称>/
```

使用 `current/` 作为默认阅读入口，使用 `CURRENT.md` 记录当前源码 commit，使用 `revisions/<日期>-<短commit>/` 保留历史版本。具体文件和图表遵循对应本地规范。

## 交付要求

- 所有说明文字使用中文，代码符号、路径、状态名、表名、命令和依赖名称保留原文。
- 重要结论引用相对路径和行号，并标记 `observed`、`inferred`、`unknown` 或 `not applicable`。
- 不读取或输出 `.env*`、密钥、密码、Token、Cookie、证书内容或其他真实凭据。
- 默认不运行项目代码、构建、测试、安装依赖、数据库操作或部署命令。
- 报告分析项目、分支、commit、输出文件、关键发现、未验证项和目标仓库状态。

## 典型请求

以下请求应直接触发本 Skill：

```text
分析 didi-server
分析 hvr-ticket-server 的数据模型
帮我梳理 xz-server 的架构和核心流程
检查 notification-server 最近的代码风险
给 iam-server 生成一份 Agent 可读的项目资料
```
