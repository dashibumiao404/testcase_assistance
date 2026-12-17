from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.case_api import CaseApiClient, DEFAULT_API_TOKEN, DEFAULT_BASE_URL, _extract_payload_data
from tools.case_draft import write_cases
from tools.export_cases_excel import load_cases


DEFAULT_INPUT = Path("workspace/1V1控车守护/test_case/cases.json")

FIELD_MAP = {
    "前置条件": "precondition",
    "步骤": "steps",
    "预期结果": "expected_result",
    "类型": "case_type",
    "备注": "remark",
}


@dataclass
class PlatformCase:
    case_id: int
    group_id: int
    title: str
    priority: str | None
    extra_data: dict[str, Any]
    is_deleted: bool = False


def read_cases(path: Path) -> list[dict[str, Any]]:
    return load_cases(path)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(path)


def default_plan_path(input_path: Path) -> Path:
    return input_path.parent / "sync_plan.json"


def default_result_path(input_path: Path) -> Path:
    return input_path.parent / "sync_result.json"


def default_reference_path(input_path: Path) -> Path:
    return input_path.parent / "case_references.json"


def read_existing_case_bindings(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw_bindings = payload.get("bindings") if isinstance(payload, dict) else payload
    if not isinstance(raw_bindings, list):
        raise ValueError("Existing case map must be a list or an object containing a bindings list")

    bindings: list[dict[str, Any]] = []
    seen_indexes: set[int] = set()
    seen_case_ids: set[int] = set()
    for position, raw in enumerate(raw_bindings, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"Binding {position} must be an object")
        index = raw.get("index")
        case_id = raw.get("case_id")
        group_id = raw.get("group_id")
        title = str(raw.get("title") or "").strip()
        if not isinstance(index, int) or index <= 0:
            raise ValueError(f"Binding {position} index must be a positive integer")
        if index in seen_indexes:
            raise ValueError(f"Duplicate binding index: {index}")
        if not isinstance(case_id, int) or case_id <= 0:
            raise ValueError(f"Binding {position} case_id must be a positive integer")
        if case_id in seen_case_ids:
            raise ValueError(f"Duplicate binding case_id: {case_id}")
        if not isinstance(group_id, int) or group_id <= 0:
            raise ValueError(f"Binding {position} group_id must be a positive integer")
        if not title:
            raise ValueError(f"Binding {position} title is required")
        seen_indexes.add(index)
        seen_case_ids.add(case_id)
        bindings.append(
            {
                "index": index,
                "title": title,
                "case_id": case_id,
                "group_id": group_id,
            }
        )
    return bindings


def bind_existing_case_ids(input_path: Path, mapping_path: Path) -> int:
    cases = read_cases(input_path)
    bindings = read_existing_case_bindings(mapping_path)
    for binding in bindings:
        index = binding["index"]
        if index > len(cases):
            raise ValueError(f"Binding index out of range: {index}")
        case = cases[index - 1]
        actual_title = str(case.get("标题") or "").strip()
        if actual_title != binding["title"]:
            raise ValueError(
                f"Binding title mismatch at index {index}: expected {binding['title']!r}, found {actual_title!r}"
            )
        existing_case_id = case.get("case_id")
        if isinstance(existing_case_id, int) and existing_case_id != binding["case_id"]:
            raise ValueError(
                f"Binding case_id conflict at index {index}: existing {existing_case_id}, requested {binding['case_id']}"
            )
        case["case_id"] = binding["case_id"]
        case["group_id"] = binding["group_id"]
        if case.get("sync_status") != "synced":
            case["sync_status"] = "bound"
    write_cases(input_path, cases)
    return len(bindings)


def read_references(path: Path | None) -> list[dict[str, Any]]:
    if path is None:
        return []
    if not path.exists():
        raise FileNotFoundError(f"Reference file not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw_references = payload.get("references") if isinstance(payload, dict) else payload
    if not isinstance(raw_references, list):
        raise ValueError("Reference file must be a list or an object containing a references list")

    references: list[dict[str, Any]] = []
    seen_case_ids: set[int] = set()
    for index, raw in enumerate(raw_references, start=1):
        if not isinstance(raw, dict):
            raise ValueError(f"Reference {index} must be an object")
        case_id = raw.get("case_id")
        if not isinstance(case_id, int) or case_id <= 0:
            raise ValueError(f"Reference {index} case_id must be a positive integer")
        if case_id in seen_case_ids:
            raise ValueError(f"Duplicate reference case_id: {case_id}")
        seen_case_ids.add(case_id)
        references.append(
            {
                "case_id": case_id,
                "title": str(raw.get("title") or "").strip(),
                "source_topic": str(raw.get("source_topic") or "").strip(),
                "reason": str(raw.get("reason") or "").strip(),
            }
        )
    return references


def draft_to_import_item(case: dict[str, Any], sort_order: float, group_path_mode: str = "full") -> dict[str, Any]:
    group_path = str(case.get("分组") or "").strip()
    if group_path_mode == "leaf":
        group_path = group_path.rsplit("/", 1)[-1]
    elif group_path_mode == "empty":
        group_path = ""
    item: dict[str, Any] = {
        "group_path": group_path,
        "title": str(case.get("标题") or "").strip(),
        "priority": str(case.get("等级") or "").strip() or None,
        "sort_order": sort_order,
        "extra_data": {platform_key: case.get(draft_key, "") for draft_key, platform_key in FIELD_MAP.items()},
    }
    case_id = case.get("case_id")
    if isinstance(case_id, int) and case_id > 0:
        item["case_id"] = case_id
    return item


def draft_to_batch_item(case: dict[str, Any], sort_order: float, group_id: int) -> dict[str, Any]:
    item = draft_to_import_item(case, sort_order, group_path_mode="empty")
    item["group_id"] = group_id
    item.pop("group_path", None)
    return item


def platform_signature(item: dict[str, Any]) -> dict[str, Any]:
    signature = {
        "title": item.get("title") or "",
        "priority": item.get("priority") or "",
        "extra_data": {key: stringify(item.get("extra_data", {}).get(key, "")) for key in FIELD_MAP.values()},
    }
    if item.get("group_id") is not None:
        signature["group_id"] = item.get("group_id")
    return signature


def stringify(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "\n".join(str(item) for item in value)
    return str(value)


def parse_platform_cases(payload: dict[str, Any]) -> dict[int, PlatformCase]:
    data = _extract_payload_data(payload)
    items = data.get("list", []) if isinstance(data, dict) else []
    parsed: dict[int, PlatformCase] = {}
    for item in items:
        case_id = item.get("id")
        if isinstance(case_id, int):
            parsed[case_id] = PlatformCase(
                case_id=case_id,
                group_id=int(item.get("group_id") or 0),
                title=str(item.get("title") or ""),
                priority=item.get("priority"),
                extra_data=item.get("extra_data") or {},
                is_deleted=bool(item.get("is_deleted")),
            )
    return parsed


def parse_topic_case_ids(payload: dict[str, Any]) -> set[int]:
    if "items" in payload:
        items = payload.get("items") or []
    else:
        data = _extract_payload_data(payload)
        items = data.get("list", []) if isinstance(data, dict) else []
    return {int(item["id"]) for item in items if isinstance(item.get("id"), int)}


def find_saved_case_by_title(client: CaseApiClient, title: str, group_id: int | None) -> dict[str, Any] | None:
    payload = client.fetch_cases(return_type="simple", keyword=title, group_id=group_id, include_deleted=False)
    data = _extract_payload_data(payload)
    items = data.get("list", []) if isinstance(data, dict) else []
    exact_matches = [item for item in items if item.get("title") == title and isinstance(item.get("id"), int)]
    if not exact_matches:
        return None
    exact_matches.sort(key=lambda item: str(item.get("updated_at") or item.get("created_at") or ""), reverse=True)
    return exact_matches[0]


def ensure_topic(args: argparse.Namespace, client: CaseApiClient) -> int | None:
    if args.topic_id:
        return args.topic_id
    if not args.create_topic_name:
        return None
    if not args.confirm_create_topic:
        raise ValueError("Creating a review topic requires --confirm-create-topic")
    topic_key = args.create_topic_key or args.create_topic_name
    payload = client.create_review_topic(
        topic_key=topic_key,
        topic_name=args.create_topic_name,
        topic_type=args.create_topic_type,
        status=args.create_topic_status,
        description=args.create_topic_description,
    )
    data = _extract_payload_data(payload)
    if not isinstance(data, dict) or not isinstance(data.get("id"), int):
        raise RuntimeError("create review topic response did not include data.id")
    return data["id"]


def build_plan(args: argparse.Namespace, client: CaseApiClient) -> dict[str, Any]:
    all_cases = read_cases(args.input)
    indexed_cases = [
        (index, case)
        for index, case in enumerate(all_cases, start=1)
        if args.only_index is None or index == args.only_index
    ]
    cases = [case for _, case in indexed_cases]
    if args.only_index is not None and not cases:
        raise ValueError(f"--only-index is out of range: {args.only_index}")
    references = read_references(args.reference_input) if args.only_index is None else []
    reference_case_ids = {reference["case_id"] for reference in references}
    known_case_ids = {
        case["case_id"] for case in cases if isinstance(case.get("case_id"), int)
    } | reference_case_ids
    platform_cases: dict[int, PlatformCase] = {}
    if known_case_ids:
        payload = client.fetch_all_cases(return_type="simple", include_deleted=True, size=200)
        for item in payload.get("items", []):
            case_id = item.get("id")
            if isinstance(case_id, int) and case_id in known_case_ids:
                platform_cases[case_id] = PlatformCase(
                    case_id=case_id,
                    group_id=int(item.get("group_id") or 0),
                    title=str(item.get("title") or ""),
                    priority=item.get("priority"),
                    extra_data=item.get("extra_data") or {},
                    is_deleted=bool(item.get("is_deleted")),
                )

    topic_case_ids: set[int] = set()
    if args.topic_id:
        topic_case_ids = parse_topic_case_ids(client.fetch_all_topic_case_links(args.topic_id))

    creates: list[dict[str, Any]] = []
    updates: list[dict[str, Any]] = []
    unchanged: list[dict[str, Any]] = []
    links: list[int] = []
    draft_case_ids: set[int] = set()

    for index, case in indexed_cases:
        if case.get("sync_status") == "deleted":
            continue
        item = draft_to_import_item(case, sort_order=float(index * 1000), group_path_mode=args.group_path_mode)
        case_id = item.get("case_id")
        if isinstance(case_id, int):
            draft_case_ids.add(case_id)
            platform_case = platform_cases.get(case_id)
            if platform_case is None:
                updates.append({"index": index, "reason": "case_id_not_found_locally", "item": item})
            else:
                current = {
                    "group_id": platform_case.group_id,
                    "title": platform_case.title,
                    "priority": platform_case.priority,
                    "extra_data": platform_case.extra_data,
                }
                if isinstance(case.get("group_id"), int):
                    item["group_id"] = case["group_id"]
                if platform_signature(item) != platform_signature(current):
                    updates.append({"index": index, "item": item})
                else:
                    unchanged.append({"index": index, "case_id": case_id, "title": item["title"]})
            if args.topic_id and case_id not in topic_case_ids:
                links.append(case_id)
        else:
            creates.append({"index": index, "item": item})

    reference_links: list[dict[str, Any]] = []
    reference_pending: list[dict[str, Any]] = []
    reference_already_linked: list[dict[str, Any]] = []
    reference_invalid: list[dict[str, Any]] = []
    owned_case_ids = set(draft_case_ids)
    for reference in references:
        case_id = reference["case_id"]
        platform_case = platform_cases.get(case_id)
        detail = {
            **reference,
            "platform_title": platform_case.title if platform_case else None,
        }
        if case_id in owned_case_ids:
            reference_invalid.append({**detail, "reason_code": "also_present_as_owned_case"})
            continue
        if platform_case is None:
            reference_invalid.append({**detail, "reason_code": "platform_case_not_found"})
            continue
        if platform_case.is_deleted:
            reference_invalid.append({**detail, "reason_code": "platform_case_deleted"})
            continue
        if reference["title"] and reference["title"] != platform_case.title:
            reference_invalid.append({**detail, "reason_code": "title_mismatch"})
            continue

        draft_case_ids.add(case_id)
        if not args.topic_id:
            reference_pending.append(detail)
        elif case_id in topic_case_ids:
            reference_already_linked.append(detail)
        else:
            links.append(case_id)
            reference_links.append(detail)

    deletes: list[dict[str, Any]] = []
    if args.sync_delete and args.topic_id:
        for case_id in sorted(topic_case_ids - draft_case_ids):
            deletes.append({"case_id": case_id, "reason": args.delete_reason})

    counts = {
        "create": len(creates),
        "update": len(updates),
        "delete": len(deletes),
        "link": len(set(links)),
        "unchanged": len(unchanged),
        "reference_total": len(references),
        "reference_link": len(reference_links),
        "reference_pending": len(reference_pending),
        "reference_already_linked": len(reference_already_linked),
        "reference_invalid": len(reference_invalid),
    }
    prompts: list[str] = []
    if counts["create"]:
        prompts.append(f"将新建 {counts['create']} 条本专题用例；评审 Excel 仅包含这些本地草稿用例。")
    if counts["update"]:
        prompts.append(f"将更新 {counts['update']} 条已同步用例，请核对影响范围。")
    if counts["reference_link"]:
        prompts.append(f"将直接关联 {counts['reference_link']} 条既有平台用例，不复制、不更新原用例。")
    if counts["reference_pending"]:
        prompts.append(
            f"有 {counts['reference_pending']} 条既有用例等待专题创建或指定 topic_id 后关联；不复制、不更新原用例。"
        )
    if counts["reference_already_linked"]:
        prompts.append(f"已有 {counts['reference_already_linked']} 条引用用例关联到当前专题，无需重复处理。")
    if counts["reference_invalid"]:
        prompts.append(f"发现 {counts['reference_invalid']} 条无效引用，正式同步将被阻止。")
    if counts["delete"]:
        prompts.append(f"计划删除 {counts['delete']} 条平台用例，必须单独确认删除范围和原因。")

    return {
        "input": str(args.input),
        "reference_input": str(args.reference_input) if args.reference_input else None,
        "only_index": args.only_index,
        "topic_id": args.topic_id,
        "selected_group_id": args.selected_group_id,
        "counts": counts,
        "prompts": prompts,
        "create": creates,
        "update": updates,
        "delete": deletes,
        "link": sorted(set(links)),
        "unchanged": unchanged,
        "references": {
            "link": reference_links,
            "pending": reference_pending,
            "already_linked": reference_already_linked,
            "invalid": reference_invalid,
        },
    }


def apply_plan(args: argparse.Namespace, client: CaseApiClient, plan: dict[str, Any]) -> dict[str, Any]:
    if not args.apply:
        return {"applied": False, "message": "Dry run only. Re-run with --apply to write platform data."}
    if plan["counts"].get("reference_invalid", 0) > 0:
        raise ValueError("Invalid case references must be fixed before platform sync")
    if plan["counts"]["update"] > 5 and not args.confirm_large_update:
        raise ValueError("Updating more than 5 cases requires --confirm-large-update")
    if plan["counts"]["delete"] > 0 and not args.confirm_delete:
        raise ValueError("Deleting platform cases requires --confirm-delete")

    save_entries = plan["create"] + plan["update"]
    save_items = [entry["item"] for entry in save_entries]
    saved_cases: list[dict[str, Any]] = []
    if save_items:
        if args.use_batch_save:
            if plan["create"] and plan["update"]:
                raise ValueError("--use-batch-save does not support mixed create and update plans")
            if not isinstance(args.selected_group_id, int):
                raise ValueError("--use-batch-save requires --selected-group-id")
            all_cases = read_cases(args.input)
            batch_items = [
                draft_to_batch_item(all_cases[entry["index"] - 1], entry["item"]["sort_order"], args.selected_group_id)
                for entry in save_entries
            ]
            client.save_cases_batch(batch_items)
            for entry in save_entries:
                saved = find_saved_case_by_title(client, entry["item"]["title"], args.selected_group_id)
                if saved:
                    saved_cases.append(saved)
        else:
            payload = client.import_cases(
                {
                    "items": save_items,
                }
            )
            data = _extract_payload_data(payload)
            saved_cases = data.get("list", []) if isinstance(data, dict) else []

    saved_by_title = {item.get("title"): item for item in saved_cases}
    cases = read_cases(args.input)
    for entry in save_entries:
        index = entry["index"] - 1
        title = entry["item"]["title"]
        saved = saved_by_title.get(title)
        if not saved or not isinstance(saved.get("id"), int):
            continue
        cases[index]["case_id"] = saved["id"]
        cases[index]["group_id"] = saved.get("group_id")
        cases[index]["sync_status"] = "synced"
        if args.topic_id:
            cases[index]["topic_id"] = args.topic_id

    saved_ids = [item["id"] for item in saved_cases if isinstance(item.get("id"), int)]
    link_ids = sorted(set(plan.get("link", []) + saved_ids))
    link_result = None
    if args.topic_id and link_ids:
        link_result = client.select_topic_case_links(args.topic_id, link_ids)

    delete_results: list[dict[str, Any]] = []
    if plan.get("delete"):
        if not args.sync_delete:
            raise ValueError("Delete plan exists but --sync-delete was not provided")
        if not args.delete_reason:
            raise ValueError("--delete-reason is required for platform delete")
        for item in plan["delete"]:
            delete_results.append(client.delete_case(int(item["case_id"]), args.delete_reason))

    write_cases(args.input, cases)
    return {
        "applied": True,
        "saved_count": len(saved_cases),
        "linked_count": len(link_ids),
        "deleted_count": len(delete_results),
        "saved_case_ids": saved_ids,
        "link_result": link_result,
        "delete_results": delete_results,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Plan and apply local JSON test cases to the case management platform.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument(
        "--existing-case-map",
        type=Path,
        help="Validated title/index to existing case_id/group_id bindings; applied before planning",
    )
    parser.add_argument(
        "--reference-input",
        type=Path,
        help="Existing-case references to link only; defaults to case_references.json beside --input when present",
    )
    parser.add_argument("--plan-output", type=Path)
    parser.add_argument("--result-output", type=Path)
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--api-token", default=DEFAULT_API_TOKEN)
    parser.add_argument("--topic-id", type=int, help="Review topic to link synced cases into")
    parser.add_argument("--only-index", type=int, help="Sync only one 1-based local case index")
    parser.add_argument("--create-topic-name", help="Create a review topic when --apply is used and --topic-id is absent")
    parser.add_argument("--create-topic-key")
    parser.add_argument("--create-topic-type", choices=["requirement", "version", "special"], default="requirement")
    parser.add_argument("--create-topic-status", choices=["draft", "open", "closed"], default="draft")
    parser.add_argument("--create-topic-description")
    parser.add_argument("--confirm-create-topic", action="store_true", help="Required when --create-topic-name creates a topic")
    parser.add_argument("--confirm-large-update", action="store_true", help="Required when updating more than 5 cases")
    parser.add_argument("--confirm-delete", action="store_true", help="Required when deleting platform cases")
    parser.add_argument("--selected-group-id", type=int, help="Optional import root group_id")
    parser.add_argument("--group-path-mode", choices=["full", "leaf", "empty"], default="full", help="How to send group_path to import")
    parser.add_argument("--use-batch-save", action="store_true", help="Use batch-save for create-only plans; requires --selected-group-id")
    parser.add_argument("--sync-delete", action="store_true", help="Plan platform deletes for cases linked to topic but absent locally")
    parser.add_argument("--delete-reason", default="agent sync delete")
    parser.add_argument("--apply", action="store_true", help="Write platform data and update local case_id metadata")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.reference_input is None:
        candidate = default_reference_path(args.input)
        if candidate.exists():
            args.reference_input = candidate
    if args.existing_case_map is not None:
        bind_existing_case_ids(args.input, args.existing_case_map)
    if args.plan_output is None:
        args.plan_output = default_plan_path(args.input)
    if args.result_output is None:
        args.result_output = default_result_path(args.input)
    client = CaseApiClient(args.base_url, args.api_token)
    if args.apply and not args.topic_id and args.create_topic_name:
        args.topic_id = ensure_topic(args, client)
    plan = build_plan(args, client)
    write_json(args.plan_output, plan)
    result = apply_plan(args, client, plan)
    write_json(args.result_output, result)
    print(json.dumps({"plan": plan["counts"], "result": result}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
