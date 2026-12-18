# TaskFlow 3.0 状态

- **当前状态：阶段三完成，3.0 计划内实现完成。**
- **阶段一：** 新建/导入任务含默认 priority/due；旧字段缺失时内存补齐；非法值明确报错；纯读取不改写 JSON。
- **阶段二：** add 接受优先级和可选截止日期；list 展示字段、无日期显示“无”，并按状态、优先级、日期、任务 ID 顺序排序。
- **阶段三：** stats 显示逾期未完成数；report 每条任务展示 priority/due，并只标记逾期未完成任务；stats/report 共用 `is_overdue` 判断，业务函数支持注入参考日期。
- **测试：** 使用固定参考日 `2026-06-15` 验证 6 月 14 日未完成任务逾期、6 月 15 日未完成任务不逾期、已完成过期任务不逾期；验证摘要逾期数与报告标记数相同。
- **修改文件：** `taskflow.py`、`tests/test_taskflow.py`、`README.md`、`STATUS.md`。此前已有的 `PLAN.md` 工作区修改保留。
- **实际验证命令：** `py -m unittest tests.test_taskflow -v`：30 项通过；`py -m unittest discover -s tests -v`：30 项通过；`git diff --check`：通过。
- **真实升级演练：** 临时旧格式 JSON 执行 `list`、`add new priority task --priority high --due 2026-12-31`、`stats`、`report --output <临时报告路径>`，每条命令退出码均为 0；报告内容已核对，临时数据和报告已清理。PowerShell 捕获的中文 CLI 文本显示乱码，UTF-8 报告文件内容正常。
- **下一步：** TaskFlow 3.0 计划内实现与验收完成。
