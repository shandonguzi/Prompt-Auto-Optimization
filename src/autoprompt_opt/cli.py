import argparse
import sys

from autoprompt_opt.pipeline.optimize_runner import OptimizeRunner


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Prompt auto-optimization runner")
    parser.add_argument(
        "--config",
        default="configs/default.yaml",
        help="Path to config YAML",
    )
    parser.add_argument(
        "--run-name",
        default=None,
        help="Optional run name suffix",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    runner = OptimizeRunner.from_config_file(args.config, run_name=args.run_name)
    runner.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
