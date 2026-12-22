# TaskFlow 3.0 最终发布检查

检查日期：2026-12-21
当前提交：`7b9cf68`（`add priority and due dates`）
2.0 基线：`b81cfe3`（`feat: implement TaskFlow 2.0`）

## 通过

- 完整测试通过：32 项全部通过，命令与退出码见验证证据。
- 2.0 旧 JSON 升级演练通过：旧记录缺少 priority/due 时可由 list、stats、report 读取；三个纯读取命令后 JSON 原始字节不变。再执行 add 后旧记录保存为 `priority=normal`、`due=null`，新记录的 high priority 和 due 正确写入。
- add/list/stats/report 冒烟命令全部退出码 0；报告文件存在并包含新任务 priority/due。全部使用临时数据路径和临时报告路径。
- README、CHANGELOG、RELEASE_NOTES 对 priority/due、默认排序、旧 JSON 缺字段处理、纯读取不写回及逾期规则的描述相符。README 测试说明区分了 Windows 实测命令与其他系统示例，没有声称未验证的平台已通过。
- `git diff --check` 通过。对本次变更文档、状态文件、计划文件、业务代码和测试文件执行密钥/个人路径模式搜索，没有匹配结果。

## 阻塞

- **工作区未清洁。** `git status --short --untracked-files=all` 显示 `README.md`、`STATUS.md`、`taskflow.py`、`tests/test_taskflow.py` 有未提交修改，`CHANGELOG.md`、`RELEASE_NOTES.md` 是未跟踪文件。发布内容尚未形成可追溯提交快照，因此当前不能判定为可发布状态。
- **发布检查期间发现被忽略目录。** `git status --short --ignored` 显示 `__pycache__/`、`tests/__pycache__/` 和 `data/`。缓存目录确实存在但不在 Git 变更中；`data/` 内容未检查，因为项目要求不得读取可能含个人数据的默认任务文件。目录内容及其是否包含真实数据标为 **unknown**。这些路径没有在本次验证中打开或写入。

## 提醒

- 本次完整测试和 CLI 演练仅在 Windows 环境实际执行。README 中 macOS、Linux、WSL2 命令未在相应系统实测，跨平台结果为 **unknown**。
- 本次完整测试命令：`py -m unittest discover -s tests -v`。结果 32 项通过，`OK`，退出码 0。
- 2.0 旧数据和 CLI 冒烟均在临时目录完成；临时目录由 Python `TemporaryDirectory` 清理。没有用默认 `data/tasks.json` 做测试。
- 2.0 升级演练只覆盖了缺少 priority/due 的代表性旧记录，以及写命令补齐默认字段的路径；不能据此声称覆盖所有历史数据形状。
- 扫描只针对仓库内列出的文本源文件和文档，不读取被忽略的 `data/` 文件内容。密钥或真实数据是否存在于该目录为 **unknown**。

## 验证证据

| 命令/检查 | 实际结果 | 退出码 |
| --- | --- | ---: |
| `py -m unittest discover -s tests -v` | 32 项通过，`OK`；Windows 环境 | 0 |
| Python 临时目录演练：先写入缺少 priority/due 的旧 JSON，再运行 `taskflow.py --data <临时文件> list`、`stats`、`report --output <临时报告>` | 三条命令均无 stderr；旧 JSON 字节保持不变 | 各 0 |
| 同一演练运行 `taskflow.py --data <临时文件> add "priority smoke" --priority high --due 2026-12-31`、`list`、`stats`、`report --output <临时报告>` | 四条命令均无 stderr；旧记录写后为 normal/null，新记录为 high/2026-12-31；报告含 priority 和 due | 各 0 |
| `rg -n 'priority|due|排序|逾期|report|测试|Windows|Linux|macOS|WSL' README.md CHANGELOG.md RELEASE_NOTES.md` | 输出中的命令、排序、日期与兼容说明相符；平台声明注明未验证 | 0 |
| `rg` 密钥与绝对路径模式搜索（README、CHANGELOG、RELEASE_NOTES、STATUS、PLAN、taskflow.py、tests/test_taskflow.py） | 无匹配。搜索模式覆盖常见 key/secret/password/token、私钥标记及 Windows 用户目录、`/home/`、`/Users/` 路径 | 无匹配（rg 返回 1） |
| `git diff --check` | 无空白错误；Git 提示 `STATUS.md`、测试文件 LF 将来可能转换为 CRLF | 0 |
| `git status --short --untracked-files=all` | 工作区不干净：4 个已跟踪文件修改，2 个发布文档未跟踪 | 0 |
| `git status --short --ignored` | 显示被忽略的 `__pycache__/`、`tests/__pycache__/`、`data/`；未读取目录内容 | 0 |

本次唯一写入为更新 `RELEASE_CHECK.md`。没有修改业务代码，没有提交、打标签、推送或发布。
