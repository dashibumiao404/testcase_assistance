---
name: context-retriever
description: "Retrieve project context from the three peer sources before requirement analysis or test case generation: SQLite local knowledge, semantic vector case index, and platform/OpenAPI/API data for exact case, group, column, topic, and raw case retrieval. Use when Codex needs historical cases, similar scenarios, confirmed rules, original platform cases, API context, or evidence for business behavior."
---

# Context Retriever

统一负责上下文检索。不要在生成、分析、同步 skill 中散落三源查询逻辑。

## 三个同级来源

1. SQLite 本地知识
   - 内容：已确认规则、术语、决策、统计口径、接口约定、可复用结论。
   - 工具：`uv run knowledge-store search --keyword "关键词"`
2. 向量库
   - 内容：云端用例索引、相似用例召回。
   - 工具：`uv run case-api snapshot --keyword "关键词" --size 10 --return-type simple`
3. OpenAPI / 平台 API
   - 内容：准确字段、分组、专题、case_id 级原始用例和平台当前状态。
   - 工具：`uv run case-api columns`、`uv run case-api groups`、`uv run case-api cases ...`、`uv run agent-context resolve --query "关键词"`

任一来源未命中，只能说明该来源未命中，不能推断其他来源没有结果。

## 检索策略

1. 用户没有限定来源时，至少覆盖 SQLite 和向量库；涉及已有平台数据时再拉 API。
2. 知识问答、术语解释、历史相似用例问答：默认只查 SQLite 和向量库；向量召回中已包含用例内容时，不需要再查 OpenAPI / 平台 API。
3. 只问确认口径、术语、规则：SQLite 是主来源，向量库/API 用于补充例子或验证落地状态。
4. 只问历史用例、相似场景、原始用例：向量库和平台 API 是主来源，SQLite 用于补充口径。
5. 要修改或同步平台数据前，必须用平台 API 拉准确列定义、分组、专题或原始用例，不能只依赖向量召回。
6. 需求生成、需求分析、业务行为排查、历史复用：先用 SQLite 和向量库判断；只有需要校验平台当前状态、精确 case_id/group_id/topic_id、列定义、专题、删除状态、原始用例全文或准备同步平台时，再拉 OpenAPI / 平台 API。

## OpenAPI / 平台 API 触发边界

默认不为普通知识问答调用 OpenAPI / 平台 API。只有以下情况才调用：

1. 用户明确要求查平台当前数据、原始用例、专题、分组、列定义、case_id 或同步状态。
2. 要创建、修改、删除、同步平台用例或生成同步计划。
3. 向量结果缺少必须字段，且该字段会影响结论或用例生成。
4. 需要确认平台当前是否存在、是否删除、是否已变更。
5. 需要用平台 API 对向量召回结果做精确水合或反查。

## 推荐命令

```bash
uv run knowledge-store search --keyword "关键词" --with-tags
uv run case-api snapshot --keyword "关键词" --size 10 --return-type simple
uv run agent-context resolve --query "关键词"
uv run case-api columns
uv run case-api groups
uv run case-api cases --return-type excel --keyword "关键词"
uv run case-api review-topics
```

## 输出给下游

把检索结果整理为五段：

1. `sqlite_hits`：命中的本地确认知识和来源。
2. `vector_hits`：命中的相似用例、分数、case_id/source_id、分组。
3. `api_hits`：平台 API 拉到的准确字段、分组、专题、原始用例。
4. `delta_hits`：新需求与 SQLite 知识、向量相似用例、平台原始用例不一致的点；要标明是“确认变动”还是“需确认差异”，并给出涉及的 case_id/source_id 或知识来源。
5. `gaps`：未命中的来源、需要用户确认的问题、不能下结论的点。

下游 skill 只能基于该上下文做分析、生成或同步；如果上下文不足，先补检索。
