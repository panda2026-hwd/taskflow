# Changelog

## 3.0 — 2026-12-18

- `add` 支持 `--priority low|normal|high`，默认 `normal`；支持可选 `--due YYYY-MM-DD`，只接受有效的 ISO 日历日期。
- `list` 展示优先级和截止日期。默认排序改为未完成任务优先，其次按 high、normal、low 排序；同优先级下有截止日期的任务优先并按日期升序，最后按任务 ID 升序。
- `stats` 增加逾期未完成任务数；Markdown 报告展示 priority、due 和 `[OVERDUE]` 标记。
- 兼容缺少 priority 或 due 字段的旧 JSON 记录：读取时分别按 `normal` 和无截止日期处理。纯读取命令不写回 JSON；已存在但非法的字段会报错。
- 修复报告生成跨午夜时摘要与明细可能采用不同日期的问题；每份报告使用一个参考日期。
- README 示例为命令指定 `scratch` 数据文件，报告输出也写入该目录，避免示例操作默认任务文件。
