---
name: usecase-generator
description: "Generate, revise, validate, and export structured test case drafts from an analyzed requirement and retrieved context. Use after context-retriever and requirement-analyzer have provided SQLite/vector/API evidence, scope, grouping, and confirmed or pending rules. Does not own context retrieval, platform synchronization, or SQLite knowledge import."
---

# Use Case Generator

用于把“已分析需求 + 已检索上下文”转成固定格式测试用例草稿，并负责本地 JSON 校验和 Excel 导出。

## 何时使用

当用户提出以下需求时使用：

- 根据已分析需求生成测试用例。
- 根据新增说明补充或修订用例。
- 按既定表头输出测试点。
- 校验本地 JSON 草稿并导出 Excel。

## 核心流程

1. 确认已读取 `context-retriever` 和 `requirement-analyzer` 的结果。
2. 如果缺少上下文、口径或需确认问题未闭环，先返回上游补检索或补分析。
3. 如果没有专题名，先问用户；专题名就是工作区文件夹名。
4. 生成本地 JSON 和 Excel：
   - `workspace/<专题名>/test_case/cases.json`
   - `workspace/<专题名>/test_case/excel/cases.xlsx`
5. 用户确认或继续澄清；修改时先改 JSON，再重新导出 Excel。
6. 交付草稿时必须同时列出“用例修改项”，说明本轮新增、修改、删除、待确认或未覆盖的用例变化。
7. 用户要求同步平台时，切换到 `case-platform-sync`。
8. 用户要求落库或沉淀口径时，切换到 `knowledge-store`。

完整流程见 `references/workflow.md`。

## 输出格式

默认表头固定为：

`分组 | 标题 | 等级 | 前置条件 | 步骤 | 预期结果 | 类型 | 备注`

除非用户明确要求，否则不要改动字段顺序，不新增列。

用例格式、讲人话规则和文件位置要求见 `references/usecase_format.md`。

## 交付说明

生成、补充或修订用例后，最终回复必须包含“用例修改项”摘要，不能只给文件路径或总数。摘要至少说明：

1. `新增`：本轮新增了哪些模块或核心用例，给出数量和代表性标题。
2. `修改`：本轮基于用户确认、需求变更或历史口径调整了哪些用例；没有修改既有用例时写“无”。
3. `删除`：本轮删除或放弃了哪些用例；没有删除时写“无”。
4. `待确认/未覆盖`：仍需用户确认、暂未覆盖或依赖联调口径的内容；没有时写“无”。
5. `产物`：JSON、Excel 路径和校验结果。

如果是全新需求且没有历史草稿，也要列出“新增”项；如果是修订已有草稿，必须明确说明变更影响到哪些原用例标题。

## 工作区

每个需求必须使用独立工作区：

```text
workspace/<专题名>/
  original_requirement/
  test_case/
    cases.json
    sync_plan.json
    sync_result.json
    excel/
      cases.xlsx
  knowledge/
```

专题名就是文件夹名。历史临时目录如 `task_guard` 只作为迁移前兼容目录；后续继续维护应使用平台专题名目录，例如 `workspace/1V1控车守护/`。

详细目录职责见 `references/workspace.md`。

## 用例硬规则

1. 用例必须是可执行 case，不是需求描述。
2. 前置条件必须给出具体样本，例如账号A、账号B、车辆V1、时间60秒、守护人数0。
3. 步骤必须明确执行者、入口、对象和动作。
4. 预期结果必须明确可判定，涉及数量必须给出具体数值。
5. 合用例必须先构造明确输入组合，再给出明确汇总结果。
6. 未确认规则只能临时写入用例 `备注` 供评审，不能写入 `knowledge/` 或导入知识库；必须先找用户强制确认。
7. 用例必须讲人话，面向测试人员执行，不写研发视角、接口视角或代号式表达。
8. 禁止在前置条件、步骤、预期结果中使用导致不可执行或不可判定的泛化词，除非同一单元格内已经给出明确样本：

`多个`、`若干`、`相关`、`正常`、`按需求口径`、`符合需求定义`、`按产品定义`、`需要接收的管理员`、`任意点位`、`至少1名`、`A或B或C`

## 能力边界

1. 上下文检索属于 `context-retriever`。
2. 需求理解和歧义识别属于 `requirement-analyzer`。
3. 平台同步、专题管理、ID 回写属于 `case-platform-sync`。
4. SQLite 知识导入、标签、冲突处理属于 `knowledge-store`。
5. 本 skill 只负责用例草稿生成、修订、校验和导出。

## 常用命令

校验草稿：

```bash
uv run case-draft validate --input workspace/<专题名>/test_case/cases.json
```

导出 Excel：

```bash
uv run case-draft export --input workspace/<专题名>/test_case/cases.json --output workspace/<专题名>/test_case/excel/cases.xlsx
```

## 生成规则

1. 分组使用 `模块/子模块` 形式，保持简洁稳定。
2. 标题用一句话描述校验目标，避免空泛标题，如“功能校验”。
3. 等级默认按风险给 `P1/P2/P3`，高风险统计、状态流转、核心链路优先 `P1`。
4. 前置条件只保留执行该用例必需的信息，必须给出明确账号、车辆、数据、状态、时间或配置值。
5. 步骤只写能触发校验结果的关键动作；动作必须可由测试人员实际执行，且能对应到预期结果。
6. 预期结果必须明确、可验证、可回溯到前置条件和步骤。

生成前后必须按 `references/checklist.md` 检查。

## 何时读取 References

- 需求流程、知识落库提示：读 `references/workflow.md`。
- 专题名、目录结构、文件职责：读 `references/workspace.md`。
- 用例表头、讲人话、语义规范：读 `references/usecase_format.md`。
- 知识标签规则：读 `references/tagging.md`。
- 生成前后自查：读 `references/checklist.md`。

平台同步、平台查询、OpenAPI/API 拉取由 `case-platform-sync` 和 `context-retriever` 负责；本 skill 不读取相关 reference 作为主流程依据。

## 结果风格

默认直接输出结果，不加无关解释。
