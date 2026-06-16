from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from autoprompt_opt.dataio.reader import read_dataset
from autoprompt_opt.dataio.splitter import split_dataset
from autoprompt_opt.logging.logger import setup_logging
from autoprompt_opt.logging.report import build_markdown_report
from autoprompt_opt.llm.registry import create_model
from autoprompt_opt.optimize.calculator import Calculator
from autoprompt_opt.optimize.error_extractor import ErrorExtractor
from autoprompt_opt.optimize.improver import Improver
from autoprompt_opt.optimize.predictor import Predictor
from autoprompt_opt.optimize.selectors import select_low_score_cases
from autoprompt_opt.pipeline.evaluator import compute_metrics
from autoprompt_opt.prompt.loader import load_prompt
from autoprompt_opt.results.writer import (
    init_run,
    write_config_snapshot,
    write_iteration_outputs,
    write_prompt_version,
)
from autoprompt_opt.utils.config import load_yaml
from autoprompt_opt.utils.progress import format_progress

# ensure providers are registered
from autoprompt_opt.llm import openai_client  # noqa: F401
from autoprompt_opt.llm import qwen_client  # noqa: F401
from autoprompt_opt.llm import claude_client  # noqa: F401


@dataclass
class OptimizeRunner:
    config: dict
    run_name: str | None = None

    @classmethod
    def from_config_file(cls, path: str, run_name: str | None = None) -> "OptimizeRunner":
        config = load_yaml(path)
        return cls(config=config, run_name=run_name)

    def run(self) -> None:
        run_cfg = self.config.get("run", {})
        data_cfg = self.config.get("data", {})
        prompts_cfg = self.config.get("prompts", {})
        models_cfg = self.config.get("models", {})
        selection_cfg = self.config.get("selection", {})
        judge_cfg = self.config.get("judge", {})
        inference_cfg = self.config.get("inference", {})
        rate_limit_cfg = self.config.get("rate_limit", {})
        raw_max_concurrency = inference_cfg.get(
            "max_concurrency", rate_limit_cfg.get("max_concurrency", 4)
        )
        try:
            max_concurrency = int(raw_max_concurrency)
        except (TypeError, ValueError):
            max_concurrency = 4
        max_concurrency = max(1, max_concurrency)

        run_dir = init_run(run_cfg.get("output_dir", "runs"), self.run_name)
        logger = setup_logging(run_dir, run_cfg.get("log_level", "INFO"))
        write_config_snapshot(run_dir, self.config)
        logger.info("运行目录：%s", run_dir)
        logger.info("模型调用并发数：%d", max_concurrency)

        logger.info("加载数据集")
        user_prompt_template = self._resolve_template(
            data_cfg,
            inline_key="user_prompt_template",
            file_key="user_prompt_template_file",
            default="{{Q}}",
        )
        dataset = read_dataset(
            data_cfg.get("path"),
            fmt=data_cfg.get("format"),
            sheet_name=data_cfg.get("sheet_name"),
            user_prompt_template=user_prompt_template,
        )
        logger.info("数据集加载完成：%d 行", len(dataset))

        split_strategy = data_cfg.get("split_strategy", "none")
        if split_strategy == "random":
            train, valid, test = split_dataset(dataset, seed=run_cfg.get("seed", 42))
        else:
            train, valid, test = dataset, dataset, dataset
        logger.info(
            "数据切分策略=%s train=%d valid=%d test=%d",
            split_strategy,
            len(train),
            len(valid),
            len(test),
        )

        logger.info("加载 Prompt 模板")
        target_prompt = load_prompt(prompts_cfg["target"])
        judge_prompt = load_prompt(prompts_cfg["judge"])
        error_prompt = load_prompt(prompts_cfg["error_summary"])
        improve_prompt = load_prompt(prompts_cfg["improve"])
        logger.info(
            "Prompt 加载完成：target=%s(%s) judge=%s(%s) error=%s(%s) improve=%s(%s)",
            target_prompt.name,
            target_prompt.version,
            judge_prompt.name,
            judge_prompt.version,
            error_prompt.name,
            error_prompt.version,
            improve_prompt.name,
            improve_prompt.version,
        )

        logger.info("加载模型")
        predictor_model = self._load_model(models_cfg["predictor"])
        judge_model = self._load_model(models_cfg["judge"])
        summarizer_model = self._load_model(models_cfg.get("summarizer", models_cfg["judge"]))
        improver_model = self._load_model(models_cfg.get("improver", models_cfg["judge"]))

        predictor = Predictor(
            predictor_model,
            append_context=bool(data_cfg.get("append_context", False)),
            logger=logger,
            max_concurrency=max_concurrency,
        )
        calculator = Calculator(
            judge_model,
            retry_times=judge_cfg.get("retry_times", 2),
            logger=logger,
            max_concurrency=max_concurrency,
        )
        error_extractor = ErrorExtractor(summarizer_model)
        improver = Improver(improver_model)

        max_iters = run_cfg.get("max_iters", 3)
        target_score = run_cfg.get("target_score", 90)
        min_delta = run_cfg.get("min_delta", 1.0)
        patience = run_cfg.get("patience", 2)
        pass_score = judge_cfg.get("pass_score", (judge_cfg.get("score_max", 100) * 0.8))

        best_avg = -1.0
        best_p10 = -1.0
        best_version = target_prompt.version
        best_iter = -1
        no_improve = 0

        metrics_history = []

        write_prompt_version(run_dir, target_prompt.version, target_prompt.content)
        logger.info("已保存初始 Prompt 版本：%s", target_prompt.version)

        for iter_idx in range(max_iters):
            logger.info(
                "迭代 %d/%d %s",
                iter_idx + 1,
                max_iters,
                format_progress(iter_idx + 1, max_iters, width=16),
            )

            current_system_prompt = target_prompt.content.strip()
            for row in valid:
                row.system_prompt = current_system_prompt

            logger.info("阶段 1/6：对 %d 条验证样本执行推理", len(valid))
            predictions = predictor.run(valid, target_prompt)
            pred_texts = [p.prediction for p in predictions]
            logger.info("阶段 1/6 完成：生成 %d 条预测", len(predictions))

            logger.info("阶段 2/6：对预测结果评分")
            scores = calculator.run(valid, pred_texts, judge_prompt)
            metrics = compute_metrics([s.score for s in scores], pass_score=pass_score)
            metrics_history.append((iter_idx, metrics))
            logger.info("阶段 2/6 完成：完成 %d 条评分", len(scores))

            logger.info(
                "指标统计 avg=%.2f median=%.2f p10=%.2f p90=%.2f pass=%.2f",
                metrics.avg,
                metrics.median,
                metrics.p10,
                metrics.p90,
                metrics.pass_rate,
            )

            low_scores = select_low_score_cases(
                scores,
                bottom_p=selection_cfg.get("bottom_p", 0.2),
                min_score_threshold=selection_cfg.get("min_score_threshold"),
                k=selection_cfg.get("k"),
            )
            low_score_cases = [s.__dict__ for s in low_scores]
            logger.info("阶段 3/6：筛选出 %d 条低分样本", len(low_score_cases))

            improver_ok = True
            improved_content = ""
            improved_extracted_prompt = target_prompt.content

            logger.info("阶段 4/6：总结低分样本问题")
            try:
                error_summary = error_extractor.run(error_prompt, str(low_score_cases)).content
                logger.info("阶段 4/6 完成：错误总结长度=%d 字符", len(error_summary))
            except Exception:
                logger.exception("阶段 4/6 失败：错误总结请求异常")
                error_summary = "错误：本轮错误总结生成失败。"
                improver_ok = False

            logger.info("阶段 5/6：优化目标 Prompt")
            if improver_ok:
                try:
                    improved = improver.run(improve_prompt, target_prompt.content, error_summary)
                    improved_content = improved.content
                    improved_extracted_prompt = improved.extracted_prompt
                    logger.info(
                        "阶段 5/6 完成：优化后 Prompt 长度=%d 字符",
                        len(improved_extracted_prompt),
                    )
                except Exception:
                    logger.exception("阶段 5/6 失败：Prompt 优化请求异常")
                    improver_ok = False
            if not improver_ok:
                improved_content = "错误：优化阶段失败，本轮保持原 Prompt 不变。"
                improved_extracted_prompt = target_prompt.content
                logger.warning("阶段 5/6 兜底：本轮保持当前 Prompt 不变")

            logger.info("阶段 6/6：写入本轮输出文件")
            write_iteration_outputs(
                run_dir,
                iter_idx,
                predictions,
                scores,
                low_score_cases,
                error_summary,
                improved_content,
            )
            logger.info("阶段 6/6 完成：本轮产物已落盘")

            improved_flag = False
            if metrics.avg >= best_avg + min_delta or metrics.p10 >= best_p10 + min_delta:
                best_avg = max(best_avg, metrics.avg)
                best_p10 = max(best_p10, metrics.p10)
                best_version = target_prompt.version
                best_iter = iter_idx
                no_improve = 0
                improved_flag = True
            else:
                no_improve += 1

            if improved_flag:
                if improver_ok:
                    # accept improved prompt
                    version_idx = int(target_prompt.version.lstrip("v") or 0) + 1
                    target_prompt = target_prompt.__class__(
                        name=target_prompt.name,
                        version=f"v{version_idx}",
                        content=improved_extracted_prompt,
                        metadata=target_prompt.metadata,
                    )
                    write_prompt_version(run_dir, target_prompt.version, target_prompt.content)
                    logger.info("接受优化结果：新版本=%s", target_prompt.version)
                else:
                    logger.warning(
                        "指标提升但优化阶段失败，已跳过 Prompt 更新。"
                    )
            else:
                logger.info("本轮未采纳优化结果")

            if metrics.avg >= target_score:
                logger.info("达到目标分数，提前停止。")
                break
            if no_improve >= patience:
                logger.info("连续 %d 轮无提升，提前停止。", patience)
                break

        summary_path = os.path.join(run_dir, "summary.md")
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(build_markdown_report(metrics_history))
            f.write("\n\n")
            f.write(f"最佳版本：{best_version}\n")
            f.write(f"最佳轮次：{best_iter}\n")
        logger.info("运行完成：best_version=%s best_iter=%d summary=%s", best_version, best_iter, summary_path)

    def _load_model(self, model_cfg: dict):
        provider = model_cfg["provider"]
        provider_cfg_path = model_cfg["config"]
        provider_cfg = load_yaml(provider_cfg_path)
        inline_overrides = {
            k: v for k, v in model_cfg.items() if k not in {"provider", "config"}
        }
        merged_cfg = self._deep_merge(provider_cfg, inline_overrides)
        return create_model(provider, merged_cfg)

    def _deep_merge(self, base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
        out = dict(base)
        for key, value in override.items():
            if isinstance(value, dict) and isinstance(out.get(key), dict):
                out[key] = self._deep_merge(out[key], value)
            else:
                out[key] = value
        return out

    def _resolve_template(self, data_cfg: dict, *, inline_key: str, file_key: str, default: str) -> str:
        text = data_cfg.get(inline_key)
        if isinstance(text, str) and text.strip():
            return text.strip()

        path = data_cfg.get(file_key)
        if isinstance(path, str) and path.strip():
            with open(path, "r", encoding="utf-8") as f:
                return f.read().strip()
        return default
