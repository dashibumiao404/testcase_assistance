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
4. 先整理需求材料：
   - 原始需求写入 `workspace/<专题名>/original_requirement/requirement.md`
   - 已确认的新增、删除、行为替换、与历史用例不一致且新需求明确覆盖的点，写入 `workspace/<专题名>/original_requirement/changes.md`
   - 待确认问题写入 `workspace/<专题名>/original_requirement/open_questions.to_confirm.md`
5. 生成本地 JSON 和 Excel：
   - `workspace/<专题名>/test_case/cases.json`
   - `workspace/<专题名>/test_case/case_references.json`（仅在复用既有平台用例时生成）
   - `workspace/<专题名>/test_case/excel/cases.xlsx`
6. 用户确认或继续澄清；修改时先改 JSON，再重新导出 Excel。
7. 用户要求同步平台时，切换到 `case-platform-sync`。
8. 用户要求落库或沉淀口径时，切换到 `knowledge-store`。

完整流程见 `references/workflow.md`。

## 输出格式

默认表头固定为：

`分组 | 标题 | 等级 | 前置条件 | 步骤 | 预期结果 | 类型 | 备注`

除非用户明确要求，否则不要改动字段顺序，不新增列。

用例格式、讲人话规则和文件位置要求见 `references/usecase_format.md`。

## 工作区

每个需求必须使用独立工作区：

```text
workspace/<专题名>/
  original_requirement/
  test_case/
    cases.json
    case_references.json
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
9. `cases.json` 和 Excel 只保存本专题新增、修改及必须由本专题执行的联动用例；其他专题已完整覆盖的用例写入 `case_references.json`，不得复制进 Excel。

`多个`、`若干`、`相关`、`正常`、`按需求口径`、`符合需求定义`、`按产品定义`、`需要接收的管理员`、`任意点位`、`至少1名`、`A或B或C`

## 变动点到用例

1. 对 `requirement-analyzer` 输出的“确认变动”，必须生成对应的新增用例或修改用例，不能只记录待确认问题。
2. 如果历史用例行为与新需求明确冲突，草稿用例要以新需求为准，并在 `备注` 写明来源，例如“历史用例 3881 为隐藏字段，新需求调整为展示但置灰”。
3. 如果差异仍需确认，可以生成评审用例，但必须在 `备注` 标明“待确认”，不能写成稳定口径。
4. `changes.md` 记录变动原因和影响范围；`open_questions.to_confirm.md` 只记录无法定论的问题。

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
