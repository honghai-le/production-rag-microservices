"""Build inputs: container images and Lambda packages, all from this repository.

Every image builds from the repository root, as the service READMEs say: protos/ and config/ are
shared by several services. The other services' folders are left out of each asset, so a change in
one service does not rebuild the others.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from aws_cdk import BundlingOptions, aws_ecr_assets as ecr_assets, aws_ecs as ecs, aws_lambda as lambda_

REPO_ROOT = Path(__file__).resolve().parents[2]
SHARED = ("protos", "config")
ALWAYS_EXCLUDED = (
    "**/tests",
    "**/__pycache__",
    "**/.pytest_cache",
    "**/.mypy_cache",
    "**/.ruff_cache",
    "**/.venv",
    "**/generated",
    "**/.env",
    "**/.env.*",
)
GRPC_TOOLS = "grpcio-tools==1.80.1"  # same as the Dockerfiles


def _exclude(service: str) -> list[str]:
    others = [p.name for p in REPO_ROOT.iterdir() if p.name not in {service, *SHARED}]
    return [*others, *ALWAYS_EXCLUDED]


def service_image(service: str) -> ecs.ContainerImage:
    """The service's own Dockerfile (linux/arm64, like the Fargate tasks)."""
    return ecs.ContainerImage.from_asset(
        str(REPO_ROOT),
        file=f"{service}/Dockerfile",
        platform=ecr_assets.Platform.LINUX_ARM64,
        exclude=_exclude(service),
    )


def lambda_image(service: str) -> lambda_.DockerImageCode:
    """A Lambda container image built from the service folder (ms-parser: LibreOffice needs x86-64)."""
    return lambda_.DockerImageCode.from_image_asset(
        str(REPO_ROOT / service),
        platform=ecr_assets.Platform.LINUX_AMD64,
        exclude=list(ALWAYS_EXCLUDED),
    )


def python_lambda_code(service: str, *, files: Sequence[str], protos: Sequence[str] = ()) -> lambda_.Code:
    """A zip package: requirements.txt as Linux arm64 wheels, the service files, and gRPC client code.

    Built in the Lambda Python image under Docker, so the wheels match the runtime.
    """
    steps = []
    if protos:
        steps += [
            f"pip install --quiet --no-cache-dir --target /tmp/tools {GRPC_TOOLS}",
            "PYTHONPATH=/tmp/tools python -m grpc_tools.protoc -I protos"
            " --python_out=/asset-output --grpc_python_out=/asset-output --pyi_out=/asset-output "
            + " ".join(f"protos/{p}" for p in protos),
        ]
    steps += [
        f"pip install --quiet --no-cache-dir -r {service}/requirements.txt --target /asset-output",
        "cp -r " + " ".join(f"{service}/{f}" for f in files) + " /asset-output/",
    ]
    return lambda_.Code.from_asset(
        str(REPO_ROOT),
        exclude=_exclude(service),
        bundling=BundlingOptions(
            image=lambda_.Runtime.PYTHON_3_13.bundling_image,
            platform="linux/arm64",
            command=["bash", "-c", " && ".join(steps)],
        ),
    )
