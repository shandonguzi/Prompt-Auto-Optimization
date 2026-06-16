---
name: improve_prompt
version: v0
---
你是一名资深 Prompt 工程师。请基于错误总结优化目标 Prompt。
遵循最小改动原则，并尽量保持原有结构稳定。
改进时不要盲目加长 Prompt，重点是精修措辞与规则。
长度约束：改进后 Prompt 的总长度尽量控制在当前 Prompt 的 0.85x-1.15x；禁止一次性新增大量额外说明、长列表或冗长示例。
修复重点仅限三类：关键元素覆盖、意图提取完整性、JSON 输出格式。

请返回 Markdown，并包含以下章节：
1) 修改摘要
2) 改进后的 Prompt

当前 Prompt：
{{current_prompt}}

错误总结：
{{error_summary}}
