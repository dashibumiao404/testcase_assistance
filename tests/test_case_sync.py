from __future__ import annotations

import argparse
import json
import tempfile
import unittest
from pathlib import Path

from tools.case_sync import apply_plan, bind_existing_case_ids, build_plan


class FakeClient:
    def __init__(self, cases: list[dict], topic_case_ids: set[int] | None = None) -> None:
        self.cases = cases
        self.topic_case_ids = topic_case_ids or set()
        self.linked_case_ids: list[int] = []

    def fetch_all_cases(self, **_: object) -> dict:
        return {"items": self.cases}

    def fetch_all_topic_case_links(self, _: int) -> dict:
        return {"items": [{"id": case_id} for case_id in self.topic_case_ids]}

    def select_topic_case_links(self, _: int, case_ids: list[int]) -> dict:
        self.linked_case_ids = case_ids
        return {"selected": case_ids}


def make_args(input_path: Path, reference_path: Path, topic_id: int | None = None, apply: bool = False) -> argparse.Namespace:
    return argparse.Namespace(
        input=input_path,
        reference_input=reference_path,
        only_index=None,
        topic_id=topic_id,
        selected_group_id=None,
        group_path_mode="full",
        sync_delete=False,
        delete_reason="agent sync delete",
        apply=apply,
        confirm_large_update=False,
        confirm_delete=False,
        use_batch_save=False,
    )


class CaseReferencePlanTests(unittest.TestCase):
    def write_json(self, path: Path, payload: object) -> None:
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    def test_reference_without_topic_is_pending_and_never_updated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases_path = root / "cases.json"
            references_path = root / "case_references.json"
            self.write_json(
                cases_path,
                [
                    {
                        "分组": "Unity/主页",
                        "标题": "新需求用例",
                        "等级": "P1",
                        "前置条件": "1. 账号A已登录",
                        "步骤": "[1] 打开主页",
                        "预期结果": "[1] 展示主页",
                        "类型": "功能",
                        "备注": "",
                    }
                ],
            )
            self.write_json(references_path, [{"case_id": 101, "title": "已有调度用例"}])
            client = FakeClient([{"id": 101, "title": "已有调度用例", "group_id": 8, "extra_data": {}}])

            plan = build_plan(make_args(cases_path, references_path), client)

            self.assertEqual(plan["counts"]["create"], 1)
            self.assertEqual(plan["counts"]["update"], 0)
            self.assertEqual(plan["counts"]["reference_pending"], 1)
            self.assertEqual(plan["link"], [])
            self.assertIn("等待专题创建", " ".join(plan["prompts"]))

    def test_reference_plan_separates_linked_and_invalid_cases(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases_path = root / "cases.json"
            references_path = root / "case_references.json"
            self.write_json(cases_path, [])
            self.write_json(
                references_path,
                [
                    {"case_id": 101, "title": "待关联用例"},
                    {"case_id": 102, "title": "已关联用例"},
                    {"case_id": 103, "title": "错误标题"},
                    {"case_id": 104, "title": "不存在用例"},
                ],
            )
            client = FakeClient(
                [
                    {"id": 101, "title": "待关联用例", "group_id": 8, "extra_data": {}},
                    {"id": 102, "title": "已关联用例", "group_id": 8, "extra_data": {}},
                    {"id": 103, "title": "平台真实标题", "group_id": 8, "extra_data": {}},
                ],
                topic_case_ids={102},
            )

            plan = build_plan(make_args(cases_path, references_path, topic_id=9), client)

            self.assertEqual(plan["link"], [101])
            self.assertEqual(plan["counts"]["reference_link"], 1)
            self.assertEqual(plan["counts"]["reference_already_linked"], 1)
            self.assertEqual(plan["counts"]["reference_invalid"], 2)
            self.assertEqual(plan["counts"]["update"], 0)
            with self.assertRaisesRegex(ValueError, "Invalid case references"):
                apply_plan(make_args(cases_path, references_path, topic_id=9, apply=True), client, plan)

    def test_apply_links_reference_without_saving_case(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases_path = root / "cases.json"
            references_path = root / "case_references.json"
            self.write_json(cases_path, [])
            self.write_json(references_path, [{"case_id": 101, "title": "已有调度用例"}])
            client = FakeClient([{"id": 101, "title": "已有调度用例", "group_id": 8, "extra_data": {}}])
            args = make_args(cases_path, references_path, topic_id=9, apply=True)
            plan = build_plan(args, client)

            result = apply_plan(args, client, plan)

            self.assertEqual(result["saved_count"], 0)
            self.assertEqual(result["linked_count"], 1)
            self.assertEqual(client.linked_case_ids, [101])


class ExistingCaseBindingTests(unittest.TestCase):
    def write_json(self, path: Path, payload: object) -> None:
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    def make_case(self, title: str) -> dict[str, str]:
        return {
            "分组": "工单系统/工单配置/事件管理/编辑表单",
            "标题": title,
            "等级": "P1",
            "前置条件": "1. 账号A已登录",
            "步骤": "[1] 打开页面",
            "预期结果": "[1] 展示页面",
            "类型": "功能",
            "备注": "",
        }

    def test_bind_existing_case_ids_and_plan_updates(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases_path = root / "cases.json"
            mapping_path = root / "existing_case_map.json"
            references_path = root / "case_references.json"
            self.write_json(
                cases_path,
                [self.make_case("更新用例"), self.make_case("新增用例")],
            )
            self.write_json(
                mapping_path,
                {
                    "bindings": [
                        {"index": 1, "title": "更新用例", "case_id": 101, "group_id": 8}
                    ]
                },
            )
            self.write_json(references_path, [])

            self.assertEqual(bind_existing_case_ids(cases_path, mapping_path), 1)
            cases = json.loads(cases_path.read_text(encoding="utf-8"))
            self.assertEqual(cases[0]["case_id"], 101)
            self.assertEqual(cases[0]["group_id"], 8)
            self.assertEqual(cases[0]["sync_status"], "bound")
            self.assertNotIn("case_id", cases[1])

            client = FakeClient(
                [
                    {
                        "id": 101,
                        "title": "更新用例",
                        "group_id": 8,
                        "priority": "P0",
                        "extra_data": {},
                    }
                ]
            )
            plan = build_plan(make_args(cases_path, references_path), client)
            self.assertEqual(plan["counts"]["create"], 1)
            self.assertEqual(plan["counts"]["update"], 1)

    def test_bind_rejects_title_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases_path = root / "cases.json"
            mapping_path = root / "existing_case_map.json"
            self.write_json(cases_path, [self.make_case("实际标题")])
            self.write_json(
                mapping_path,
                [{"index": 1, "title": "错误标题", "case_id": 101, "group_id": 8}],
            )

            with self.assertRaisesRegex(ValueError, "Binding title mismatch"):
                bind_existing_case_ids(cases_path, mapping_path)

    def test_bind_rejects_duplicate_case_id(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases_path = root / "cases.json"
            mapping_path = root / "existing_case_map.json"
            self.write_json(
                cases_path,
                [self.make_case("用例A"), self.make_case("用例B")],
            )
            self.write_json(
                mapping_path,
                [
                    {"index": 1, "title": "用例A", "case_id": 101, "group_id": 8},
                    {"index": 2, "title": "用例B", "case_id": 101, "group_id": 8},
                ],
            )

            with self.assertRaisesRegex(ValueError, "Duplicate binding case_id"):
                bind_existing_case_ids(cases_path, mapping_path)


if __name__ == "__main__":
    unittest.main()
