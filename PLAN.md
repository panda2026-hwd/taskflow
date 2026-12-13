# TaskFlow 2.0 计划

## 目标

- 为 `list` 增加状态筛选，新增统计和 Markdown 报告命令。
- 兼容现有 JSON 数据，只使用 Python 标准库。
- 更新自动化测试和 README。

## 非目标

- 不改变 JSON 格式，不引入第三方依赖或报告模板系统。
- 不增加任务编辑、删除、截止日期、标签或网络功能。

## 里程碑

### 1. 筛选

增加 `list --status all|open|done`，默认 `all`；同步测试和 README。

- 验收：默认列出所有任务；筛选状态正确；未知值被拒绝；空结果正常提示；不修改数据。
- 验证：`py -m unittest tests.test_taskflow -v`；用临时 `--data` 分别运行 `list`、`list --status open`、`list --status done`。

### 2. 统计

增加 `stats`，显示总数、已完成、未完成和完成率。

- 验收：计数正确；非空完成率显示两位小数百分比；空列表显示 `0%`；不修改数据。
- 验证：`py -m unittest tests.test_taskflow -v`；对空数据和混合状态数据运行 `stats`。

### 3. 报告

增加 `report --output <path>`，输出固定结构：标题、生成时间、统计摘要、未完成任务、已完成任务；沿用数据顺序并转义 Markdown 标题字符。

- 验收：报告结构和统计正确，空列表可生成；目标文件可覆盖；父目录不存在时清晰报错且不创建；JSON 读取或报告写入失败时返回非零退出码；不使用模板系统。
- 验证：`py -m unittest tests.test_taskflow -v`；使用临时数据和输出路径检查报告内容、退出码，以及不存在父目录的错误行为。

### 4. 总体验收

完善跨平台 README 示例，核对 CLI 帮助、参数位置和完整行为。

- 验收：相关及完整测试通过；临时数据端到端验证 `add`、`done`、三种 `list`、`stats`、`report`；记录实际输出和退出码；不读写默认 `data/tasks.json`；Git diff 与预期一致。
- 验证：`py -m unittest discover -s tests -v`；用临时 `--data` 串行执行上述命令并检查生成报告；检查 `git diff`。
