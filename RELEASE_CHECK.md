# TaskFlow 2.0 发布前检查

检查日期：2026-12-16

检查范围：本次多 Agent 只读审查发现的问题、主 Agent 修复及本次实际验证。
发布决定：本次确认的两个缺陷已修复并通过回归验证；Windows 真实终端编码及旧格式自动回归仍需补充验证。本次未提交、打标签、推送或发布。

## 已证实问题与修复

### 1. 报告输出可能覆盖任务 JSON（高）

- 发现：`report --output` 指向 `--data` 同一路径时，CLI 会将任务 JSON 替换为 Markdown 报告。
- 复现：在系统临时目录创建有效任务 JSON，运行 `py taskflow.py --data $p report --output $p`。
- 修复：`taskflow.py` 的 `write_report` 比较解析后的数据路径和输出路径；相同时抛出 `TaskDataError` 并返回非零退出码。README 已说明限制。
- 回归覆盖：`tests/test_taskflow.py::test_report_rejects_output_that_matches_data_file` 验证失败退出、错误提示以及任务文件内容保留。

### 2. 畸形任务记录可能触发 traceback（中）

- 发现：顶层为数组但元素非对象，或任务缺少/错误类型的 `id`、`title`、`completed` 字段时，下游直接索引字段会抛出未处理异常。
- 复现：临时 JSON 内容为 `[{"id":1,"title":"audit"}]`，运行 `py taskflow.py --data $p stats`，得到 `KeyError: 'completed'` traceback，退出码 1。
- 修复：`load_tasks` 现在验证每条记录为对象，并校验 `id` 为整数（不接受布尔值）、`title` 为字符串、`completed` 为布尔值；无效数据转换为 `TaskDataError`。
- 回归覆盖：`tests/test_taskflow.py::test_malformed_task_record_is_reported_without_traceback` 验证非零退出、格式错误信息及无 traceback。

## 验证证据

| 命令/检查 | 观察结果 | 退出码 |
| --- | --- | ---: |
| 临时有效 JSON：`py taskflow.py --data $p report --output $p`（修复前复现） | 报告创建成功，原 JSON 被 Markdown 覆盖 | 0 |
| 临时畸形 JSON：`py taskflow.py --data $p stats`（修复前复现） | `KeyError: 'completed'` traceback | 1 |
| `py -m unittest tests.test_taskflow.TaskFlowTests.test_report_rejects_output_that_matches_data_file tests.test_taskflow.TaskFlowTests.test_malformed_task_record_is_reported_without_traceback -v` | 2 项通过 | 0 |
| `py -m unittest discover -s tests -v` | 21 项通过，`OK` | 0 |
| `git diff --check` | 通过；README 有 LF/CRLF 转换提示，无空白错误 | 0 |

临时复现和测试均未读取或覆盖 `data/tasks.json`。首次报告覆盖复现使用了带 BOM 的临时 JSON，输入被正确拒绝；随后改用 ASCII 编码的有效 JSON 成功复现。测试框架使用项目内自动创建并清理的临时目录。

## 尚待验证

- Windows PowerShell/命令提示符真实交互环境的中文显示未验证。自动测试设置 `PYTHONIOENCODING=utf-8`，不代表终端显示行为。
- 旧版 JSON 数据格式只有 `STATUS.md` 中的历史手工验证，没有自动回归 fixture；本次未重新验证旧数据兼容。
- 本次修复验证了缺少 `completed` 字段的记录；记录不是对象、缺少 `id`/`title` 或字段类型错误的回归用例仍未逐项覆盖。
- 报告输出为目录、权限拒绝等其他写入失败路径未在本次执行验证。

## 工作区与边界

- 本次变更：`taskflow.py`、`tests/test_taskflow.py`、`README.md`、`RELEASE_CHECK.md`。
- 检查前 Git 状态为 `main...origin/main` 且干净；检查后仅上述审查修复和报告文件有改动。
- 未修改、读取或清理 `tests/tasks.json`、`report/report.md` 等其他数据/报告文件。
- 未提交、打标签、推送或发布。
