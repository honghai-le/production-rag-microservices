"""Offline evaluation CLI, for CI and the scheduled sample scoring.

    python -m src.presenters.cli.evaluation run --golden golden/golden_set.jsonl --gates golden/gates.yaml \
        --target https://chat.example.com --release "$CI_COMMIT_SHA"
    python -m src.presenters.cli.evaluation score-sample --date 2026-12-15 --rate 0.05

Exit code 1 when a gate fails, so the pipeline stops the release.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from src.applications.dtos import RunGoldenSetRequest
from src.applications.use_cases import RunGoldenSetUseCase
from src.configs.settings import get_settings
from src.domains import GoldenCase
from src.infrastructures.evaluation import ChatbotSseTarget, GoldenSetFiles
from src.infrastructures.metrics import CloudWatchEmfSink


async def _test_user_token(case: GoldenCase) -> str:
    # TODO: a token for the case's user profile (tenant, groups), from the golden test users in Secrets Manager.
    raise NotImplementedError


async def _run(args: argparse.Namespace) -> int:
    settings = get_settings()
    target = ChatbotSseTarget(args.target, token_provider=_test_user_token)
    try:
        use_case = RunGoldenSetUseCase(
            golden_set=GoldenSetFiles(golden_path=args.golden, gates_path=args.gates),
            chat_target=target,
            metrics_sink=CloudWatchEmfSink(settings.METRICS_NAMESPACE),
        )
        response = await use_case.execute(RunGoldenSetRequest(release=args.release))
    finally:
        await target.aclose()
    print(json.dumps({"metrics": response.metrics, "failed_gates": response.failed_gates}, indent=2))
    return 1 if response.failed_gates else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evaluation")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="run the golden set against a deployed chatbot")
    run.add_argument("--golden", required=True)
    run.add_argument("--gates", required=True)
    run.add_argument("--target", required=True, help="base URL of ms-chatbot")
    run.add_argument("--release", required=True, help="release id, e.g. the Git commit SHA")

    sample = commands.add_parser("score-sample", help="judge a sample of live answers")
    sample.add_argument("--date", required=True)
    sample.add_argument("--rate", type=float, default=0.05)

    args = parser.parse_args(argv)
    if args.command == "run":
        return asyncio.run(_run(args))

    # TODO: read the day's answers, sample them, judge with CheckAnswerUseCase, send low scores to the review queue.
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main())
