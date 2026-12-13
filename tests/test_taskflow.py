import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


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
