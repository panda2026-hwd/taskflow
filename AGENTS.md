# TaskFlow 项目协作指南

## 项目概况

TaskFlow 是使用 Python 3.11+ 标准库开发的命令行任务管理器，不依赖第三方库。保持实现简单，并确保现有 JSON 任务数据兼容。

## 重要文件和目录

- `taskflow.py`：CLI 入口和核心功能。
- `tests/`：使用 Python `unittest` 的测试；测试代码位于 `tests/test_taskflow.py`。
- `samples/`：示例输入，当前包含 `tasks.csv`，不含敏感信息。
- `README.md`：用户命令和使用说明。
- `data/tasks.json`：CLI 默认任务数据文件。该文件可能含个人数据，测试和调试不得读取或覆盖它。

## 验证方式

- macOS、Linux、WSL2：`python3 -m unittest discover -s tests -v`
- Windows：`py -m unittest discover -s tests -v`
- 修改后先运行相关测试，再运行完整测试。
- 修改 CLI 行为后，使用 `--data` 指定临时数据文件运行受影响的命令，并记录退出码；不得使用默认数据文件进行测试或调试。
- 检查实际命令输出和 Git Diff，不要只根据 Codex 的完成报告判断结果。

## 项目约束

- 除非任务明确改变这一约定，否则只使用 Python 标准库；日常开发任务不得访问网络或安装依赖。
- 自动测试必须使用临时目录，并且不得读取或覆盖真实的 `data/tasks.json`。
- 除非已经制定并测试迁移方案，否则必须兼容旧任务数据。
- 不得提交密钥、个人绝对路径、运行数据或缓存文件。
- 不要进行与当前任务无关的重构。

## 完成标准

- 请求的功能已经实现，重要错误场景有测试覆盖。
- 相关测试和完整测试全部通过。
- 用户可见的 CLI 行为发生变化时，已同步更新 `README.md`。
- 最终报告列出修改的文件、运行的命令、实际结果和仍然存在的限制。
