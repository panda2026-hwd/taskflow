"""A small JSON-backed task manager CLI."""

import argparse
import json
import sys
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
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as file:
            json.dump(tasks, file, ensure_ascii=False, indent=2)
            file.write("\n")
    except OSError as exc:
        raise TaskDataError(f"无法写入任务数据 {path}: {exc}") from exc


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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "add":
            task_id = add_task(args.data, args.title)
            print(f"已添加任务 {task_id}: {args.title}")
        elif args.command == "list":
            list_tasks(args.data)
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
