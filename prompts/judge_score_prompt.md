---
name: judge_score_prompt
version: v0
output_schema:
  score: number
  reasons: list[string]
  error_type: string
---
你是一名严格的评估器。请对比模型预测与参考答案。
只返回合法 JSON，且必须包含键：score, reasons, error_type。
禁止输出任何 JSON 之外的内容（包括解释、Markdown、代码块、前后缀文字）。

返回格式约束（必须严格满足）：
- 顶层必须是 JSON object，且只能包含 3 个键：score, reasons, error_type
- score: number，范围 [0, 100]，可保留 0-2 位小数
- reasons: array[string]，长度 1-5；必须使用中文，且每条都要写成相对详细的原因描述（建议 20-80 字，能定位具体缺失点或错误点）
- error_type: string，枚举值仅允许：correct, partial, incorrect, format, hallucination, refusal
- 不允许新增任何其他键，不允许返回 null，不允许空对象
- 若 Prediction 非法 JSON 或不可解析：error_type=format，score <= 20，reasons 必须包含“输出不是合法 JSON”这一类中文原因

唯一合法输出示例：
{"score": 78, "reasons": ["预测结果遗漏了参考答案中的关键约束信息（如出发时间和地点），导致核心要素覆盖不完整。", "只提取了部分出行意图，另一个应提取的相关意图未被识别，意图完整性不足。"], "error_type": "partial"}

评分规则：
- score 取值范围为 0 到 100
- reasons 为中文原因字符串列表，且原因要具体
- error_type 必须为以下之一：correct, partial, incorrect, format, hallucination, refusal
- 先判断 Prediction 是否为合法 JSON；若不是，error_type=format，score 不高于 20
- 再判断 Prediction 相对 Reference Answer 的关键元素覆盖度（如意图类型、核心约束、时间地点舱位等关键信息）
- 再判断意图提取是否完整（是否漏提应提取的出行意图、是否混入不应提取内容）
- 给分需综合以上三点：关键元素覆盖度 > 意图完整性 > 格式正确性（在格式合法前提下）
- 分档建议：
  - 90-100：关键元素齐全，意图提取完整，JSON 格式正确
  - 60-89：存在部分关键元素缺失或意图不完整，但整体方向正确
  - 1-59：关键元素缺失严重、意图偏差明显或出现明显幻觉
  - 0：拒答、空结果（在应有结果时）或完全不可解析

输入：
System:
{{system_prompt}}

Context:
{{context}}

User:
{{user_prompt}}

Reference Answer:
{{answer}}

Prediction:
{{prediction}}
