# 自动优化 Prompt 工程（Python）设计文档

## 1. 背景与目标

### 1.1 背景

在“意图识别 / 任务规划 / 多 Agent 路由”等场景中，Prompt 的质量直接决定输出稳定性与可控性。人工迭代通常存在：

* 评估口径不统一（主观判断、难以复现）
* 迭代链条长（定位问题→总结规律→改写→回归验证）
* 难以沉淀（Prompt 版本、数据、评估结果无法系统化留存）

### 1.2 目标

构建一个可复用的 **Prompt 自动优化工程**，实现：

* 统一的数据格式输入（xlsx/csv）
* 兼容多模型（OpenAI / Claude / Qwen 等）
* 以“预测→打分→错误总结→改进”为闭环的自动迭代
* 全过程可审计（日志 + 结果落盘 + Prompt 版本管理）
* 可扩展（新增模型、评分器、优化策略、数据字段）

---

## 2. 总体架构概览

### 2.1 模块清单（对应你的要求）

1. **LLM 管理模块**：统一封装 OpenAI / Claude / Qwen 调用（含 url、api_key 等配置）
2. **Prompt 管理模块**：用 Markdown 管理各类 Prompt（待优化、评分、错误总结、优化）
3. **数据模块**：读取 xlsx/csv，要求字段 `system_prompt、user_prompt、answer`
4. **优化模块**：四大组件 Predictor / Calculator / ErrorExtractor / Improver
5. **日志模块**：直观打印并落盘各项输出，展示优化效果
6. **结果处理模块**：记录每次迭代的 Prompt、预测、打分、报告、配置快照

### 2.2 数据流（闭环）

```
Prompt(v_k)
   ↓
Predictor：对测试集生成 y_pred
   ↓
Calculator：对 (y_pred, answer) 打分，得到 score_i + 总分
   ↓
ErrorExtractor：抽取低分样本，总结错误模式与 Prompt 缺陷
   ↓
Improver：基于缺陷与约束生成改进 Prompt(v_{k+1})
   ↓
循环回归验证：用 v_{k+1} 重跑 Predictor/Calculator，若达到预先设定的阈值则接受，停止优化，否则开启新一轮循环
   ↓
落盘：版本化保存所有中间产物
```

---

## 3. 目录结构与文件路径设计

建议采用“工程化 + 产物可追溯”的结构：

```
autoprompt_opt/
  README.md
  pyproject.toml
  configs/
    default.yaml
    providers/
      openai.yaml
      claude.yaml
      qwen.yaml
  prompts/
    target_prompt.md            # 待优化 Prompt（主 Prompt）
    judge_score_prompt.md       # Calculator 用：评分 Prompt
    error_summary_prompt.md     # ErrorExtractor 用：错误总结 Prompt
    improve_prompt.md           # Improver 用：优化 Prompt
  data/
    samples/                    # 示例数据
  src/
    autoprompt_opt/
      __init__.py
      cli.py                    # 命令行入口
      pipeline/
        optimize_runner.py       # 主循环与策略编排
        evaluator.py             # 评估聚合（macro/micro）
      llm/
        base.py                  # 抽象接口：ChatModel
        registry.py              # Provider 注册与工厂
        openai_client.py         # OpenAI 适配
        claude_client.py         # Claude 适配
        qwen_client.py           # Qwen 适配（openai-compatible 或自定义）
        cache.py                 # 请求缓存（可选）
        rate_limiter.py          # 限流/重试（可选）
      prompt/
        loader.py                # Markdown Prompt 读取与变量渲染
        schema.py                # Prompt 类型与元信息
        versioning.py            # Prompt 版本号与 diff（可选）
      dataio/
        reader.py                # csv/xlsx 读取与校验
        schema.py                # 数据行结构定义
        splitter.py              # train/valid/test 切分（可选）
      optimize/
        predictor.py
        calculator.py
        error_extractor.py
        improver.py
        selectors.py             # 低分样本选择策略
      logging/
        logger.py                # console + file
        report.py                # 生成 markdown/html 报告（可选）
      results/
        writer.py                # 落盘写入（结构化）
        models.py                # Result 数据结构
      utils/
        jsonl.py
        hashing.py
        time.py
  runs/
    2026-03-05_001/              # 每次运行一个 run 目录
      config_snapshot.yaml
      prompts/
        v0.md
        v1.md
        ...
      iter_000/
        predictions.jsonl
        scores.csv
        low_score_cases.jsonl
        error_summary.md
        improved_prompt.md
        console.log
      iter_001/
        ...
      summary.md                 # 本次 run 总结
```

---

## 4. 各模块详细设计

## 4.1 LLM 管理模块（src/autoprompt_opt/llm/*）

### 4.1.1 设计思路

* 用 **适配器模式** 屏蔽不同厂商 SDK 差异，统一成一个 `ChatModel` 接口：

  * 输入：messages（system/user/assistant）
  * 输出：content（字符串）+ usage（token）
* 通过 `registry + factory` 动态选择 provider（openai/claude/qwen）
* 支持配置化（url、api_key、model、temperature、max_tokens、timeout、retries）

### 4.1.2 核心接口

* `ChatModel.generate(messages, **gen_kwargs) -> LLMResponse`
* `LLMResponse`：`content`, `raw`, `usage`, `latency_ms`, `model`

### 4.1.3 OpenAI / Claude / Qwen 兼容策略

* **OpenAI**：标准 chat.completions 或 responses API（封装统一 messages）
* **Claude**：将 messages 映射到 Anthropic 的输入结构（system + messages）
* **Qwen**：

  * 若使用 OpenAI-compatible 网关（常见做法）：复用 OpenAIClient，仅切换 `base_url + model`
  * 若是自定义 HTTP：独立 `qwen_client.py`，但对外仍实现 `ChatModel`

### 4.1.4 配置示例（configs/providers/qwen.yaml）

* `base_url`: 你的 Qwen 网关地址
* `api_key`: token
* `model`: Qwen 系列模型名
* `default_gen`: temperature/top_p/max_tokens 等

> 关键点：**优化环节（Improver / ErrorExtractor / Calculator）可以用更强模型**，而 **Predictor** 用目标模型（Qwen）贴近真实部署。

---

## 4.2 Prompt 管理模块（src/autoprompt_opt/prompt/* + prompts/*.md）

### 4.2.1 设计思路

* 所有 Prompt **用 Markdown 存储**，便于版本控制（git diff）与人工审阅
* Prompt 分为 4 类（与你的模块一一对应）：

  1. `target_prompt.md`：待优化 Prompt（Predictor 使用）
  2. `judge_score_prompt.md`：评分 Prompt（Calculator 使用）
  3. `error_summary_prompt.md`：错误总结 Prompt（ErrorExtractor 使用）
  4. `improve_prompt.md`：优化 Prompt（Improver 使用）

### 4.2.2 Prompt 格式建议

* Markdown 顶部允许一个轻量 YAML Front Matter（可选）：

  * name、version、intended_model、constraints、output_schema
* 正文为 Prompt 内容，可包含模板变量：

  * `{{system_prompt}}`, `{{user_prompt}}`, `{{answer}}`, `{{prediction}}`, `{{error_summary}}`

### 4.2.3 Loader 功能

* `PromptLoader.load(path) -> PromptTemplate`
* `PromptTemplate.render(**kwargs) -> str`

---

## 4.3 数据模块（src/autoprompt_opt/dataio/*）

### 4.3.1 数据格式要求

输入文件支持：

* CSV（utf-8）
* XLSX（第一张 sheet 或指定 sheet）

必须字段：

* `system_prompt`：字符串
* `user_prompt`：字符串
* `answer`：标准答案（字符串/JSON 字符串均可）

建议可选字段（利于分析）：

* `id`：样本唯一标识
* `tags`：场景/难度标签
* `meta`：JSON 字符串（额外上下文）

### 4.3.2 校验与清洗

* 缺字段：直接报错退出（强约束）
* 空值：按策略处理（丢弃 / 填空字符串 / 标记为 invalid）
* answer 解析：若是 JSON 字符串，可同时保留 raw 与 parsed（可选）

### 4.3.3 切分策略（可选）

* 支持 `train/valid/test`：

  * 优化用 train/valid
  * 最终报告用 test（避免过拟合提示词）

---

## 4.4 优化模块（src/autoprompt_opt/optimize/*）

优化模块由四个组件组成，并由 `optimize_runner.py` 编排。

### 4.4.1 Predictor（predictor.py）

**职责**：用当前 `target_prompt` 跑测试集，生成预测结果
**输入**：dataset + target_prompt + predictor_model(Qwen)
**输出**：`predictions.jsonl`（每行：id, input, prediction, latency, usage）

实现要点：

* 支持并发（线程池/async，可选）
* 支持缓存（同 prompt 同输入命中 cache）
* 对模型输出做轻量规范化（trim、去代码块、提取 JSON 区块等）

---

### 4.4.2 Calculator（calculator.py）

**职责**：对 `prediction` 与 `answer` 计算得分（由 LLM 评分）
**输入**：`(system_prompt, user_prompt, answer, prediction)`
**输出**：`scores.csv`（score + 维度分 + reason）

实现方式（LLM-as-Judge）：

* `judge_score_prompt.md` 约束评估口径与输出格式（建议 JSON）：

  * `score`：0~100 或 0~5
  * `verdict`：pass/fail（可选）
  * `reasons`：简短要点
  * `error_type`：枚举（可选）

工程建议：

* 强制 **只输出 JSON**，并做 JSON 解析失败重试（最多 N 次）
* 支持“多维评分”（比如：正确性/格式/约束遵守/冗余意图等）

---

### 4.4.3 ErrorExtractor（error_extractor.py）

**职责**：从低分 case 中总结当前 Prompt 的系统性不足
**输入**：低分样本集合（top-k / bottom-p）+ 当前 prompt + 评分原因
**输出**：`error_summary.md`（结构化总结 + 可执行改进建议）

低分样本选择（selectors.py）建议：

* `bottom_p`：最低 20%
* `min_score_threshold`：低于某阈值
* 分层采样：按 error_type 覆盖多种错误模式，避免只盯一个问题

总结 Prompt（error_summary_prompt.md）建议输出结构：

* 主要失败模式（Top N）
* 触发条件（常见输入特征）
* 根因定位（Prompt 缺失/歧义/约束不强/格式要求不稳定）
* 具体改进点（“可直接写进 Prompt 的条款”）

---

### 4.4.4 Improver（improver.py）

**职责**：根据错误总结，对当前 Prompt 生成改进版 Prompt
**输入**：current_prompt + error_summary + 约束（长度上限/输出格式/禁止事项）
**输出**：`improved_prompt.md`（候选 v_{k+1}）

实现要点：

* 改进要“最小修改原则”：避免引入新不稳定因素
* 输出同时包含：

  * 改动摘要（diff 要点）
  * 新 Prompt 正文（用于下一轮 Predictor）
* 可选：生成多个候选（beam）并在 valid 上择优

---

## 4.5 日志模块（src/autoprompt_opt/logging/*）

### 4.5.1 设计目标

* 控制台直观展示：每轮迭代的平均分、提升幅度、最差样本、错误类型分布
* 文件落盘：完整保存 LLM 输入输出（可配置脱敏/摘要）
* 支持运行级别：INFO（默认）/ DEBUG（记录更多请求细节）

### 4.5.2 推荐输出

每轮 iter：

* 关键指标：avg / median / p10 / p90 / pass_rate
* 低分样本摘要（最多展示 3~5 条）
* error_summary 的标题要点
* prompt 改动摘要（几条 bullet）

---

## 4.6 结果处理模块（src/autoprompt_opt/results/*）

### 4.6.1 落盘策略

* 每次 run 独立目录：`runs/YYYY-MM-DD_###/`
* 每次 iter 独立目录：`iter_000/ iter_001/ ...`
* 每轮必须落盘：

  * predictions.jsonl
  * scores.csv
  * low_score_cases.jsonl
  * error_summary.md
  * improved_prompt.md
  * console.log

### 4.6.2 Prompt 版本管理

* `runs/.../prompts/v0.md, v1.md...`
* `summary.md` 记录：

  * 最佳版本号 best_v
  * 每轮分数曲线
  * 最佳 prompt 路径
  * 主要错误模式变化

---

## 5. 主流程编排（OptimizeRunner）

### 5.1 Runner 职责（pipeline/optimize_runner.py）

* 加载配置（provider、模型、迭代次数、阈值、选择策略）
* 加载 prompts 与 dataset
* 执行循环：

  1. Predictor
  2. Calculator
  3. 选择低分样本
  4. ErrorExtractor
  5. Improver
  6. 验证并决定是否接受新 Prompt（accept/reject）
* 产出最终报告与 best prompt

### 5.2 接受策略（建议默认实现）

* 若 valid 平均分提升 ≥ `min_delta`：接受
* 若提升不明显但 p10 提升明显（改善最差样本）：可接受
* 早停：

  * 连续 `patience` 轮无提升
  * 达到目标分数 `target_score`

---

## 6. 配置设计（configs/default.yaml）

建议配置项（概念层面）：

* `run`：max_iters、seed、output_dir、log_level
* `data`：path、format、sheet_name、split_strategy
* `prompts`：各 md 路径
* `models`：

  * predictor_model（Qwen）
  * judge_model（更强模型可选）
  * summarizer_model（可复用 judge）
  * improver_model（可复用 judge）
* `selection`：bottom_p / k / threshold / stratify_by_error_type
* `judge`：score_range、json_schema、retry_times
* `rate_limit`：qps、max_concurrency、retry_backoff

---

## 7. 关键工程增强点（强烈建议）

1. **LLM 调用缓存**（llm/cache.py）
   同一 prompt + 同一输入反复调用会很耗时/耗钱。可用请求哈希作为 key，落盘 sqlite 或 jsonl。

2. **JSON 输出强约束 + 自动修复**
   Calculator / Improver / ErrorExtractor 都建议输出 JSON 或“md + JSON 区块”，解析失败触发“修复提示”重试。

3. **可重复实验**
   每次 run 保存 config_snapshot；提示词、数据切分、模型参数都可复现。

4. **过拟合防护**
   引入 valid/test 分离；优化只看 valid，最终用 test 出报告。

---

## 8. 最小可运行版本（MVP）范围

为了尽快落地，MVP 可先实现：

* 数据读取（csv/xlsx）+ 强校验
* prompt loader（4 个 md）
* LLM manager（先实现 OpenAI-compatible：OpenAI + Qwen 网关；Claude 后续补）
* 优化循环（1~3 轮即可）
* 落盘（runs/iter_*）+ 基础日志

后续再迭代：

* Claude 适配
* 多候选 Prompt 搜索（beam）
* 错误类型分层采样
* 可视化报告（分数曲线、错误分布）

---

## 9. 交付物清单（你写代码时对齐这些产物）

* `src/autoprompt_opt/`：可 import 的库
* `src/autoprompt_opt/cli.py`：命令行入口（如 `python -m autoprompt_opt.cli ...`）
* `prompts/*.md`：四类 Prompt 模板
* `configs/*.yaml`：provider 与默认配置
* `runs/*`：每次运行可追溯产物