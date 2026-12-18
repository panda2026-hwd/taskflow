# TaskFlow

TaskFlow 是一个本地命令行任务管理工具，支持添加任务、查看任务和按 ID 完成任务。需要 Python 3.11 或更高版本，只使用 Python 标准库。

## 命令格式

报告输出路径不得与任务 JSON 数据文件相同，以免覆盖任务数据。

```text
python taskflow.py [--data <数据文件>] <子命令> [参数]
```

省略 `--data` 时，任务保存到项目目录下的 `data/tasks.json`。数据文件不存在时按空任务列表处理；首次写入会自动创建父目录。可以用 `--data` 指定其他 JSON 文件。

- `add <任务标题> [--priority low|normal|high] [--due YYYY-MM-DD]`：添加任务，标题中的空格会保留；优先级默认 `normal`，截止日期可省略，提供时必须是有效日期。
- `list [--status all|open|done]`：按状态列出任务并显示优先级和截止日期；无截止日期显示为“无”。默认 `all` 列出全部；`open` 仅列未完成，`done` 仅列已完成。排序依次为未完成优先、优先级 high/normal/low、截止日期有日期优先且从早到晚、任务 ID 升序。没有匹配任务时显示提示。
- `stats`：显示任务总数、已完成数、未完成数、完成率和逾期未完成数；仅未完成且截止日期早于今天的任务逾期，截止当天不逾期；空列表完成率显示 `0%`。
- `report --output <路径>`：导出包含生成时间、统计摘要及按状态分组任务的 Markdown 报告。每条任务显示优先级和截止日期，无日期显示“无”；仅逾期未完成任务标记 `[OVERDUE]`。输出目录必须已存在。
- `done <任务ID>`：将指定任务标记为完成。不存在的 ID 和已完成任务会显示错误并返回非零退出码。
- `import-csv <CSV文件>`：从工作区内明确指定的 CSV 导入任务。CSV 必须包含 `title` 和 `completed` 两列；标题会去掉首尾空格，完成状态只接受 `true` 或 `false`。整份文件验证通过后才会追加到现有任务。重复导入会再次追加，不做重复任务去重。

每条任务包含 ID、标题、完成状态、带时区的 ISO 8601 创建时间、优先级和可选截止日期。

## macOS、Linux 与 WSL2

在项目根目录运行：

```sh
python3 taskflow.py add "Prepare weekly plan"
python3 taskflow.py add "Submit report" --priority high --due 2026-12-31
python3 taskflow.py list
python3 taskflow.py list --status open
python3 taskflow.py list --status done
python3 taskflow.py stats
python3 taskflow.py report --output ./task-report.md
python3 taskflow.py done 1
python3 taskflow.py import-csv samples/tasks.csv
```

标题带空格时用引号括起，例如 `"Prepare weekly plan"`。指定数据文件：

```sh
python3 taskflow.py --data ./scratch/tasks.json add "Review project notes"
```

## Windows

在项目根目录的 PowerShell 或命令提示符运行：

```powershell
python taskflow.py add "Prepare weekly plan"
python taskflow.py add "Submit report" --priority high --due 2026-12-31
python taskflow.py list
python taskflow.py list --status open
python taskflow.py list --status done
python taskflow.py stats
python taskflow.py report --output .\task-report.md
python taskflow.py done 1
python taskflow.py import-csv samples\tasks.csv
```

标题带空格时用双引号括起。指定数据文件：

```powershell
python taskflow.py --data .\scratch\tasks.json add "Review project notes"
```

## 运行测试

测试使用独立临时目录，不读写默认的 `data/tasks.json`：

```text
python -m unittest discover -s tests
```
