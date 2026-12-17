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
- OpenAPI / 平台 API 准确数据命中情况；若本次是知识问答、术语解释或相似用例问答，可明确说明未触发 API，不能强制补查。
- 新需求与历史知识/历史用例/平台原始用例的差异命中情况。
- 缺口和未确认点。

如果用户问题很小且上下文已经足够，可以直接分析；如果缺少关键上下文，先触发补检索。

## 分析内容

1. 需求目标：用户真正要验证或解决的问题。
2. 业务对象：账号、车辆、任务、点位、分组、专题、状态、时间等。
3. 已有证据：分别引用 SQLite、向量库、API 的命中结论；未触发 API 时说明原因，例如“向量结果已包含用例内容，本次不涉及平台现状或同步”。
4. 变动点判断：把新需求与历史知识/历史用例不一致的地方单独列出；明确区分“确认变动”和“需确认差异”。
5. 规则判断：哪些是已确认口径，哪些只是相似用例推断。
6. 覆盖范围：正向、异常、边界、权限、状态流转、数据一致性。
7. 分组建议：平台分组或本地用例分组。
8. 风险等级：P0/P1/P2/P3 的建议依据。
9. 需确认问题：影响正确性的歧义必须列出。

## 变动点处理

1. 需求明确覆盖历史行为时，写成“确认变动”，不要放进待确认问题。
2. 新需求与历史用例冲突但需求表述明确时，必须指出需要修改哪些历史用例行为，例如“历史为隐藏字段，新需求为展示但置灰”。
3. 新需求与历史知识或用例冲突且需求表述不明确时，写成“需确认差异”，同时进入待确认问题。
4. 变动点后续要进入 `original_requirement/changes.md`，待确认问题进入 `original_requirement/open_questions.to_confirm.md`，两者不能混写。

## 输出格式

保持简洁，输出：

```text
需求理解：
已有证据：
变动点：
拟采用口径：
覆盖范围：
分组建议：
需确认：
```

不要把未确认推断写成确认口径。不要直接创建或同步平台用例。
