---
name: requirement-analyzer
description: "Analyze test requirements after context retrieval. Use when Codex needs to understand scope, identify modules, infer business rules, compare retrieved SQLite/vector/API evidence, find ambiguities, propose grouping, risk level, coverage boundaries, and confirmation questions before generating or revising test cases."
---

# Requirement Analyzer

负责需求理解和分析，不负责查库、不负责生成最终用例、不负责平台写入。

## 输入前置

分析前应已有 `context-retriever` 输出，至少说明：

- SQLite 本地知识命中情况。
- 向量库相似用例命中情况。
- OpenAPI / 平台 API 准确数据命中情况。
- 缺口和未确认点。

如果用户问题很小且上下文已经足够，可以直接分析；如果缺少关键上下文，先触发补检索。

## 分析内容

1. 需求目标：用户真正要验证或解决的问题。
2. 业务对象：账号、车辆、任务、点位、分组、专题、状态、时间等。
3. 已有证据：分别引用 SQLite、向量库、API 的命中结论。
4. 规则判断：哪些是已确认口径，哪些只是相似用例推断。
5. 覆盖范围：正向、异常、边界、权限、状态流转、数据一致性。
6. 分组建议：平台分组或本地用例分组。
7. 风险等级：P0/P1/P2/P3 的建议依据。
8. 需确认问题：影响正确性的歧义必须列出。

## 输出格式

保持简洁，输出：

```text
需求理解：
已有证据：
拟采用口径：
覆盖范围：
分组建议：
需确认：
```

不要把未确认推断写成确认口径。不要直接创建或同步平台用例。
