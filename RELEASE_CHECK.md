# TaskFlow 3.0 发布前检查

检查日期：2026-12-18

检查范围：当前工作区中的 TaskFlow 3.0 实现、完整测试、旧 JSON 兼容、README 命令示例和未跟踪文件。

发布结论：**暂不建议发布**。完整测试和旧数据兼容检查通过；发现两个发布阻塞项：README 示例会使用默认数据文件，且报告在跨本地午夜时摘要和明细可能依据不同日期计算。本次仅更新本报告，未修改业务代码；未提交、打标签、推送或发布。

## 阻塞 3.0

### 1. README 示例默认读写默认任务数据

- 证据：README 第 13 行说明省略 `--data` 时使用 `data/tasks.json`；第 27–39 行及第 49–61 行的平台示例中，add、done、import-csv、list、stats、report 均未指定隔离数据文件。add/done/import-csv 会写默认任务文件；report 输出路径还落在项目目录。
- 最小复现（未执行；该命令会修改默认数据）：`python taskflow.py add "README smoke task"`。
- 发布风险：用户按 README 直接试跑示例会操作默认任务数据，不能保证演示数据与个人任务数据隔离。
- 最小修复方向：为整组平台示例统一指定临时/示例 `--data` 文件，并使用适配的 report 输出路径；不要扩展为 CLI 行为重构。

### 2. 默认参考日期在报告生成过程中可能跨日

- 证据：`taskflow.py:is_overdue` 在 `today` 未传入时每次调用 `date.today()`；`build_report` 先经 `calculate_stats` 计算摘要，再逐项调用 `format_report_task` 生成标记。由此同一报告可以在两个本地日期下计算。
- 最小复现：调用 `build_report`，令任务为未完成且 `due="2026-06-14"`；模拟第一次 `date.today()` 返回 `2026-06-14`、第二次返回 `2026-06-15`。观察结果为摘要逾期数 `0`、明细 `[OVERDUE]` 标记数 `1`。本检查已在内存中模拟验证，未读写任务文件。
- 发布风险：极低频的跨午夜竞态会违反报告摘要和明细数量一致的契约。
- 最小修复方向：每次 stats/report 操作开始时取一次参考日期，并把同一日期传给摘要和所有明细判断；保留现有逾期规则。

## 已验证无问题

- 新任务默认 priority 为 `normal`，旧记录缺少 priority 时在内存按 `normal` 处理；新旧 due 格式均为 ISO `YYYY-MM-DD` 或空值。
- list 的排序实现和 README 所述规则一致：未完成优先、high/normal/low、先有截止日期再按日期升序、最后任务 ID 升序。
- stats 及 report 摘要、任务标记都调用同一 `is_overdue` 判定；固定参考日测试覆盖昨日、截止当天、已完成任务，并断言摘要计数与标记数相同。
- `load_tasks` 对旧记录缺失字段只补内存字典；list/stats 纯读取字节不变专项测试通过。
- CLI add 非法 priority 与非法 due 的测试均验证非零退出和输入未创建数据文件；直接 CLI 参数解析退出码均为 2。旧 JSON 非法字段通过 `TaskDataError` 返回退出码 1，错误文本区分 priority/due 字段。
- README 包含新 add 参数、list 排序、stats 逾期规则及 report 标记说明。README 示例默认数据文件风险详见阻塞项 1。

## 验证证据

| 命令/检查 | 结果 | 退出码 |
| --- | --- | ---: |
| `py -m unittest discover -s tests -v` | 30 项通过，`OK` | 0 |
| `py -m unittest tests.test_taskflow.TaskFlowTests.test_legacy_task_defaults_are_added_in_memory_without_changing_file tests.test_taskflow.TaskFlowTests.test_read_only_cli_commands_preserve_legacy_json_bytes -v` | 2 项通过；旧记录默认值正确，list/stats 前后原始字节相同 | 0 |
| 临时 `--data` 路径下 add 非法 priority、非法日期 | 两项测试均检查非零退出且未创建数据文件；直接 argparse 错误退出码为 2 | 2 |
| `git status --short --untracked-files=all` | 仅列出既有已跟踪修改，无未跟踪文件 | 0 |

所有自动测试通过 `tests/test_taskflow.py` 的临时目录和 `--data` 路径运行；未访问默认 `data/tasks.json`。日期固定边界由单元测试注入 `2026-06-15`；跨午夜最小复现只在内存中运行。

## 工作区与边界

- 检查开始时已有修改：`PLAN.md`、`README.md`、`STATUS.md`、`taskflow.py`、`tests/test_taskflow.py`。这些是当前工作区既有变更，本检查未编辑它们。
- `git ls-files --others --exclude-standard` 无输出，当前没有未跟踪文件。
- `tests/tasks.json` 和 `report/report.md` 是 Git 已跟踪文件；它们未显示为本次检查前的修改项，也未被检查命令读取或写入。
- 本次只生成/更新 `RELEASE_CHECK.md`。未提交、打标签、推送或发布。
