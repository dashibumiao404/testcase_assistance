---
name: case-platform-sync
description: "Plan, audit, and execute synchronization between local test case JSON drafts and the test management platform. Use when Codex needs platform topics, sync plans, creating topics, applying case changes, auditing existing platform cases, deleting cases, or writing back case_id/group_id/topic_id/sync_status."
---

# Case Platform Sync

负责平台同步和平台状态审计。不要承担需求分析、上下文检索或用例生成职责。

## 强制边界

1. 没有用户明确确认，不执行带 `--apply` 的平台写入。
2. 平台查询必须使用 `case-api` 或 `agent-context`。
3. 平台写入必须使用 `case-sync` 或 `case-api` 已封装命令。
4. 同步前必须确认本地 JSON 已通过 `case-draft validate`。
5. 平台写入后的 `case_id`、`group_id`、`topic_id`、`sync_status` 必须由程序回写，agent 不手工编辑。
6. 删除平台用例必须显式启用 `--sync-delete` 并提供删除原因；默认不删除。
7. `cases.json` 只同步本专题自有用例；既有平台用例引用放在同目录 `case_references.json`，同步时只建立专题关联，不能更新或复制原用例。
8. 引用校验存在无效项时禁止 `--apply`。

## 常用流程

1. 校验草稿：

```bash
uv run case-draft validate --input workspace/<专题名>/test_case/cases.json
```

2. 生成同步计划：

```bash
uv run case-sync --input workspace/<专题名>/test_case/cases.json --topic-id <topic_id>
```

命令会自动读取同目录的 `case_references.json`。同步计划必须分别展示新增、修改、删除、直接引用、等待关联、已关联和无效引用数量。

3. 用户确认后同步：

```bash
uv run case-sync --input workspace/<专题名>/test_case/cases.json --topic-id <topic_id> --apply
```

4. 创建专题并同步时必须二次确认：

```bash
uv run case-sync \
  --input workspace/<专题名>/test_case/cases.json \
  --create-topic-name "<专题名>" \
  --confirm-create-topic \
  --apply
```

## 二次确认

以下情况必须再次向用户确认：

- 创建专题：确认专题名。
- 删除平台用例：确认删除范围和删除原因。
- 修改平台用例数量超过 5 条：确认修改数量和影响范围。

## 输出要求

同步前输出计划摘要：新增、修改、删除、专题关联、直接引用、等待关联、已关联和无效引用数量；明确提示引用项“不复制、不更新原用例”。

同步后输出结果摘要：成功数量、失败数量、回写文件、后续是否需要知识落库。
