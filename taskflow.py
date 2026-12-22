"""A small JSON-backed task manager CLI."""

import argparse
import csv
import json
import os
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_DATA = Path("data/tasks.json")


class TaskDataError(Exception):
    """Raised when task data cannot safely be read or written."""


def parse_due_date(value: str) -> str:
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError
    except ValueError as exc:
        raise argparse.ArgumentTypeError("截止日期必须是有效的 YYYY-MM-DD 日期") from exc
    return value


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
    for index, task in enumerate(tasks):
        if not isinstance(task, dict):
            raise TaskDataError(f"数据文件格式错误：第 {index + 1} 条任务应为对象")
        if not isinstance(task.get("id"), int) or isinstance(task.get("id"), bool):
            raise TaskDataError(f"数据文件格式错误：第 {index + 1} 条任务的 id 无效")
        if not isinstance(task.get("title"), str):
            raise TaskDataError(f"数据文件格式错误：第 {index + 1} 条任务的 title 无效")
        if not isinstance(task.get("completed"), bool):
            raise TaskDataError(f"数据文件格式错误：第 {index + 1} 条任务的 completed 无效")
        priority = task.get("priority", "normal")
        if priority not in ("low", "normal", "high"):
            raise TaskDataError(f"数据文件格式错误：第 {index + 1} 条任务的 priority 无效")
        due = task.get("due")
        if due is not None:
            try:
                if not isinstance(due, str) or date.fromisoformat(due).isoformat() != due:
                    raise ValueError
            except ValueError as exc:
                raise TaskDataError(f"数据文件格式错误：第 {index + 1} 条任务的 due 无效") from exc
        task.setdefault("priority", "normal")
        task.setdefault("due", None)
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
            "priority": "normal",
            "due": None,
        })
    if imported:
        save_tasks(path, tasks)
    return len(imported)


def add_task(path: Path, title: str, priority: str = "normal", due: str | None = None) -> int:
    tasks = load_tasks(path)
    task_id = max((task["id"] for task in tasks), default=0) + 1
    tasks.append({
        "id": task_id,
        "title": title,
        "completed": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "priority": priority,
        "due": due,
    })
    save_tasks(path, tasks)
    return task_id


def list_tasks(path: Path, status_filter: str = "all") -> None:
    tasks = load_tasks(path)
    if status_filter == "open":
        tasks = [task for task in tasks if not task["completed"]]
    elif status_filter == "done":
        tasks = [task for task in tasks if task["completed"]]
    priority_order = {"high": 0, "normal": 1, "low": 2}
    tasks.sort(key=lambda task: (
        task["completed"],
        priority_order[task["priority"]],
        task["due"] is None,
        task["due"] or "",
        task["id"],
    ))
    if not tasks:
        print("暂无任务。")
        return
    for task in tasks:
        status = "已完成" if task["completed"] else "未完成"
        due = task["due"] if task["due"] is not None else "无"
        print(f"[{status}] {task['id']}: {task['title']} (priority: {task['priority']}, due: {due})")


def is_overdue(task: dict[str, Any], today: date | None = None) -> bool:
    reference_date = today or date.today()
    due = task.get("due")
    return not task["completed"] and due is not None and date.fromisoformat(due) < reference_date


def calculate_stats(tasks: list[dict[str, Any]], today: date | None = None) -> dict[str, int | float]:
    total = len(tasks)
    completed = sum(1 for task in tasks if task["completed"])
    incomplete = total - completed
    completion_rate = (completed / total * 100) if total else 0
    return {
        "total": total,
        "completed": completed,
        "incomplete": incomplete,
        "completion_rate": completion_rate,
        "overdue": sum(1 for task in tasks if is_overdue(task, today)),
    }


def show_stats(path: Path, today: date | None = None) -> None:
    stats = calculate_stats(load_tasks(path), today)
    rate = "0%" if stats["total"] == 0 else f"{stats['completion_rate']:.2f}%"
    print(f"总数：{stats['total']}")
    print(f"已完成：{stats['completed']}")
    print(f"未完成：{stats['incomplete']}")
    print(f"逾期未完成：{stats['overdue']}")
    print(f"完成率：{rate}")


def build_report(tasks: list[dict[str, Any]], generated_at: datetime, today: date | None = None) -> str:
    reference_date = today or date.today()
    stats = calculate_stats(tasks, reference_date)
    rate = "0%" if stats["total"] == 0 else f"{stats['completion_rate']:.2f}%"
    lines = [
        "# TaskFlow 任务报告",
        "",
        f"生成时间：{generated_at.astimezone(timezone.utc).isoformat()}",
        "",
        "## 统计摘要",
        "",
        f"- 总数：{stats['total']}",
        f"- 已完成：{stats['completed']}",
        f"- 未完成：{stats['incomplete']}",
        f"- 逾期未完成：{stats['overdue']}",
        f"- 完成率：{rate}",
        "",
        "## 未完成任务",
        "",
    ]
    open_tasks = [task for task in tasks if not task["completed"]]
    lines.extend([format_report_task(task, reference_date) for task in open_tasks] or ["- 无"])
    lines.extend(["", "## 已完成任务", ""])
    done_tasks = [task for task in tasks if task["completed"]]
    lines.extend([format_report_task(task, reference_date) for task in done_tasks] or ["- 无"])
    return "\n".join(lines) + "\n"


def format_report_task(task: dict[str, Any], today: date | None = None) -> str:
    due = task["due"] if task["due"] is not None else "无"
    overdue_marker = " [OVERDUE]" if is_overdue(task, today) else ""
    return f"- {task['id']}: {task['title']} (priority: {task['priority']}, due: {due}){overdue_marker}"


def write_report(data_path: Path, output_path: Path, today: date | None = None) -> None:
    if data_path.resolve() == output_path.resolve():
        raise TaskDataError("报告输出路径不能与任务数据文件相同")
    tasks = load_tasks(data_path)
    report = build_report(tasks, datetime.now(timezone.utc), today)
    if not output_path.parent.exists():
        raise TaskDataError(f"报告目录不存在：{output_path.parent}")
    try:
        output_path.write_text(report, encoding="utf-8", newline="\n")
    except OSError as exc:
        raise TaskDataError(f"无法写入报告 {output_path}: {exc}") from exc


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
    add_parser.add_argument("--priority", choices=("low", "normal", "high"), default="normal", help="任务优先级，默认 normal")
    add_parser.add_argument("--due", type=parse_due_date, help="截止日期（YYYY-MM-DD）")
    list_parser = subparsers.add_parser("list", help="列出任务")
    list_parser.add_argument(
        "--status", choices=("all", "open", "done"), default="all",
        help="按状态筛选：all（全部，默认）、open（未完成）、done（已完成）",
    )
    subparsers.add_parser("stats", help="显示任务统计")
    report_parser = subparsers.add_parser("report", help="导出 Markdown 任务报告")
    report_parser.add_argument("--output", type=Path, required=True, help="Markdown 报告输出路径")
    done_parser = subparsers.add_parser("done", help="完成任务")
    done_parser.add_argument("task_id", type=int, help="任务 ID")
    import_parser = subparsers.add_parser("import-csv", help="从 CSV 导入任务")
    import_parser.add_argument("csv_path", type=Path, help="工作区内的 CSV 文件路径")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "add":
            task_id = add_task(args.data, args.title, args.priority, args.due)
            print(f"已添加任务 {task_id}: {args.title}")
        elif args.command == "list":
            list_tasks(args.data, args.status)
        elif args.command == "stats":
            show_stats(args.data)
        elif args.command == "report":
            write_report(args.data, args.output)
            print(f"已导出报告：{args.output}")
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
