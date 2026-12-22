# TaskFlow 3.0 状态

## 实现与提交基线

- TaskFlow 2.0 基线提交：`b81cfe3`（`feat: implement TaskFlow 2.0`）。
- 当前 3.0 功能提交：`7b9cf68`（`add priority and due dates`，2026-12-18）。
- 3.0 计划内 priority/due、排序、逾期统计和 Markdown 报告已实现。两项 Review 发布阻塞已在当前工作区修复，尚未提交：报告生成固定一个参考日期；README 命令示例改用 `scratch` 数据路径及报告输出路径。

## Review 处理

- **已接受并修复：** 报告跨本地午夜时摘要与明细可能使用不同日期。新增跨午夜回归测试，证明修复前失败、修复后通过。
- **已接受并修复：** README 的写入示例原先会使用默认 `data/tasks.json`，报告输出也不在示例隔离目录。示例现指定 `scratch/tasks.json`，报告输出到 `scratch/task-report.md`；新增文档回归测试。
- **已延期的结构建议：** 统一 CLI 与 JSON 的日期解析路径；统一 list 与 report 的排序策略；拆分旧 JSON 加载时的校验与默认字段补齐。当前行为有测试覆盖，这些调整可能触及已有 CLI/JSON/报告契约，留待相应需求出现时处理。

## 当前行为边界

- 新任务支持 `--priority low|normal|high`（默认 `normal`）和可选的 `--due YYYY-MM-DD`。
- list 排序为未完成优先、high/normal/low、有 due 优先且日期升序、最后 ID 升序。
- 旧 JSON 缺少 priority/due 时分别按 `normal`/无日期读取；非法已存在字段报错。纯读取命令不写回 JSON；主动写命令可以保存为当前格式。
- 逾期定义为未完成且 due 早于本地当天；截止当天不逾期，已完成任务不逾期。一次报告使用同一个参考日期。

## 最近验证

- **系统：** Windows 环境；没有据此声称 macOS、Linux 或 WSL2 已验证。
- **完整测试：** `py -m unittest discover -s tests -v`，32 项通过，退出码 0（2026-12-20）。
- **Review 回归：** `py -m unittest tests.test_taskflow.TaskFlowTests.test_report_uses_one_reference_date_when_midnight_passes -v` 通过；`py -m unittest tests.test_taskflow.TaskFlowTests.test_readme_command_examples_use_isolated_data_and_report_paths -v` 通过。
- **README 原始风险复现：** 在临时工作目录运行 `python taskflow.py add "README smoke task"`，退出码 0，数据只创建在该临时目录下的默认 `data/tasks.json`；工作区默认数据未用于复现。
- 测试与复现没有读取或覆盖项目默认 `data/tasks.json`。

## 已知限制

- 截止日期是本地日历日期；没有时区配置或提醒。
- report 输出目录必须预先存在。
- CSV 导入要求 `title`、`completed` 列，且输入文件必须位于项目工作区内。
- 旧 JSON 兼容缺少 priority/due 字段；非法字段仍会明确报错。
- README 中其他系统的命令是使用示例，不是该系统上的验证记录。
