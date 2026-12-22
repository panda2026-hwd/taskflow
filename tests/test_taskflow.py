import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

from taskflow import TaskDataError, add_task, build_report, calculate_stats, load_tasks, show_stats


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "taskflow.py"


class TaskFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(dir=PROJECT_ROOT)
        self.data_file = Path(self.temp_dir.name) / "nested" / "tasks.json"

    def write_csv(self, content):
        csv_path = Path(self.temp_dir.name) / "input.csv"
        csv_path.write_text(content, encoding="utf-8", newline="")
        return csv_path

    def tearDown(self):
        self.temp_dir.cleanup()

    def run_cli(self, *args):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--data", str(self.data_file), *args],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            check=False,
        )

    def test_readme_command_examples_use_isolated_data_and_report_paths(self):
        readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
        commands = [
            line.strip()
            for line in readme.splitlines()
            if "taskflow.py" in line and any(
                f" {command} " in f" {line} "
                for command in ("add", "done", "import-csv", "report")
            )
        ]

        self.assertTrue(commands)
        for command in commands:
            with self.subTest(command=command):
                self.assertIn("--data", command)
                if " report --output " in f" {command} ":
                    output_path = command.split("--output ", 1)[1].replace("\\", "/")
                    self.assertIn("scratch/task-report.md", output_path)

    def test_calculate_stats_for_mixed_tasks(self):
        stats = calculate_stats([
            {"completed": True},
            {"completed": False},
            {"completed": True},
            {"completed": False},
        ])
        self.assertEqual(stats, {
            "total": 4,
            "completed": 2,
            "incomplete": 2,
            "completion_rate": 50.0,
            "overdue": 0,
        })

    def test_calculate_stats_for_empty_tasks(self):
        self.assertEqual(calculate_stats([]), {
            "total": 0,
            "completed": 0,
            "incomplete": 0,
            "completion_rate": 0,
            "overdue": 0,
        })

    def test_overdue_boundary_and_report_summary_match_detail(self):
        today = date(2026, 6, 15)
        tasks = [
            {"id": 1, "title": "yesterday open", "completed": False, "priority": "high", "due": "2026-06-14"},
            {"id": 2, "title": "today open", "completed": False, "priority": "normal", "due": "2026-06-15"},
            {"id": 3, "title": "yesterday done", "completed": True, "priority": "low", "due": "2026-06-14"},
            {"id": 4, "title": "no due", "completed": False, "priority": "normal", "due": None},
        ]
        stats = calculate_stats(tasks, today)
        report = build_report(tasks, datetime(2026, 6, 15, tzinfo=timezone.utc), today)
        self.assertEqual(stats["overdue"], 1)
        self.assertIn("- 逾期未完成：1", report)
        self.assertEqual(report.count("[OVERDUE]"), stats["overdue"])
        self.assertIn("1: yesterday open (priority: high, due: 2026-06-14) [OVERDUE]", report)
        self.assertIn("2: today open (priority: normal, due: 2026-06-15)", report)
        self.assertIn("3: yesterday done (priority: low, due: 2026-06-14)", report)
        self.assertNotIn("yesterday done (priority: low, due: 2026-06-14) [OVERDUE]", report)
        self.assertIn("4: no due (priority: normal, due: 无)", report)

    def test_report_uses_one_reference_date_when_midnight_passes(self):
        dates = iter((date(2026, 6, 14), date(2026, 6, 15)))

        class ChangingDate(date):
            @classmethod
            def today(cls):
                return next(dates)

        tasks = [{
            "id": 1, "title": "due today", "completed": False,
            "priority": "normal", "due": "2026-06-14",
        }]

        with patch("taskflow.date", ChangingDate):
            report = build_report(tasks, datetime(2026, 6, 14, tzinfo=timezone.utc))

        self.assertEqual(report.count("[OVERDUE]"), 0)

    def test_stats_command_reports_overdue_count(self):
        self.data_file.parent.mkdir(parents=True)
        self.data_file.write_text(json.dumps([
            {"id": 1, "title": "past", "completed": False, "due": "2026-06-14"},
            {"id": 2, "title": "today", "completed": False, "due": "2026-06-15"},
        ]), encoding="utf-8")
        # Inject the fixed date into the business function; CLI uses today's real date.
        from io import StringIO
        from contextlib import redirect_stdout
        output = StringIO()
        with redirect_stdout(output):
            show_stats(self.data_file, date(2026, 6, 15))
        self.assertIn("逾期未完成：1", output.getvalue())

    def test_legacy_task_defaults_are_added_in_memory_without_changing_file(self):
        self.data_file.parent.mkdir(parents=True)
        original = b'[{"id":1,"title":"legacy","completed":false}]\n'
        self.data_file.write_bytes(original)

        tasks = load_tasks(self.data_file)

        self.assertEqual(tasks[0]["priority"], "normal")
        self.assertIsNone(tasks[0]["due"])
        self.assertEqual(self.data_file.read_bytes(), original)

    def test_load_tasks_rejects_invalid_priority_and_due(self):
        invalid_records = (
            {"priority": "urgent"},
            {"priority": None},
            {"due": "2025-02-30"},
            {"due": "2025-2-03"},
            {"due": 20250101},
        )
        for invalid in invalid_records:
            with self.subTest(invalid=invalid):
                self.data_file.parent.mkdir(parents=True, exist_ok=True)
                record = {"id": 1, "title": "task", "completed": False, **invalid}
                self.data_file.write_text(json.dumps([record]), encoding="utf-8")
                with self.assertRaisesRegex(TaskDataError, "priority 无效" if "priority" in invalid else "due 无效"):
                    load_tasks(self.data_file)

    def test_new_task_has_priority_and_due_in_memory_and_json(self):
        add_task(self.data_file, "new task")
        task = load_tasks(self.data_file)[0]
        self.assertEqual(task["priority"], "normal")
        self.assertIsNone(task["due"])

    def test_add_accepts_priority_and_due_and_defaults(self):
        default = self.run_cli("add", "default task")
        high = self.run_cli("add", "high task", "--priority", "high", "--due", "2027-01-02")
        low = self.run_cli("add", "low task", "--priority", "low")
        normal = self.run_cli("add", "normal task", "--priority", "normal")
        self.assertTrue(all(result.returncode == 0 for result in (default, high, low, normal)))
        tasks = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual([(t["priority"], t["due"]) for t in tasks], [
            ("normal", None), ("high", "2027-01-02"), ("low", None), ("normal", None),
        ])

    def test_add_rejects_invalid_priority_and_due(self):
        invalid_priority = self.run_cli("add", "bad", "--priority", "urgent")
        invalid_due = self.run_cli("add", "bad", "--due", "2025-02-30")
        self.assertNotEqual(invalid_priority.returncode, 0)
        self.assertIn("invalid choice", invalid_priority.stderr)
        self.assertNotEqual(invalid_due.returncode, 0)
        self.assertIn("有效的 YYYY-MM-DD", invalid_due.stderr)
        self.assertFalse(self.data_file.exists())

    def test_list_orders_by_status_priority_due_then_id(self):
        records = [
            ("done-high", True, "high", "2026-01-01"),
            ("open-low", False, "low", "2025-01-01"),
            ("open-high-late", False, "high", "2026-02-01"),
            ("open-high-none", False, "high", None),
            ("open-high-early-id2", False, "high", "2026-01-01"),
            ("open-high-early-id1", False, "high", "2026-01-01"),
            ("open-normal", False, "normal", None),
            ("done-low", True, "low", None),
        ]
        self.data_file.parent.mkdir(parents=True)
        self.data_file.write_text(json.dumps([
            {"id": i, "title": title, "completed": completed, "priority": priority,
             "due": due, "created_at": "2026-01-01T00:00:00+00:00"}
            for i, (title, completed, priority, due) in enumerate(records, 1)
        ]), encoding="utf-8")

        result = self.run_cli("list")

        self.assertEqual(result.returncode, 0, result.stderr)
        titles = [line.split(": ", 1)[1].split(" (priority:", 1)[0] for line in result.stdout.splitlines()]
        self.assertEqual(titles, [
            "open-high-early-id2", "open-high-early-id1", "open-high-late", "open-high-none",
            "open-normal", "open-low", "done-high", "done-low",
        ])
        self.assertIn("due: 无", result.stdout)

    def test_read_only_cli_commands_preserve_legacy_json_bytes(self):
        self.data_file.parent.mkdir(parents=True)
        original = b'[{"id":1,"title":"legacy","completed":false}]\n'
        self.data_file.write_bytes(original)
        for command in (("list",), ("stats",)):
            with self.subTest(command=command):
                result = self.run_cli(*command)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.data_file.read_bytes(), original)

    def test_stats_command_for_empty_data_displays_zero_percent(self):
        result = self.run_cli("stats")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("完成率：0%", result.stdout)
        self.assertFalse(self.data_file.exists())

    def test_report_creates_markdown_with_summary_and_status_groups(self):
        self.run_cli("add", "open task")
        self.run_cli("add", "done task")
        self.run_cli("done", "2")
        output_path = Path(self.temp_dir.name) / "report.md"

        result = self.run_cli("report", "--output", str(output_path))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(output_path.is_file())
        report = output_path.read_text(encoding="utf-8")
        self.assertIn("# TaskFlow 任务报告", report)
        self.assertIn("生成时间：", report)
        self.assertIn("## 统计摘要", report)
        self.assertIn("- 总数：2", report)
        self.assertIn("- 已完成：1", report)
        self.assertIn("- 未完成：1", report)
        self.assertIn("- 完成率：50.00%", report)
        self.assertLess(report.index("## 未完成任务"), report.index("## 已完成任务"))
        open_section, done_section = report.split("## 已完成任务", maxsplit=1)
        self.assertIn("1: open task", open_section)
        self.assertNotIn("2: done task", open_section)
        self.assertIn("2: done task", done_section)
        self.assertNotIn("1: open task", done_section)

    def test_report_rejects_missing_output_parent(self):
        output_path = Path(self.temp_dir.name) / "missing" / "report.md"

        result = self.run_cli("report", "--output", str(output_path))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("报告目录不存在", result.stderr)
        self.assertFalse(output_path.parent.exists())

    def test_report_rejects_output_that_matches_data_file(self):
        self.run_cli("add", "preserve task data")
        original = self.data_file.read_text(encoding="utf-8")

        result = self.run_cli("report", "--output", str(self.data_file))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("不能与任务数据文件相同", result.stderr)
        self.assertEqual(self.data_file.read_text(encoding="utf-8"), original)

    def test_malformed_task_record_is_reported_without_traceback(self):
        self.data_file.parent.mkdir(parents=True)
        self.data_file.write_text('[{"id":1,"title":"incomplete"}]', encoding="utf-8")

        result = self.run_cli("stats")
        output = result.stdout + result.stderr

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("数据文件格式错误", output)
        self.assertNotIn("Traceback", output)

    def test_add_preserves_title_and_increments_ids(self):
        first = self.run_cli("add", "a title with spaces")
        second = self.run_cli("add", "  repeated   spaces  ")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(second.returncode, 0, second.stderr)
        tasks = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual([task["id"] for task in tasks], [1, 2])
        self.assertEqual(tasks[1]["title"], "  repeated   spaces  ")
        self.assertIs(type(tasks[0]["id"]), int)
        self.assertFalse(tasks[0]["completed"])
        self.assertIsNotNone(__import__("datetime").datetime.fromisoformat(tasks[0]["created_at"]).tzinfo)

    def test_missing_file_lists_friendly_empty_message(self):
        result = self.run_cli("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("暂无任务", result.stdout)
        self.assertFalse(self.data_file.exists())

    def test_list_distinguishes_status_and_done_persists(self):
        self.run_cli("add", "first")
        self.run_cli("add", "second")
        done = self.run_cli("done", "1")
        listing = self.run_cli("list")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("已完成", listing.stdout)
        self.assertIn("未完成", listing.stdout)
        self.assertTrue(json.loads(self.data_file.read_text(encoding="utf-8"))[0]["completed"])

    def test_list_status_all_and_default_show_every_task(self):
        self.run_cli("add", "open task")
        self.run_cli("add", "done task")
        self.run_cli("done", "2")

        default_listing = self.run_cli("list")
        all_listing = self.run_cli("list", "--status", "all")

        self.assertEqual(default_listing.returncode, 0, default_listing.stderr)
        self.assertEqual(all_listing.returncode, 0, all_listing.stderr)
        for result in (default_listing, all_listing):
            self.assertIn("open task", result.stdout)
            self.assertIn("done task", result.stdout)

    def test_list_status_open_and_done_filter_tasks(self):
        self.run_cli("add", "open task")
        self.run_cli("add", "done task")
        self.run_cli("done", "2")

        open_listing = self.run_cli("list", "--status", "open")
        done_listing = self.run_cli("list", "--status", "done")

        self.assertEqual(open_listing.returncode, 0, open_listing.stderr)
        self.assertIn("open task", open_listing.stdout)
        self.assertNotIn("done task", open_listing.stdout)
        self.assertEqual(done_listing.returncode, 0, done_listing.stderr)
        self.assertIn("done task", done_listing.stdout)
        self.assertNotIn("open task", done_listing.stdout)

    def test_list_rejects_invalid_status(self):
        result = self.run_cli("list", "--status", "pending")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("invalid choice", result.stderr)
        self.assertIn("all", result.stderr)
        self.assertIn("open", result.stderr)
        self.assertIn("done", result.stderr)
        self.assertFalse(self.data_file.exists())

    def test_missing_and_already_completed_ids_are_errors(self):
        missing = self.run_cli("done", "4")
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("找不到 ID", missing.stderr)
        self.run_cli("add", "first")
        self.assertEqual(self.run_cli("done", "1").returncode, 0)
        repeated = self.run_cli("done", "1")
        self.assertNotEqual(repeated.returncode, 0)
        self.assertIn("已经完成", repeated.stderr)

    def test_invalid_json_is_reported_and_not_overwritten(self):
        self.data_file.parent.mkdir(parents=True)
        original = "{broken json"
        self.data_file.write_text(original, encoding="utf-8")
        result = self.run_cli("add", "new task")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("数据文件损坏", result.stderr)
        self.assertEqual(self.data_file.read_text(encoding="utf-8"), original)


    def test_invalid_json_cli_exits_cleanly_without_traceback(self):
        self.data_file.parent.mkdir(parents=True)
        self.data_file.write_text("{broken json", encoding="utf-8")

        result = self.run_cli("list")
        output = result.stdout + result.stderr

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("数据文件损坏", output)
        self.assertNotIn("Traceback", output)
        self.assertNotEqual(
            self.data_file.resolve(),
            (PROJECT_ROOT / "data" / "tasks.json").resolve(),
        )

    def test_import_csv_appends_tasks_and_keeps_existing_tasks(self):
        self.run_cli("add", "existing")
        csv_path = self.write_csv(
            "title,completed\n整理会议纪要,false\n提交报销,true\n准备周报,false\n"
        )
        result = self.run_cli("import-csv", str(csv_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        tasks = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual([task["id"] for task in tasks], [1, 2, 3, 4])
        self.assertEqual([task["title"] for task in tasks], [
            "existing", "整理会议纪要", "提交报销", "准备周报",
        ])
        self.assertEqual([task["completed"] for task in tasks], [False, False, True, False])

    def test_import_csv_duplicate_import_appends_again(self):
        csv_path = self.write_csv("title,completed\nrepeat,false\n")
        self.assertEqual(self.run_cli("import-csv", str(csv_path)).returncode, 0)
        result = self.run_cli("import-csv", str(csv_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        tasks = json.loads(self.data_file.read_text(encoding="utf-8"))
        self.assertEqual([task["title"] for task in tasks], ["repeat", "repeat"])
        self.assertEqual([task["id"] for task in tasks], [1, 2])

    def test_import_csv_with_header_only_imports_no_tasks(self):
        self.run_cli("add", "existing")
        original = self.data_file.read_text(encoding="utf-8")
        csv_path = self.write_csv("title,completed\n")

        result = self.run_cli("import-csv", str(csv_path))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0", result.stdout)
        self.assertEqual(self.data_file.read_text(encoding="utf-8"), original)

    def test_invalid_csv_does_not_partially_write(self):
        self.run_cli("add", "existing")
        original = self.data_file.read_text(encoding="utf-8")
        csv_path = self.write_csv("title,completed\ngood,true\n ,false\n")
        result = self.run_cli("import-csv", str(csv_path))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.data_file.read_text(encoding="utf-8"), original)

    def test_import_csv_rejects_missing_columns_empty_title_and_bad_status(self):
        invalid_csvs = (
            "title\ntask\n",
            "title,completed\n   ,true\n",
            "title,completed\ntask,TRUE\n",
        )
        for content in invalid_csvs:
            with self.subTest(content=content):
                csv_path = self.write_csv(content)
                result = self.run_cli("import-csv", str(csv_path))
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.data_file.exists())


if __name__ == "__main__":
    unittest.main()
