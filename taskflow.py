"""A small JSON-backed task manager CLI."""

import argparse
import csv
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_DATA = Path("data/tasks.json")


class TaskDataError(Exception):
    """Raised when task data cannot safely be read or written."""


def load_tasks(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    try:
        with path.open("r", encoding="utf-8") as file:
            tasks = json.load(file)
    except json.JSONDecodeError as exc:
        raise TaskDataError(f"数据文件损坏：无法解析 JSON ({path})") from exc
    except OSError as exc:
        raise TaskDataError(f"无法读取任务数据 {path}: {exc}") from exc
    if not isinstance(tasks, list):
        raise TaskDataError(f"任务数据格式无效：{path} 的顶层必须是数组")
    return tasks


def save_tasks(path: Path, tasks: list[dict[str, Any]]) -> None:
    temporary_path: Path | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as file:
            temporary_path = Path(file.name)
            json.dump(tasks, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(temporary_path, path)
    except OSError as exc:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
        raise TaskDataError(f"无法写入任务数据 {path}: {exc}") from exc


def import_csv(path: Path, csv_path: Path) -> int:
    workspace = Path(__file__).resolve().parent
    try:
        resolved_csv = csv_path.resolve(strict=True)
        resolved_csv.relative_to(workspace)
    except (OSError, ValueError) as exc:
        raise TaskDataError("CSV 文件必须是工作区内明确指定的现有文件") from exc

    try:
        with resolved_csv.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames is None or not {"title", "completed"}.issubset(reader.fieldnames):
                raise TaskDataError("CSV 必须包含 title 和 completed 列")
            imported: list[dict[str, Any]] = []
            for row_number, row in enumerate(reader, start=2):
                title = (row.get("title") or "").strip()
                completed_value = row.get("completed")
                if not title:
                    raise TaskDataError(f"CSV 第 {row_number} 行的 title 不能为空")
                if completed_value not in ("true", "false"):
                    raise TaskDataError(f"CSV 第 {row_number} 行的 completed 只能是 true 或 false")
                imported.append({"title": title, "completed": completed_value == "true"})
    except (OSError, UnicodeError, csv.Error) as exc:
        raise TaskDataError(f"无法读取 CSV 文件 {resolved_csv}: {exc}") from exc

    tasks = load_tasks(path)
    next_id = max((task["id"] for task in tasks), default=0) + 1
    now = datetime.now(timezone.utc).isoformat()
    for offset, task in enumerate(imported):
        tasks.append({
            "id": next_id + offset,
            **task,
            "created_at": now,
        })
    if imported:
        save_tasks(path, tasks)
    return len(imported)


def add_task(path: Path, title: str) -> int:
    tasks = load_tasks(path)
    task_id = max((task["id"] for task in tasks), default=0) + 1
    tasks.append({
        "id": task_id,
        "title": title,
        "completed": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    save_tasks(path, tasks)
    return task_id


def list_tasks(path: Path) -> None:
    tasks = load_tasks(path)
    if not tasks:
        print("暂无任务。")
        return
    for task in tasks:
        status = "已完成" if task["completed"] else "未完成"
        print(f"[{status}] {task['id']}: {task['title']}")


def complete_task(path: Path, task_id: int) -> str | None:
    tasks = load_tasks(path)
    task = next((item for item in tasks if item["id"] == task_id), None)
    if task is None:
        return f"错误：找不到 ID 为 {task_id} 的任务。"
    if task["completed"]:
        return f"错误：任务 {task_id} 已经完成。"
    task["completed"] = True
    save_tasks(path, tasks)
    return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="本地命令行任务管理工具")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="任务 JSON 文件路径")
    subparsers = parser.add_subparsers(dest="command", required=True)
    add_parser = subparsers.add_parser("add", help="添加任务")
    add_parser.add_argument("title", help="任务标题")
    subparsers.add_parser("list", help="列出全部任务")
    done_parser = subparsers.add_parser("done", help="完成任务")
    done_parser.add_argument("task_id", type=int, help="任务 ID")
    import_parser = subparsers.add_parser("import-csv", help="从 CSV 导入任务")
    import_parser.add_argument("csv_path", type=Path, help="工作区内的 CSV 文件路径")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "add":
            task_id = add_task(args.data, args.title)
            print(f"已添加任务 {task_id}: {args.title}")
        elif args.command == "list":
            list_tasks(args.data)
        elif args.command == "import-csv":
            count = import_csv(args.data, args.csv_path)
            print(f"已导入 {count} 条任务。")
        else:
            error = complete_task(args.data, args.task_id)
            if error:
                print(error, file=sys.stderr)
                return 1
            print(f"任务 {args.task_id} 已完成。")
    except TaskDataError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
