# TaskFlow 3.0

TaskFlow 3.0 为任务增加优先级和可选截止日期，并在列表、统计和 Markdown 报告中展示相关信息。

## 主要变化

- 新任务可使用 `--priority low|normal|high` 指定优先级，默认值为 `normal`。
- 新任务可使用 `--due YYYY-MM-DD` 指定有效日历日期；截止日期可以省略。
- `list` 默认先列未完成任务，再按优先级 high、normal、low 排序；同优先级下有截止日期的任务在前，日期早的在前，最后按 ID 升序。`--status` 过滤后仍采用相同排序。
- `stats` 显示逾期未完成任务数。Markdown 报告展示优先级、截止日期和 `[OVERDUE]` 标记。

## 数据兼容与逾期规则

旧 JSON 记录缺少 `priority` 时按 `normal` 读取，缺少 `due` 时按无截止日期读取。`list`、`stats`、`report` 等纯读取操作不会写回任务 JSON；后续主动执行写命令时，数据会按当前格式保存。已存在但非法的 priority 或 due 会明确报错，不会静默替换默认值。

任务只有在未完成且截止日期早于本地当天时才逾期；截止当天不算逾期，已完成任务不算逾期。报告在一次生成过程中使用同一参考日期，保持摘要计数与明细标记一致。

## 验证记录

- 已实际验证的系统：Windows 环境。
- 完整测试命令：`py -m unittest discover -s tests -v`；32 项通过，退出码 0。
- 已用临时数据文件验证 priority/due 添加、列表、统计和报告相关行为；没有使用默认 `data/tasks.json` 做测试或调试。
- README 中的 macOS、Linux、WSL2 命令为示例，未据此声称这些系统已验证。

## 已知限制

- 截止日期使用本地日历日期，没有时区或提醒功能。
- 报告输出目录必须预先存在。
- CSV 导入接受 `title` 和 `completed` 列；导入文件必须位于项目工作区内。
- 旧记录的兼容范围是缺少 priority/due 字段；已有非法字段仍会被拒绝。
