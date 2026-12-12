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
        self.temp_dir = tempfile.TemporaryDirectory()
        self.data_file = Path(self.temp_dir.name) / "nested" / "tasks.json"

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


if __name__ == "__main__":
    unittest.main()
