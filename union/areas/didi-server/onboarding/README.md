# didi-server 项目入职资料

## 项目定位

`didi-server` 是一个基于 Go 1.26.4 和 go-zero 1.10.1 的单体 HTTP 服务。它通过 API 定义向车辆服务商、滴滴业务和内部管理接口提供车辆、任务、订单、路线、图片、充电枪及调试能力，并通过 PostgreSQL、Redis、Kafka 和外部网关完成数据持久化与异步协作。

本资料是对 `/Users/ep/backend/didi-server` 的一次性分析，统一存放于 `/Users/ep/backend/union/areas/didi-server/onboarding/`。

## 阅读顺序

1. 阅读 [项目架构.md](./项目架构.md)，了解请求分层、领域模块和外部依赖。
2. 阅读 [开发指南.md](./开发指南.md)，准备本地环境并掌握 API、测试和生成流程。
3. 阅读 [当前状态.md](./当前状态.md)，了解当前分支、工作树和已扫描范围。
4. 阅读 [待确认事项.md](./待确认事项.md)，区分代码已确认内容与仍需环境或业务核实的内容。

## 关键入口

| 文件 | 作用 |
| --- | --- |
| `didi.go` | 服务启动、配置加载、HTTP 服务、定时任务和 Kafka 消费者生命周期 |
| `api/main.api` | go-zero API 生成入口 |
| `etc/didi-api.yaml` | 服务运行配置和环境变量映射 |
| `internal/svc/servicecontext.go` | 数据库、缓存、网关、用例和定时任务装配 |
| `justfile` | 本地开发、测试、生成、迁移和发版命令 |

## 资料边界

文档只记录扫描到的仓库事实。运行地址、数据库实例、Kafka topic、外部服务契约和生产部署参数若不能从仓库确认，会标记为“待确认”。
