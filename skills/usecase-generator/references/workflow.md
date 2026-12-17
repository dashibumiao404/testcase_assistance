# 主流程规范

## 总流程

1. 需求下来后，不直接落平台。
2. 先使用 `context-retriever` 检索 SQLite、向量库、OpenAPI / 平台 API。
3. 再使用 `requirement-analyzer` 输出需求理解、拟采用分组、关键口径和需确认问题。
4. 确认上下文和分析结果足够后，生成本地 JSON 和 Excel：
   - JSON：`workspace/<专题名>/test_case/cases.json`
   - Excel：`workspace/<专题名>/test_case/excel/cases.xlsx`
5. 把用例草稿交给用户确认，同时必须列出“用例修改项”：
   - 新增：新增用例数量、涉及模块和代表性标题。
   - 修改：修改的原用例标题、修改原因和影响字段；没有则写“无”。
   - 删除：删除或不再沿用的用例标题和原因；没有则写“无”。
   - 待确认/未覆盖：仍依赖用户或联调确认的问题；没有则写“无”。
6. 如果用户继续澄清或修改，先改 JSON，再重新导出 Excel，并再次输出本轮用例修改项。
7. 用户明确确认“同步平台”后，切换到 `case-platform-sync`。
8. 平台同步成功后，如有确认口径需要沉淀，切换到 `knowledge-store`。
9. 如果仍存在未确认项，必须明确提示“平台可同步，但知识不能落库”，并列出需要用户确认的问题。

## 知识落库提示

当一个需求的规则、口径和待确认项都已经闭环时，必须主动提示用户发起落库：

```bash
uv run knowledge-store import-workspace --workspace workspace/<专题名>
uv run knowledge-store list-tag --tag module.<专题名>
```

落库前必须确认：

1. `decisions.md` 只包含已确认结论。
2. `rules.md` 只包含稳定可复用规则。
3. `knowledge/` 中不存在未确认问题。
4. 不把测试用例全文批量导入知识库。

平台同步不等于知识已落库；平台同步成功后也必须执行落库检查和提示。

## 持续修订

后续用户持续补充或修改用例时：

1. 先修订本地 JSON 草稿。
2. 重新导出 Excel 供用户确认。
3. 输出本轮用例修改项，明确新增、修改、删除、待确认/未覆盖。
4. 如果该需求已经绑定平台专题，切换到 `case-platform-sync` 生成平台变更计划。
5. 普通一致性审计、删除范围检查、平台写入都由 `case-platform-sync` 处理。
6. 不手工拼平台接口请求，不用临时脚本绕过 `case-draft`、`case-sync`、`case-api`、`agent-context`、`knowledge-store`。
